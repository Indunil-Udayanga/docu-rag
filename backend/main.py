from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from rag import store, save_upload, DocuRAGError

app = FastAPI(title="DocuRAG API")

# Allow the frontend (served from anywhere, e.g. a local file server) to call this API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class AskRequest(BaseModel):
    doc_id: str
    question: str


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/documents")
def list_documents():
    return {"documents": store.list_documents()}


@app.post("/api/upload")
async def upload_document(file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported right now.")

    file_bytes = await file.read()
    if not file_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    saved_path = save_upload(file_bytes, file.filename)
    try:
        result = store.ingest_pdf(saved_path, file.filename)
    except DocuRAGError as e:
        raise HTTPException(status_code=422, detail=str(e))
    return result


@app.post("/api/ask")
def ask_question(req: AskRequest):
    if not req.question.strip():
        raise HTTPException(status_code=400, detail="Question can't be empty.")
    try:
        return store.ask(req.doc_id, req.question)
    except DocuRAGError as e:
        raise HTTPException(status_code=404, detail=str(e))


# Serve the frontend directly from FastAPI too, so you can run everything
# from one process during local dev: uvicorn main:app --reload
app.mount("/", StaticFiles(directory="../frontend", html=True), name="frontend")
