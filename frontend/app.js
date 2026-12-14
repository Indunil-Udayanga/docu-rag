const API_BASE = ""; // same origin when served by FastAPI; set to e.g. "http://localhost:8000" if hosted separately

const state = {
  documents: [], // {doc_id, name}
  activeDocId: null,
};

const el = {
  dropzone: document.getElementById("dropzone"),
  fileInput: document.getElementById("fileInput"),
  browseBtn: document.getElementById("browseBtn"),
  uploadStatus: document.getElementById("uploadStatus"),
  docList: document.getElementById("docList"),
  activeDocLabel: document.getElementById("activeDocLabel"),
  activeDocName: document.getElementById("activeDocName"),
  cards: document.getElementById("cards"),
  askForm: document.getElementById("askForm"),
  questionInput: document.getElementById("questionInput"),
  askBtn: document.getElementById("askBtn"),
};

// --- Upload handling ---

el.browseBtn.addEventListener("click", () => el.fileInput.click());
el.fileInput.addEventListener("change", (e) => {
  if (e.target.files[0]) uploadFile(e.target.files[0]);
});

["dragover", "dragenter"].forEach((evt) =>
  el.dropzone.addEventListener(evt, (e) => {
    e.preventDefault();
    el.dropzone.classList.add("drag-over");
  })
);
["dragleave", "drop"].forEach((evt) =>
  el.dropzone.addEventListener(evt, (e) => {
    e.preventDefault();
    el.dropzone.classList.remove("drag-over");
  })
);
el.dropzone.addEventListener("drop", (e) => {
  const file = e.dataTransfer.files[0];
  if (file) uploadFile(file);
});

async function uploadFile(file) {
  if (!file.name.toLowerCase().endsWith(".pdf")) {
    el.uploadStatus.textContent = "Only PDF files are supported.";
    return;
  }

  el.uploadStatus.textContent = `Indexing ${file.name}…`;
  const formData = new FormData();
  formData.append("file", file);

  try {
    const res = await fetch(`${API_BASE}/api/upload`, { method: "POST", body: formData });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || "Upload failed.");
    }
    const data = await res.json();
    state.documents.push({ doc_id: data.doc_id, name: data.name });
    el.uploadStatus.textContent = `Indexed ${data.num_pages} pages into ${data.num_chunks} chunks.`;
    renderDocList();
    selectDocument(data.doc_id);
  } catch (err) {
    el.uploadStatus.textContent = err.message;
  }
}

// --- Document catalog ---

function renderDocList() {
  el.docList.innerHTML = "";
  if (state.documents.length === 0) {
    el.docList.innerHTML = `<li class="doc-empty">No documents yet.</li>`;
    return;
  }
  state.documents.forEach((doc) => {
    const li = document.createElement("li");
    li.textContent = doc.name;
    li.className = doc.doc_id === state.activeDocId ? "active" : "";
    li.addEventListener("click", () => selectDocument(doc.doc_id));
    el.docList.appendChild(li);
  });
}

function selectDocument(docId) {
  state.activeDocId = docId;
  const doc = state.documents.find((d) => d.doc_id === docId);
  el.activeDocLabel.textContent = "Now reading";
  el.activeDocName.textContent = doc ? doc.name : "";
  el.questionInput.disabled = false;
  el.askBtn.disabled = false;
  el.cards.innerHTML = `<div class="empty-state"><p>Ask a question below — answers will appear here, stamped with their source page.</p></div>`;
  renderDocList();
  el.questionInput.focus();
}

// --- Asking questions ---

el.askForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const question = el.questionInput.value.trim();
  if (!question || !state.activeDocId) return;

  el.questionInput.value = "";
  el.askBtn.disabled = true;

  const card = addCard(question, "Thinking…", true);

  try {
    const res = await fetch(`${API_BASE}/api/ask`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ doc_id: state.activeDocId, question }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || "Something went wrong.");
    }
    const data = await res.json();
    updateCard(card, data.answer, data.sources);
  } catch (err) {
    updateCard(card, err.message, []);
  } finally {
    el.askBtn.disabled = false;
  }
});

function addCard(question, answer, pending) {
  if (el.cards.querySelector(".empty-state")) el.cards.innerHTML = "";

  const card = document.createElement("div");
  card.className = "qa-card" + (pending ? " pending" : "");
  card.innerHTML = `
    <p class="qa-question">${escapeHtml(question)}</p>
    <p class="qa-answer">${escapeHtml(answer)}</p>
    <div class="qa-sources"></div>
  `;
  el.cards.appendChild(card);
  el.cards.scrollTop = el.cards.scrollHeight;
  return card;
}

function updateCard(card, answer, sources) {
  card.classList.remove("pending");
  card.querySelector(".qa-answer").textContent = answer;
  const sourcesEl = card.querySelector(".qa-sources");
  sourcesEl.innerHTML = "";
  (sources || []).forEach((page) => {
    const span = document.createElement("span");
    span.className = "source-stamp";
    span.textContent = typeof page === "number" ? `p. ${page + 1}` : `p. ${page}`;
    sourcesEl.appendChild(span);
  });
}

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str;
  return div.innerHTML;
}

// --- Init ---

renderDocList();
