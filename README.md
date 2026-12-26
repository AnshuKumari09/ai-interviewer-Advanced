# AI Interview Coach Platform

An AI-powered interview preparation platform. Upload your resume, analyze a job description, practice mock interviews by text or voice, and get a scored report with suggestions on what to study next.

🔗 **Live Demo:** https://ai-interviewer-advanced.vercel.app/

## 🚀 Features

**Mock interviews**
- 1 to 30 questions, tailored to your target role, resume and job description
- Text or voice mode with a live transcript
- Contextual follow-ups based on your previous answers
- Interview history, with the option to continue an unfinished interview

**Reports and progress**
- Overall score and five category scores (technical, problem solving, communication, projects, fundamentals)
- Feedback backed by quotes from your own answers
- Recommended learning topics, plus print / save as PDF
- Dashboard and score trend across interviews

**Preparation**
- Resume analysis (PDF or DOCX, up to 5 MB)
- Job description analysis with match score and skill gap chart
- 7-day preparation plan
- Question bank with curated and AI-generated questions (save and mark as done)
- Coding workspace with Python and JavaScript, test cases and AI feedback
- Mock interview scheduler (book and cancel slots)

**Intelligent Resume & Job Description RAG (Backend API)**
- Index uploaded PDF/DOCX resumes (up to 10 MB), pasted job descriptions, or saved Supabase rows
- Section-aware chunking (`summary`, `skills`, `projects`, `requirements`, etc.) with LangChain's `RecursiveCharacterTextSplitter`
- Duplicate-safe indexing via SHA-256 content hashing (skips unchanged documents; supports forced re-indexing)
- Strict per-user isolation in Supabase `pgvector` via `user_id` filtering, Row Level Security (RLS), and `match_rag_chunks` RPC
- Grounded Q&A with exact word-for-word quote verification (returns `sufficient_evidence: false` when no verified quote supports an answer)
- Evidence-backed skill-gap analysis using 4 statuses (`demonstrated`, `partially_demonstrated`, `not_found`, `not_assessable`) and neutral wording guardrails
- Deterministic evaluation checks plus optional Groq-judged Ragas `Faithfulness` scoring (isolated from production dependencies)

**Account**
- Email and password signup / login
- Profile settings and password change

## 🛠️ Tech Stack

| Category | Technologies |
|---|---|
| Frontend | React 19, Vite, Tailwind CSS 4, React Router, Recharts, Lucide icons |
| Backend | Python 3.11+, FastAPI, WebSockets, Pydantic v2 |
| Database and Auth | Supabase (PostgreSQL + `pgvector` + Supabase Auth), httpOnly cookies |
| LLM | Groq: `openai/gpt-oss-120b` (analysis and reports), `openai/gpt-oss-20b` (interview chat) |
| RAG & Embeddings | LangChain (`langchain-core`, `langchain-text-splitters`, `langchain-google-genai`), Google Gemini: `gemini-embedding-001` (768-dim), `gemini-3.5-flash-lite` (Q&A & skill-gap) |
| RAG Evaluation (optional) | Rule-based Python checks, optional Ragas (`Faithfulness`) with Groq judge |
| Speech | Sarvam AI: `saaras:v3-realtime` (speech-to-text), `bulbul:v3` (text-to-speech) |
| Code execution | In the browser with Web Workers (Pyodide for Python) |
| Deployment | Vercel (frontend), Render (backend) |

## 🏗️ Architecture

```text
                React app (Vercel)  ── runs code tests in a Web Worker
                        |
                REST + WebSocket
                        |
             FastAPI backend (Render)
       ┌────────┬───────┴────────┬──────────────┐
       |        |                |              |
   Supabase    Groq          Sarvam AI    Google Gemini
 (DB + Auth   (LLM +        (STT + TTS)   (RAG embeddings
  + pgvector)  opt. eval)                  + grounded QA
                                           & skill-gap)
```

**RAG Pipeline Flow (`app/services/rag/`):**

```text
Indexing:   PDF/DOCX or JD text -> ingestion.py -> chunking.py -> embeddings.py -> vector_store.py (pgvector)
Q&A:        Question -> retrieval.py (match_rag_chunks) -> generation.py (Gemini + exact quote check)
Skill-Gap:  JD + Resume IDs -> skill_gap.py (extract JD reqs -> retrieve resume chunks -> 4-status report)
Eval:       Retrieved chunks / answers / reports -> rag_evaluation/checks.py (+ optional ragas_eval.py)
```

## 🔌 RAG API Endpoints

All routes live in `app/routers/rag.py` and require authentication (`Depends(get_current_user)`).

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/rag/index/resume` | Upload a PDF/DOCX resume (max 10 MB), chunk, embed, and store in `pgvector` |
| `POST` | `/api/rag/index/resume/saved` | Index an already-saved resume row from Supabase (`source_id`) |
| `POST` | `/api/rag/index/jd` | Index pasted JD text or an already-saved JD row (`source_id`) |
| `GET` | `/api/rag/documents` | List indexed documents for the signed-in user (optional `?source_type=resume\|jd`) |
| `GET` | `/api/rag/documents/{document_id}` | Get metadata for one indexed document belonging to the signed-in user |
| `DELETE` | `/api/rag/documents/{document_id}` | Delete an indexed document and cascade-delete its chunks |
| `POST` | `/api/rag/ask` | Answer a question strictly from indexed chunks with verified verbatim quotes |
| `POST` | `/api/rag/skill-gap` | Compare an indexed JD against an indexed resume with evidence-backed statuses |

## ⚙️ Getting Started

### Prerequisites

- Python 3.11+ and [uv](https://docs.astral.sh/uv/)
- Node.js 20.19+ or 22.12+
- A Supabase project (with the `vector` / `pgvector` extension enabled)
- A Groq API key
- A Sarvam AI API key
- A Google AI Studio API key (`GOOGLE_API_KEY` or `GEMINI_API_KEY`) for RAG resume/job-description indexing and search

### 1. Clone

```bash
git clone https://github.com/AnshuKumari09/ai-interviewer-Advanced.git
cd ai-interviewer-Advanced
```

### 2. Configure the backend

```bash
uv sync
```

*(Optional, local evaluation only — not required to run the API):*

```bash
uv sync --extra eval
```

Create `.env` in the project root:

```env
SUPABASE_URL=your_supabase_project_url
SUPABASE_ANON_KEY=your_anon_or_publishable_key
SUPABASE_SERVICE_KEY=your_service_role_or_secret_key
GROQ_API_KEY=your_groq_api_key
SARVAM_API_KEY=your_sarvam_api_key
GOOGLE_API_KEY=your_google_ai_studio_api_key

# Optional model overrides (defaults are set in app/config.py)
# GROQ_MODEL=openai/gpt-oss-120b
# GROQ_FAST_MODEL=openai/gpt-oss-20b

# Optional RAG overrides (defaults are set in app/config.py)
# RAG_EMBEDDING_MODEL=gemini-embedding-001
# RAG_EMBEDDING_DIM=768
# RAG_GENERATION_MODEL=gemini-3.5-flash-lite
# RAG_GENERATION_TEMPERATURE=0.0
# RAG_CHUNK_SIZE=800
# RAG_CHUNK_OVERLAP=120
# RAG_TOP_K=5
# RAG_MIN_SIMILARITY=0.25
# RAG_MAX_CHUNKS_PER_DOC=200
```

> Never expose the service key in frontend code or commit `.env` to the repository.
> `GOOGLE_API_KEY` also accepts `GEMINI_API_KEY` as an alias. If you change `RAG_EMBEDDING_DIM`, update `vector(768)` in `sql/rag_pgvector.sql` to match.

### 3. Set up the database

**Core app tables** (schema SQL is not yet included in this repository — create these in Supabase before seeding):

| Table | Columns used by the app |
|---|---|
| `resumes` | `id`, `user_id`, `filename`, `text_content`, `analysis` (jsonb), `created_at` |
| `job_descriptions` | `id`, `user_id`, `title`, `text_content`, `analysis` (jsonb), `created_at` |
| `interviews` | `id`, `user_id`, `title`, `status`, `score`, `config` (jsonb), `transcript` (jsonb), `report` (jsonb), `created_at` |
| `prep_plans` | `id`, `user_id`, `plan` (jsonb), `created_at` |
| `questions` | `id`, `role`, `topic`, `difficulty`, `type`, `question_text`, `source`, `created_by`, `created_at` |
| `saved_questions` | `user_id`, `question_id` (references `questions`), `created_at` |
| `question_progress` | `user_id`, `question_id`, `status` |
| `coding_problems` | `id`, `slug`, `title`, `description`, `difficulty`, `topic`, `examples`, `constraints`, `function_name`, `starter_code`, `tests` |
| `coding_progress` | `user_id`, `problem_id`, `status`, `best_language` |
| `interview_bookings` | `id`, `user_id`, `scheduled_date`, `slot`, `custom_time`, `interview_type`, `status` |

`saved_questions`, `question_progress` and `coding_progress` are written with upserts, so each needs a primary key on the user and item columns.

**RAG `pgvector` tables and RPC:** run **`sql/rag_pgvector.sql`** once in the Supabase **SQL Editor**. It enables the `vector` extension, creates `rag_documents` and `rag_chunks` (`vector(768)` with an HNSW cosine index and `ON DELETE CASCADE`), enables RLS for `service_role`, and adds the user-scoped `match_rag_chunks` RPC function.

Then seed the starter data:

```bash
uv run python seed.py
uv run python seed_coding_problems.py
```

### 4. Start the backend

```bash
uv run uvicorn app.main:app --reload
```

- API: http://127.0.0.1:8000
- Interactive docs (including `/api/rag/*`): http://127.0.0.1:8000/docs
- Health check: http://127.0.0.1:8000/api/health

### 5. Start the frontend

```bash
cd frontend
npm install
```

Create `frontend/.env`:

```env
VITE_API_URL=http://localhost:8000
```

```bash
npm run dev
```

Open http://localhost:5173.

For deployment, set `VITE_API_URL` to your backend URL and add your frontend origin to the CORS settings in `app/main.py`.

## 📂 Project Structure

```text
├── app/
│   ├── routers/            # API endpoints: auth, dashboard, resume, jd, plan, interviews,
│   │                       #   reports, profile, questions, coding, scheduler, studio, rag
│   ├── services/
│   │   ├── rag/            # Resume & JD RAG pipeline:
│   │   │   ├── ingestion.py      # Cleaning, SHA-256 hashing, PDF/DOCX & saved-row loading
│   │   │   ├── chunking.py       # Section detection & RecursiveCharacterTextSplitter
│   │   │   ├── embeddings.py     # Gemini 768-dim document & query embeddings
│   │   │   ├── vector_store.py   # Supabase pgvector CRUD & match_rag_chunks RPC
│   │   │   ├── retrieval.py      # Deduplication & C1/C2 prompt formatting
│   │   │   ├── generation.py     # Grounded Q&A & exact quote verification
│   │   │   └── skill_gap.py      # 2-call evidence-backed JD vs. resume analysis
│   │   ├── rag_evaluation/ # Isolated RAG checks (not required in production):
│   │   │   ├── checks.py         # Deterministic retrieval, citation & wording checks
│   │   │   └── ragas_eval.py     # Optional lazy-imported Ragas Faithfulness scorer (Groq)
│   │   └── ...             # Existing LLM prompts, speech clients, document parsing
│   ├── config.py           # Environment settings (including optional Google/RAG defaults)
│   ├── deps.py             # Authentication helpers
│   └── main.py             # FastAPI app
├── sql/
│   └── rag_pgvector.sql    # Supabase pgvector schema, HNSW index, RLS, match_rag_chunks RPC
├── frontend/
│   └── src/                # pages, components, hooks, context, lib, workers
├── seed.py
├── seed_coding_problems.py
├── pyproject.toml
└── uv.lock
```

## 🚧 Known Limitations

- Core app database schema SQL is not included yet (only the RAG `pgvector` schema is included at `sql/rag_pgvector.sql`)
- Frontend UI for the new `/api/rag/*` endpoints is not wired yet (currently accessible via the API and `/docs`)
- No automated test suite yet (RAG routes have been manually verified end-to-end against live Supabase and Gemini)
- Google / GitHub login and password reset are not implemented
- Scheduled mock interviews are saved only; there are no reminders or automatic start
- Navigation sidebar is hidden on small screens, with no mobile menu yet

---

**Built by Anshu Kumari**

**And**

**Intelligent Resume & Job Description RAG implemented by Tharunteja Shivadasu**
