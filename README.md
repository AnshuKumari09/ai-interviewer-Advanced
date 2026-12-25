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

**Account**
- Email and password signup / login
- Profile settings and password change

## 🛠️ Tech Stack

| Category | Technologies |
|---|---|
| Frontend | React 19, Vite, Tailwind CSS 4, React Router, Recharts, Lucide icons |
| Backend | Python 3.11+, FastAPI, WebSockets |
| Database and Auth | Supabase (PostgreSQL + Supabase Auth), httpOnly cookies |
| LLM | Groq: `openai/gpt-oss-120b` (analysis and reports), `openai/gpt-oss-20b` (interview chat) |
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
            |        |        |
        Supabase    Groq    Sarvam AI
       (DB + Auth)  (LLM)   (STT + TTS)
```

## ⚙️ Getting Started

### Prerequisites

- Python 3.11+ and [uv](https://docs.astral.sh/uv/)
- Node.js 20.19+ or 22.12+
- A Supabase project
- A Groq API key
- A Sarvam AI API key
- A Google AI Studio API key for RAG resume/job-description indexing and search

### 1. Clone

```bash
git clone https://github.com/AnshuKumari09/ai-interviewer-Advanced.git
cd ai-interviewer-Advanced
```

### 2. Configure the backend

```bash
uv sync
```

Create `.env` in the project root:

```env
SUPABASE_URL=your_supabase_project_url
SUPABASE_ANON_KEY=your_anon_or_publishable_key
SUPABASE_SERVICE_KEY=your_service_role_or_secret_key
GROQ_API_KEY=your_groq_api_key
SARVAM_API_KEY=your_sarvam_api_key
GOOGLE_API_KEY=your_google_ai_studio_api_key

# Optional model overrides
# GROQ_MODEL=openai/gpt-oss-120b
# GROQ_FAST_MODEL=openai/gpt-oss-20b
```

> Never expose the service key in frontend code or commit it to the repository.

### 3. Set up the database

The schema SQL is not yet included in this repository. Create these tables in Supabase before seeding:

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
- Interactive docs: http://127.0.0.1:8000/docs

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
│   ├── routers/     # API endpoints: auth, interviews, reports, resume, jd, plan,
│   │                #   questions, coding, scheduler, dashboard, profile
│   ├── services/    # LLM prompts, speech clients, document parsing
│   ├── config.py    # Environment settings
│   ├── deps.py      # Authentication helpers
│   └── main.py      # FastAPI app
├── frontend/
│   └── src/         # pages, components, hooks, context, lib, workers
├── seed.py
├── seed_coding_problems.py
└── pyproject.toml
```

## 🚧 Known Limitations

- Database schema SQL is not included yet
- No automated tests yet
- Google / GitHub login and password reset are not implemented
- Scheduled mock interviews are saved only; there are no reminders or automatic start
- Navigation sidebar is hidden on small screens, with no mobile menu yet

---

**Built by Anshu Kumari**
