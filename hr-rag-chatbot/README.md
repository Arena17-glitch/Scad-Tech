# HR & Attendance RAG Chatbot Backend

Lightweight FastAPI RAG backend built for a 4 GB RAM laptop (no local LLMs):
- **Embeddings:** `fastembed` (`BAAI/bge-small-en-v1.5`, quantized ONNX)
- **Vector Store:** Persistent local **ChromaDB** (`./data/chroma`)
- **LLM & Tool Calling:** **Groq Chat Completions API** (`openai/gpt-oss-20b` configurable via `.env`, `temperature=0`, with exponential backoff on `429` rate limits)
- **Audit Logging:** Local **SQLite** database (`./data/chat_logs.db`)

---

## Project Structure

```text
hr-rag-chatbot/
├── app/
│   ├── __init__.py
│   ├── config.py        # Typed .env settings
│   ├── ingest.py        # PDF/DOCX/TXT loader, ~400-token chunker, idempotent Chroma indexer
│   ├── tools.py         # Mock HR tools (get_leave_balance, get_todays_birthdays) + auth guard
│   ├── rag.py           # Top-5 retrieval, similarity threshold gate, Groq + tool loop & 429 retry
│   └── main.py          # FastAPI endpoints (/health, /ingest, /chat), CORS, auth, SQLite logs
├── docs/                # Place HR PDF, DOCX, and TXT files here (sample policies included)
├── .env.example
├── eval.py              # Evaluation script for questions.json
├── questions.json       # Sample test & abstention evaluation questions
├── requirements.txt
└── README.md
```

---

## Setup Steps (Python 3.11)

### 1. Create & activate a Python 3.11 virtual environment

**macOS / Linux:**
```bash
cd hr-rag-chatbot
python3.11 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

**Windows (PowerShell):**
```powershell
cd hr-rag-chatbot
py -3.11 -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Configure `.env`

```bash
cp .env.example .env
```

Open `.env` and set your Groq API key and desired tool-calling model:
```env
GROQ_API_KEY=gsk_...
GROQ_MODEL=openai/gpt-oss-20b
API_AUTH_TOKEN=dev-hr-token
SIMILARITY_THRESHOLD=0.45
```

### 3. Add HR documents & run ingestion

Place your `.pdf`, `.docx`, or `.txt` policy files inside `docs/` (sample `leave_policy.txt` and `attendance_policy.txt` are already included), then run:
```bash
python -m app.ingest
```
Re-running `python -m app.ingest` (or calling `POST /ingest`) replaces chunks per file cleanly and removes deleted files, so it will not create duplicates.

### 4. Start the FastAPI server

```bash
uvicorn app.main:app --reload --port 8000
```

### 5. Test the endpoints

- **Health check:**
  ```bash
  curl http://127.0.0.1:8000/health
  ```
- **Re-index documents:**
  ```bash
  curl -X POST http://127.0.0.1:8000/ingest \
    -H "Authorization: Bearer dev-hr-token"
  ```
- **Ask an HR policy question:**
  ```bash
  curl -X POST http://127.0.0.1:8000/chat \
    -H "Authorization: Bearer dev-hr-token" \
    -H "Content-Type: application/json" \
    -d '{"employee_id": "EMP001", "message": "How many sick leaves do employees get?"}'
  ```
- **Ask personal leave balance (uses tool calling, restricted to `employee_id`):**
  ```bash
  curl -X POST http://127.0.0.1:8000/chat \
    -H "Authorization: Bearer dev-hr-token" \
    -H "Content-Type: application/json" \
    -d '{"employee_id": "EMP001", "message": "What is my remaining annual leave balance?"}'
  ```

### 6. Run the evaluation script

With the FastAPI server running on `http://127.0.0.1:8000`:
```bash
python eval.py
```
Or run directly against `app.rag` without starting the HTTP server:
```bash
python eval.py --local
```

### 7. Review SQLite chat logs

Every `/chat` call is saved to `./data/chat_logs.db` (`chat_logs` table with `created_at`, `employee_id`, `question`, `answer`, `sources`, `best_similarity`, and `used_llm`).

### 8. ScadTech Demo Page & Floating Chatbot Widget (`frontend/`)

- Open **http://127.0.0.1:8000/** while `uvicorn` is running to preview the ScadTech-styled demo front page with the floating circular HR assistant at the bottom-right.
- To integrate into the real `scadtech.in` site later, include `frontend/chatbot-widget.css` and `frontend/chatbot-widget.js` with `window.SCAD_CHAT_CONFIG = { apiUrl: "https://<your-api-domain>/chat", authToken: "<token>" }`.
