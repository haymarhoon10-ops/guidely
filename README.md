# Guidely — Internal Knowledge Assistant

Guidely is an internal Q&A knowledge assistant built with a **React + Vite** frontend and a **FastAPI + FAISS** backend. It ingests internal company documents (policies, FAQs, guides, runbooks, benefits, and deployment docs), turns them into cached vector embeddings, retrieves the most relevant passages via FAISS similarity search, and generates plain-language answers with clear source citations and highlighted snippets.

## Features

- **Document Ingestion & Parsing**: Supports `.txt`, `.md`, `.pdf`, `.json`, and `.csv` files with validation for empty or corrupted uploads.
- **Paragraph-Aware Chunking**: Splits documents into focused overlapping chunks (`CHUNK_SIZE_WORDS` and `CHUNK_OVERLAP_WORDS`) for accurate passage retrieval.
- **Vector Search with FAISS**: Persists normalized vectors in a local FAISS `IndexFlatIP` index (`backend/data/faiss.index`) with metadata (`backend/data/metadata.json`) for exact cosine similarity search.
- **Persistent Embedding Cache**: Caches chunk and query embeddings on disk (`backend/data/embedding_cache.json`) keyed by SHA-256 content hash so unchanged documents and repeated queries never re-embed.
- **Grounded Answers with Citations**: Returns concise answers along with ranked source cards, match percentages, category badges, and highlighted matching terms.
- **Admin Dashboard**: Upload files, create or edit documents inline, delete documents, and trigger smart or forced re-indexing.
- **Bonus Features Included**:
  - Conversation history for follow-up questions.
  - Document categories and tags with category filtering in the search UI.
  - Role-based access control (`reader` vs. `admin`) with Admin Login modal.
  - Exportable query logs in CSV format (`GET /api/logs/export`).
  - Live `/health` and `/metrics` JSON endpoints plus a frontend Metrics dashboard.

## How the Pipeline Works

```
Company Docs (.txt, .md, .pdf, .json, .csv)
   │
   ▼
1. Parse & Validate (backend/services/parser.py)
   │
   ▼
2. Split into Overlapping Chunks (backend/services/chunker.py)
   │
   ▼
3. Generate or Reuse Cached Embeddings (backend/services/embedder.py)
   │  └─ SHA-256 disk cache (embedding_cache.json) -> 100% hits on unchanged chunks
   ▼
4. Persist Vectors to FAISS IndexFlatIP (backend/services/vector_store.py)
   │
   ▼
5. User Question -> Embed Query (cached) -> Top-k FAISS Cosine Similarity Search
   │
   ▼
6. LLM Answer Synthesis + Citations + Highlighted Snippets (backend/services/llm.py)
   │
   ▼
7. Auto-Log Latency, Cache Stats, and Errors (backend/services/metrics.py)
```

## Sample Dataset

Six sample company documents are included in `backend/data/sample-docs/`:

| File | Category | Summary |
| --- | --- | --- |
| `policy.txt` | Policy | Hybrid/remote work schedule, PTO & parental leave, equipment stipend, password/SSO policy, and data retention. |
| `faq.txt` | FAQ | Okta/VPN resets, just-in-time production access, customer SLA response times, API key rotation, rate limits, and phishing reports. |
| `guide.txt` | Guide | First-week onboarding checklist, local dev tools, monorepo setup, PR standards, and staging environment. |
| `incident-response.txt` | Runbook | SEV-1/2/3 definitions, `/incident start` workflow, status page cadence, rollback steps, and blameless postmortems. |
| `benefits-expenses.txt` | Benefits | Annual learning stipend, health/wellness coverage, business travel limits, and Expensify reimbursement rules. |
| `deployment-guide.md` | Deployment | Release schedule, CI/CD checks, progressive canary rollout stages, database migration rules, and smoke checks. |

## Project Structure

```
guidely/
├── frontend/
│   ├── public/
│   │   └── favicon.svg
│   ├── index.html
│   ├── package.json
│   ├── vite.config.js
│   └── src/
│       ├── api.js
│       ├── App.jsx
│       ├── index.css
│       ├── main.jsx
│       ├── components/
│       │   ├── AnswerCard.jsx
│       │   ├── DocumentEditor.jsx
│       │   ├── ErrorBanner.jsx
│       │   ├── Navbar.jsx
│       │   ├── SourceCard.jsx
│       │   └── UploadForm.jsx
│       └── pages/
│           ├── AdminPage.jsx
│           ├── MetricsPage.jsx
│           └── SearchPage.jsx
├── backend/
│   ├── config.py
│   ├── main.py
│   ├── models/
│   │   └── record.py
│   ├── routes/
│   │   ├── documents.py
│   │   ├── embeddings.py
│   │   └── search.py
│   ├── services/
│   │   ├── auth.py
│   │   ├── chunker.py
│   │   ├── doc_manager.py
│   │   ├── embedder.py
│   │   ├── llm.py
│   │   ├── metrics.py
│   │   ├── parser.py
│   │   └── vector_store.py
│   ├── tests/
│   │   ├── eval_metrics.py
│   │   └── test_api.py
│   └── data/
│       └── sample-docs/
│           ├── policy.txt
│           ├── faq.txt
│           ├── guide.txt
│           ├── incident-response.txt
│           ├── benefits-expenses.txt
│           └── deployment-guide.md
├── .env.example
├── requirements.txt
└── README.md
```

## Setup & Running Locally

### 1. Configure Environment Variables

Copy `.env.example` to `.env`:

```bash
cp .env.example .env
```

Edit `.env`:
- **OpenAI mode (default)**: Set `AI_PROVIDER=openai` and provide your `OPENAI_API_KEY`.
- **Offline / Local mode (no API key needed)**: Set `AI_PROVIDER=local` to run local normalized feature-hashing vectors inside FAISS with extractive grounded answers.
- **Admin password**: Defaults to `ADMIN_PASSWORD=admin123`.

### 2. Start the FastAPI Backend

```bash
pip install -r requirements.txt
uvicorn backend.main:app --reload --port 8000
```

Interactive API docs are available at `http://localhost:8000/docs`.

### 3. Start the React + Vite Frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser.

### 4. Run Automated Tests & Metrics Evaluation

```bash
python -m pytest -v
python -m backend.tests.eval_metrics
```

## API Endpoints

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/health` | Service status, active AI provider, document count, chunk count, and vector dimension. |
| `GET` | `/metrics` | Auto-logged latency (median & p95), embedding cache hit rate, error counts, and indexing throughput. |
| `POST` | `/api/auth/login` | Authenticate as `reader` or `admin` (returns admin token). |
| `GET` | `/api/documents` | List all indexed documents and categories. |
| `GET` | `/api/documents/{doc_id}` | Fetch document metadata and full text content. |
| `POST` | `/api/documents/upload` | Upload a file, validate/parse text, create embeddings, and update FAISS. |
| `POST` | `/api/documents/create` | Create a new text/markdown document directly and index it. |
| `PUT` | `/api/documents/{doc_id}` | Edit document content, category, or tags and re-index. |
| `DELETE` | `/api/documents/{doc_id}` | Remove a document from storage and the FAISS vector index. |
| `POST` | `/api/documents/reindex` | Re-index sample and uploaded files (skips unchanged files unless `?force=true`). |
| `GET` | `/api/embeddings` | Inspect stored vector embeddings summary and dimensions. |
| `POST` | `/api/embeddings/persist` | Persist generated embeddings to the FAISS vector database on disk. |
| `POST` | `/api/embeddings/search` | Run top-k vector similarity search against stored embeddings. |
| `POST` | `/api/search/ask` | Embed query, retrieve top-k chunks, synthesize cited answer, and log latency/metrics. |
| `GET` | `/api/logs/export` | Download query logs as a CSV file (`guidely-query-logs.csv`). |

## Testing & Metrics

Validated using `python -m pytest -v` (6/6 passing) and the 15-query evaluation suite (`python -m backend.tests.eval_metrics`) across all 6 sample documents in `backend/data/sample-docs/`:

| Metric | Validation Type | Target | Measured Result | Status |
| --- | --- | --- | --- | --- |
| **Retrieval@3** | Manual / Ground-truth check (15 queries) | ≥ 80% | **100.0%** (15 / 15 queries matched exact passage in top 3) | Pass |
| **Answer Reference Coverage** | Manual / Ground-truth check (15 queries) | ≥ 90% | **100.0%** (15 / 15 answers included valid cited sources) | Pass |
| **Source Precision (Highlight Quality)** | Manual spot-check (15 queries) | ≥ 80% | **100.0%** (15 / 15 top-1 snippets directly supported the answer) | Pass |
| **Latency (Local Dev, Warm Cache)** | Auto-logged (`/metrics`) | Median < 3s, p95 < 5s | **Median: 1.57 ms**, **p95: 1.88 ms** | Pass |
| **Embedding Cache Effectiveness** | Auto-logged (`/metrics`) | 100% cache hits on repeats | **100.0%** (15 / 15 cache hits, 0 new embeddings on repeated queries) | Pass |
| **Failure Handling** | Auto-logged (`/metrics`) | HTTP 4xx/5xx + friendly UI state | Empty query: `400`, Missing key: `503`, Corrupted file: `400`, No results: `404` | Pass |
| **Indexing Throughput** | Auto-logged (`/metrics`) | Completes cleanly; skips unchanged | Cold index: 6 files (16 chunks) in **70.03 ms**; repeat run skipped 6/6 unchanged files in **1.78 ms** | Pass |
