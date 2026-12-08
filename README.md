# AI Interview Coach Platform

An AI-powered interview preparation platform that helps candidates practice technical and behavioral interviews, improve their answers, and track their interview performance.

🔗 **Live Demo:** https://ai-interviewer-advanced.vercel.app/

💻 **GitHub Repository:** https://github.com/AnshuKumari09/ai-interviewer-Advanced

---

## 🚀 Features

- **AI-Generated Interviews:** Generate interview questions based on your target role and preparation requirements.
- **Answer Evaluation:** Get AI-powered feedback and evaluation of your interview answers.
- **Contextual Follow-up Questions:** Receive relevant follow-up questions based on previous answers.
- **Voice-Based Interviews:** Practice interviews using voice responses and speech transcription.
- **Resume Analysis:** Upload your resume and get AI-powered insights.
- **Job Description Analysis:** Analyze job descriptions to understand role requirements.
- **Interview Reports:** Review performance, scores, feedback, and improvement suggestions.
- **Preparation Plans:** Generate structured interview preparation plans.
- **Question Bank:** Practice DSA, System Design, Behavioral, and other interview questions.
- **Coding Practice:** Solve coding problems with Python and JavaScript starter code and test cases.
- **Progress Tracking:** Track interview history and preparation progress.
- **Authentication:** Secure signup, login, logout, and profile management.

## 🛠️ Tech Stack

| Category | Technologies |
|---|---|
| Frontend | React.js, JavaScript |
| Backend | Python, FastAPI |
| Database | Supabase / PostgreSQL |
| AI / LLM | Groq API |
| Speech Processing | Whisper API |
| Authentication | JWT, Supabase Auth |
| API Communication | REST APIs |
| Deployment | Vercel, Render |
| Version Control | Git, GitHub |

## 🏗️ Architecture

```text
              User
               |
               v
        React Frontend
          (Vercel)
               |
          REST API
               |
               v
        FastAPI Backend
          (Render)
               |
      +--------+---------+
      |        |         |
      v        v         v
   Supabase   Groq    Whisper
   Database   LLM       API
      |
      v
  User Data,
  Interviews,
  Questions,
  Reports
```

## ⚙️ Getting Started

### Prerequisites

- Python 3.11+
- Node.js
- npm
- Supabase account
- Groq API key

### 1. Clone the Repository

```bash
git clone https://github.com/AnshuKumari09/ai-interviewer-Advanced.git

cd ai-interviewer-Advanced
```

### 2. Backend Setup

Create and activate a virtual environment or use the existing `uv` environment.

```powershell
uv sync
```

Create a `.env` file in the backend project root and configure:

```env
SUPABASE_URL=your_supabase_project_url
SUPABASE_ANON_KEY=your_supabase_publishable_or_anon_key
SUPABASE_SERVICE_KEY=your_supabase_service_role_or_secret_key

GROQ_API_KEY=your_groq_api_key
```

Add other environment variables required by your application configuration.

**Important:** Never expose your Supabase service key or other secret keys in frontend code or public repositories.

### 3. Database Setup

1. Create a Supabase project.
2. Open the Supabase SQL Editor.
3. Execute the database schema SQL.
4. Configure the required database permissions.
5. Run the seed scripts:

```powershell
uv run python seed.py
uv run python seed_coding_problems.py
```

### 4. Start Backend

```powershell
uv run uvicorn app.main:app --reload
```

Backend API will be available at:

```text
http://127.0.0.1:8000
```

API documentation:

```text
http://127.0.0.1:8000/docs
```

### 5. Frontend Setup

Open another terminal:

```powershell
cd frontend
npm install
```

Configure the frontend API base URL according to the environment variable used in your frontend configuration.

Start the development server:

```powershell
npm run dev
```

Open the local URL displayed by Vite in your terminal.

## 🔐 Authentication

The platform uses Supabase Authentication for user management.

- User registration
- User login and logout
- Authenticated API requests
- Profile management
- Password updates

## 📂 Project Structure

```text
ai-interviewer-Advanced/
│
├── app/
│   ├── routers/
│   │   ├── auth.py
│   │   ├── profile.py
│   │   ├── interviews.py
│   │   ├── questions.py
│   │   ├── coding.py
│   │   ├── resume.py
│   │   ├── jd.py
│   │   ├── dashboard.py
│   │   ├── reports.py
│   │   └── plan.py
│   │
│   ├── services/
│   ├── models.py
│   ├── db.py
│   └── main.py
│
├── frontend/
│
├── seed.py
├── seed_coding_problems.py
├── pyproject.toml
└── README.md
```

*Note: This is a simplified project structure.*

## 🌐 Deployment

| Component | Platform |
|---|---|
| Frontend | Vercel |
| Backend | Render |
| Database & Authentication | Supabase |

## 🎯 Project Goal

The goal of this project is to make interview preparation more interactive and accessible through AI-powered mock interviews, personalized feedback, voice-based practice, and structured preparation tools.

---

**Built by Anshu Kumari**

