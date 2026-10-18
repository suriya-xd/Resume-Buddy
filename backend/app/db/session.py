"""
Database session and initialization for Resume Optimizer
"""
import os
from pathlib import Path
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session as DBSession
from .models import Base, Prompt, Setting

DATA_DIR = Path(__file__).parent.parent.parent.parent / "data"
DATA_DIR.mkdir(exist_ok=True)

DB_PATH = DATA_DIR / "resume_optimizer.db"
DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# Default prompts content
DEFAULT_PROMPTS = {
    "jd_analysis": """Analyse the following job description and extract structured information.

Return a JSON object matching this exact schema:
{
  "role_title": "string - the job title",
  "seniority": "string - e.g. senior, mid-level, junior",
  "domain": "string - the industry/domain",
  "must_have_skills": ["list of absolutely required skills"],
  "nice_to_have_skills": ["list of preferred but not required skills"],
  "keywords": ["list of important keywords from the JD"],
  "responsibilities": ["list of key responsibilities"],
  "synonyms": [{"keyword": "e.g. FastAPI", "alternatives": ["Fast API"]}]
}

Job Description:
{jd_text}""",

    "tailor": """You are an expert resume tailoring assistant. Your task is to modify a LaTeX resume body to better match a job description, improving ATS (Applicant Tracking System) pass rates.

CRITICAL RULES - DO NOT VIOLATE:
1. NEVER invent employers, job titles, dates, degrees, institutions, tools, projects, or metrics
2. Only reword and reorder existing content; do not fabricate new experience
3. If the JD requires something not in the resume, add it to the "gaps" list - do not add it to the resume
4. Preserve ALL contact details, employers, titles, dates, and degrees exactly as-is
5. Only use LaTeX macros already present in the source body - do not add new packages or preamble commands
6. Escape all LaTeX special characters correctly (%, &, $, #, _, {, }, ~, ^, \\)
7. Keep the resume to ONE page - trim lower-relevance content if needed

BALANCED EDITING APPROACH:
- Reword bullet points to surface relevant keywords and quantified impact
- Reorder bullet points to prioritize relevant content at the top of each section
- Adjust skills section ordering to highlight relevant technologies first
- Trim very low-relevance items if needed for space (but don't remove everything)
- Do NOT rewrite everything wholesale

Input:
- Source resume body (LaTeX): {source_body}
- Job description: {jd_text}
- JD Analysis: {jd_analysis}

Return a JSON object matching this exact schema:
{
  "modified_body_latex": "the complete modified LaTeX body as a string",
  "changes": [
    {
      "section": "section name where change was made",
      "before": "exact text before the change",
      "after": "exact text after the change",
      "reason": "why this change improves ATS matching",
      "keyword": "the keyword being targeted, or null"
    }
  ],
  "gaps": ["JD requirements not supported by the resume - listed but NOT added to the resume"]
}""",

    "repair": """You are a LaTeX debugging assistant. Fix ONLY the specific compilation error below. Do not change any content, wording, or structure - only fix the syntax/compilation issue.

Error log:
{error_log}

Current LaTeX body:
{latex_body}

Return ONLY the corrected LaTeX body as a plain string (not JSON). Do not add explanations.""",
}


def init_db():
    """Create all tables and seed defaults."""
    Base.metadata.create_all(bind=engine)
    
    # Enable WAL mode for better concurrent reads
    with engine.connect() as conn:
        conn.execute(text("PRAGMA journal_mode=WAL"))
        conn.execute(text("PRAGMA foreign_keys=ON"))
        try:
            conn.execute(text("ALTER TABLE sessions ADD COLUMN judge_analysis_json TEXT"))
        except Exception:
            pass  # Column already exists
        conn.commit()

    db = SessionLocal()
    try:
        # Seed prompts if none exist
        for kind, content in DEFAULT_PROMPTS.items():
            existing = db.query(Prompt).filter(Prompt.kind == kind).first()
            if not existing:
                prompt = Prompt(kind=kind, version=1, content=content, is_active=1)
                db.add(prompt)

        # Seed default settings
        defaults = {
            "filename_prefix": "Suriya",
            "gemini_api_key": "",
            "gemini_model_pass1": "gemini-3.8-flash",
            "gemini_model_pass2": "gemini-3.8-flash",
            "gemini_model_repair": "gemini-3.8-flash",
        }
        for key, value in defaults.items():
            existing = db.query(Setting).filter(Setting.key == key).first()
            if not existing:
                db.add(Setting(key=key, value=value))

        db.commit()
    finally:
        db.close()
