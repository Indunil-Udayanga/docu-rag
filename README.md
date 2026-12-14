# DocuRAG — web app

Your notebook's RAG pipeline (PDF → chunks → embeddings → Chroma → Groq LLM),
wrapped in a FastAPI backend with an HTML/CSS/JS frontend.

## Structure

```
docurag/
├── backend/
│   ├── main.py           # FastAPI app (routes + serves the frontend)
│   ├── rag.py            # the RAG pipeline itself
│   ├── requirements.txt
│   └── .env.example      # copy to .env and add your GROQ_API_KEY
└── frontend/
    ├── index.html
    ├── style.css
    └── app.js
```

## Run it

1. **Install backend deps** (a virtual environment is recommended):

   ```bash
   cd docurag/backend
   python -m venv venv
   source venv/bin/activate   # Windows: venv\Scripts\activate
   pip install -r requirements.txt
   ```

2. **Add your Groq API key:**

   ```bash
   cp .env.example .env
   # then edit .env and paste your key from https://console.groq.com/keys
   ```

3. **Start the server:**

   ```bash
   uvicorn main:app --reload
   ```

4. Open **http://localhost:8000** in your browser. That's it — one process
   serves both the API and the frontend.

## How it works

- Drop a PDF in the sidebar. The backend loads it, splits it into chunks,
  embeds them with `all-MiniLM-L6-v2`, and stores them in a **persisted**
  Chroma index under `backend/chroma_indexes/<doc_id>/` (survives restarts).
- Ask a question. The backend retrieves the top 4 relevant chunks, stuffs
  them into a prompt that tells the LLM to say when it doesn't know, and
  sends it to Groq's `openai/gpt-oss-120b`.
- The answer comes back with the **page numbers** it was drawn from, shown
  as stamps on each answer card.

## What's different from the notebook

| Notebook | Web app |
|---|---|
| `google.colab.userdata` for the API key | `.env` file, works anywhere |
| In-memory Chroma, rebuilt every run | Persisted per-document index |
| One hardcoded PDF path | Upload any PDF from the browser |
| One hardcoded test question | Real chat-style interface |
| No guidance for "not in the document" | Prompt explicitly asks the model to say so |
| No source tracking | Every answer cites its source page(s) |

## Extending it further

- **Multi-turn memory** — pass prior Q&A pairs into the prompt so follow-up
  questions ("what about the second one?") work.
- **Streaming answers** — swap `llm.invoke` for `llm.stream` and use
  server-sent events so the answer types out live.
- **Better retrieval** — add a similarity score threshold, or a reranker,
  so unrelated questions don't pull in unrelated chunks.
- **Auth + multi-user** — right now all documents live in one shared
  in-memory dict on the server; fine for a demo, not for multiple users.
