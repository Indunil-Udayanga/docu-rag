"""
Core RAG logic for DocuRAG.

This is the same pipeline as the original notebook (PyPDFLoader -> splitter ->
HuggingFace embeddings -> Chroma -> Groq LLM), refactored into a class so a
web backend can call it, with a few production fixes:

- Persisted Chroma index (survives server restarts) instead of in-memory only.
- One vector store per uploaded document (keyed by doc_id) instead of a single
  global store, so multiple documents don't get mixed together.
- A stricter prompt that tells the model to say when it doesn't know, instead
  of guessing when the context doesn't contain the answer.
- Source page numbers returned alongside the answer.
"""

import os
import shutil
import uuid
from pathlib import Path

from dotenv import load_dotenv
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_chroma import Chroma
from langchain_groq import ChatGroq

load_dotenv()

BASE_DIR = Path(__file__).parent
UPLOAD_DIR = BASE_DIR / "uploads"
INDEX_DIR = BASE_DIR / "chroma_indexes"
UPLOAD_DIR.mkdir(exist_ok=True)
INDEX_DIR.mkdir(exist_ok=True)

CHUNK_SIZE = 800
CHUNK_OVERLAP = 100
TOP_K = 4

PROMPT_TEMPLATE = """You are a helpful assistant answering questions about a specific document.

Answer the question using ONLY the context below. If the context does not
contain enough information to answer, say clearly that the document doesn't
cover that — do not make anything up.

Context:
{context}

Question:
{question}

Answer:"""


class DocuRAGError(Exception):
    pass


class DocumentStore:
    """Tracks uploaded documents and their vector indexes for this session."""

    def __init__(self):
        self._embedding_model = None
        self._llm = None
        self._docs: dict[str, dict] = {}  # doc_id -> {"name": ..., "store": Chroma}

    @property
    def embedding_model(self):
        if self._embedding_model is None:
            self._embedding_model = HuggingFaceEmbeddings(
                model_name="sentence-transformers/all-MiniLM-L6-v2"
            )
        return self._embedding_model

    @property
    def llm(self):
        if self._llm is None:
            api_key = os.environ.get("GROQ_API_KEY")
            if not api_key:
                raise DocuRAGError(
                    "GROQ_API_KEY is not set. Add it to a .env file in the backend folder."
                )
            self._llm = ChatGroq(model="openai/gpt-oss-120b", temperature=0, api_key=api_key)
        return self._llm

    def ingest_pdf(self, file_path: Path, original_name: str) -> dict:
        """Load, split, embed and index a PDF. Returns metadata about the doc."""
        loader = PyPDFLoader(str(file_path))
        docs = loader.load()
        if not docs:
            raise DocuRAGError("Could not extract any text from that PDF.")

        splitter = RecursiveCharacterTextSplitter(
            chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP
        )
        splits = splitter.split_documents(docs)

        doc_id = uuid.uuid4().hex[:12]
        persist_path = INDEX_DIR / doc_id
        vector_store = Chroma.from_documents(
            documents=splits,
            embedding=self.embedding_model,
            persist_directory=str(persist_path),
        )

        self._docs[doc_id] = {"name": original_name, "store": vector_store}
        return {
            "doc_id": doc_id,
            "name": original_name,
            "num_pages": len(docs),
            "num_chunks": len(splits),
        }

    def list_documents(self):
        return [{"doc_id": k, "name": v["name"]} for k, v in self._docs.items()]

    def ask(self, doc_id: str, question: str) -> dict:
        if doc_id not in self._docs:
            raise DocuRAGError("Unknown document id. Upload a document first.")

        vector_store = self._docs[doc_id]["store"]
        retriever = vector_store.as_retriever(search_kwargs={"k": TOP_K})
        retrieved_docs = retriever.invoke(question)

        if not retrieved_docs:
            return {
                "answer": "I couldn't find anything relevant to that in the document.",
                "sources": [],
            }

        context = "\n\n".join(doc.page_content for doc in retrieved_docs)
        prompt = PROMPT_TEMPLATE.format(context=context, question=question)
        response = self.llm.invoke(prompt)

        sources = sorted(
            {doc.metadata.get("page", "?") for doc in retrieved_docs},
            key=lambda x: (isinstance(x, str), x),
        )
        return {"answer": response.content, "sources": sources}


# Single shared store for the process (fine for a demo / single-user backend).
store = DocumentStore()


def save_upload(file_bytes: bytes, filename: str) -> Path:
    dest = UPLOAD_DIR / f"{uuid.uuid4().hex[:8]}_{filename}"
    with open(dest, "wb") as f:
        f.write(file_bytes)
    return dest
