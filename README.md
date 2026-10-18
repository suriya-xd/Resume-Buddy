# Resume Optimizer (Resume-Buddy)

A local, AI-powered resume tailoring web application built with FastAPI, React, Vite, SQLite, and Google Gemini API, following the architectural plan in [plan.md](plan.md).

---

## Features

- **LaTeX-Native**: Upload your master `.tex` resume. Automatically validates and enforces strict preamble immutability (body-only modification).
- **Two-Pass LLM Pipeline**:
  - **Pass 1 (JD Analysis)**: Extracts role title, domain, seniority, must-have/nice-to-have skills, keywords, and responsibilities.
  - **Pass 2 (Tailoring)**: Rewrites bullets and skills to align with the JD while maintaining factual authenticity.
- **Safety & Guardrails**:
  - **Fact-diffing**: Automatically detects hallucinated numbers, dates, organizations, or unearned skills.
  - **Macro whitelist**: Disallows unauthorized macros and arbitrary packages.
  - **Preamble integrity**: Cryptographic check ensuring preamble is 100% untouched.
  - **Change-list verification**: Cross-checks LLM change log against actual output diffs.
- **One-Page Enforcer & Self-Repair**: Runs compile tests with Tectonic/pdflatex, checks page count with `pypdf`, and feeds overflow or LaTeX errors into a repair loop (up to 3 iterations).
- **Interactive UI**:
  - Dark modern theme with responsive layouts.
  - Monaco LaTeX Editor with instant recompile and "Revert to LLM" buttons.
  - Side-by-side change summary with keywords and reasons.
  - ATS keyword scoring ring and missing keyword checklist.
  - Session history and export to PDF and DOCX (Pandoc).
  - Configurable prompt versioning system with instant restore.

---

## Tech Stack

- **Backend**: Python 3.11+, FastAPI, SQLAlchemy, SQLite, `google-genai`
- **Frontend**: React 19, TypeScript, Vite, Monaco Editor, Lucide icons
- **Compilers / Converters**: Tectonic / pdflatex, Pandoc (optional for DOCX export)

---

## Getting Started

### 1. Environment Setup

Create `backend/.env` (or copy from `backend/.env.example`):

```bash
cp backend/.env.example backend/.env
```

Set your Gemini API key:
```env
GEMINI_API_KEY="your-gemini-api-key"
```
*(You can also configure this directly in the Settings page inside the application)*

### 2. Install Dependencies

```bash
# Backend
pip install -r backend/requirements.txt

# Frontend
cd frontend
npm install --legacy-peer-deps
cd ..
```

### 3. Run Backend & Frontend

Using Make (Windows cmd / PowerShell):
```bash
make run
```

Or run separately:
```bash
# Terminal 1 - Backend (port 8000)
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# Terminal 2 - Frontend (port 5173)
cd frontend
npm run dev
```

- **Frontend Application**: [http://127.0.0.1:5173](http://127.0.0.1:5173)
- **Backend API & Swagger Docs**: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

---

## Running Tests

Execute the backend unittest suite covering LaTeX splitting, macro whitelisting, ATS scoring, guardrail validation, and API routes:

```bash
cd backend
python -m unittest discover -s tests -p "test_*.py" -v
```
