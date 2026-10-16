# Resume Optimizer App: Detailed Design Plan

A local, single-user web app that tailors a LaTeX resume to a job description using an LLM, to improve ATS pass chances. Every session is stored, previewed, summarised and exportable.

---

## 1. Goals and Scope

**Goal:** Given a source resume (LaTeX) and a job description (text), produce a tailored, compilable, one-page LaTeX resume, with a clear explanation of what changed and why, without inventing facts.

**In scope**
- One-time (and replaceable) upload of the source resume as a single `.tex` file
- JD text input, LLM tailoring, compile, preview, export
- Session history with renaming
- Change summary, ATS score panel, truthfulness checks
- Editable LLM prompts with version history

**Out of scope (v1)**
- Multi-user / auth / cloud hosting
- DOCX or PDF as *input*
- Multi-file LaTeX templates (`.cls`, `.sty`, images)
- Per-change accept/reject (results are all-or-nothing)
- Prompt playground / test harness
- Configurable edit aggressiveness (always "balanced")
- JD input via URL or file (text only)

---

## 2. Decisions Log

| # | Decision |
|---|---|
| 1 | Fixed LaTeX template: the LLM edits **content only**; the uploaded source resume defines the template |
| 2 | Two-pass LLM approach; Pass 2 receives the source resume content **and** the JD (plus Pass 1 analysis) |
| 3 | ATS score panel (before/after) |
| 4 | Truthfulness guardrail (prompt layer + code layer) |
| 5 | Compile-and-repair loop |
| 6 | Prompt version history; **no** playground |
| 7 | Cloud LLM API: most likely a Gemini model via Google AI Studio |
| 8 | Single user |
| 9 | Local web app |
| 10 | Source resume upload: **LaTeX only**, **single `.tex` file** |
| 11 | Edits are "balanced" with no setting |
| 12 | All-or-nothing results |
| 13 | Viewer toggles to an editor with one click |
| 14 | JD provided as text only |
| 15 | One-page limit enforced; ATS-unfriendly element warnings |
| 16 | Download name: `Suriya_Resume_<sessionName>`; export as PDF or DOCX |
| 17 | Local DB: SQLite |

---

## 3. Tech Stack

| Layer | Choice | Notes |
|---|---|---|
| Backend | Python + FastAPI | Best LLM tooling; easy local run |
| Database | SQLite + SQLAlchemy + Alembic | Single file, transactional, no server |
| LLM SDK | `google-genai` | Gemini via AI Studio; use JSON-schema structured output |
| LaTeX compile | Tectonic | Self-contained binary; fallback to `latexmk` if a package is unsupported |
| Page counting | `pypdf` | Count pages of the compiled PDF |
| DOCX export | Pandoc | LaTeX → DOCX; lossy for custom layouts |
| Frontend | React + Vite + TypeScript | |
| PDF preview | `react-pdf` (PDF.js) | |
| Code editor | Monaco Editor | LaTeX syntax highlighting |
| Background work | FastAPI `BackgroundTasks` + SSE for status | Single user, no queue needed |
| Run | `make run` (Tectonic and Pandoc installed locally) | Docker optional |

**Model usage suggestion:** a stronger Gemini model for Pass 2 (tailoring), a cheaper/faster one for Pass 1 (JD analysis) and repair. Check AI Studio for current model names.

---

## 4. Architecture Overview

```
┌────────────────────────┐        ┌───────────────────────────────┐
│  React + Vite frontend │  HTTP  │        FastAPI backend        │
│  Upload / Sessions /   │◄──────►│  Resume service               │
│  Preview-Editor /      │  + SSE │  Pipeline service (LLM calls) │
│  Prompts               │        │  Compile service (Tectonic)   │
└────────────────────────┘        │  Guardrail + ATS services     │
                                  │  Export service (Pandoc)      │
                                  └──────┬───────────────┬────────┘
                                         │               │
                                 ┌───────▼──────┐  ┌─────▼───────────┐
                                 │   SQLite DB  │  │ Gemini API      │
                                 │ (+ PDF files)│  │ (Google AI      │
                                 └──────────────┘  │  Studio)        │
                                                   └─────────────────┘
```

### Suggested project structure

```
resume-optimizer/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── db/               # models.py, session.py, migrations/
│   │   ├── routers/          # resume.py, sessions.py, prompts.py, export.py
│   │   ├── services/
│   │   │   ├── latex_split.py       # preamble/body split + validation
│   │   │   ├── compile.py           # Tectonic wrapper
│   │   │   ├── pipeline.py          # Pass 1, Pass 2, repair loop
│   │   │   ├── guardrails.py        # truthfulness checks
│   │   │   ├── ats.py               # ATS score + format warnings
│   │   │   └── export.py            # PDF/DOCX
│   │   ├── llm/              # gemini client + structured-output schemas
│   │   └── prompts/          # default prompt text (seeded into DB)
│   └── tests/
├── frontend/
│   └── src/ (pages, components, api client)
├── data/                     # sqlite db + generated PDFs (gitignored)
└── Makefile
```

---

## 5. Source Resume Handling

### Upload (first launch and "change source resume" anytime)

On first open, the app shows an upload screen and blocks everything else until a valid source resume exists. The same flow is reused from Settings to replace the source.

**Validation (all deterministic, no LLM):**
1. Valid UTF-8 text, `.tex` extension
2. Exactly one each of `\documentclass`, `\begin{document}`, `\end{document}`
3. Compiles successfully with Tectonic
4. Compiled output is exactly **one page**
5. Self-contained: no `\includegraphics`, `\input`, `\include`, and no custom `.cls`/`.sty`; on failure, the error names the missing dependency

**On success:**
- Split into `preamble` (everything up to and including `\begin{document}` and macro definitions) and `body`
- Store `latex`, `preamble`, `body`, filename, and a new `version`
- Mark as the active source; show the compiled PDF so the user can confirm
- Run ATS format checks once on the source and surface warnings (tables, images, multi-column layouts, icon fonts, non-standard section headings)

### Versioning
Each upload creates a new `source_resume` row. Old rows are kept. Past sessions keep pointing to the version they used, so changing the source never rewrites history.

---

## 6. Session Pipeline

```
JD text (user)
  → Pass 1: JD analysis (LLM, structured JSON)
  → Pass 2: Tailor (LLM) : inputs: source BODY + raw JD + Pass 1 JSON
                           outputs: modified BODY + change list (JSON)
  → Stitch original preamble + modified body
  → Guardrail checks (code)
  → Compile (Tectonic)
        ├─ fail → Repair loop (LLM, max 3 attempts, error log in prompt)
        └─ ok   → page-count check (>1 page → repair loop with "trim" instruction)
  → ATS score before/after (code)
  → Save session; show preview + change summary
```

### Pass 1: JD Analysis
**Input:** raw JD text.
**Output (JSON schema):**
```json
{
  "role_title": "string",
  "seniority": "string",
  "domain": "string",
  "must_have_skills": ["string"],
  "nice_to_have_skills": ["string"],
  "keywords": ["string"],
  "responsibilities": ["string"],
  "synonyms": { "keyword": ["alternative phrasings"] }
}
```
The `synonyms` map feeds the ATS score so no extra LLM call is needed.

### Pass 2: Tailor (balanced edits)
**Input:** source **body** only (the preamble is never sent), the raw JD, and the Pass 1 JSON.
**Output (JSON schema):**
```json
{
  "modified_body_latex": "string",
  "changes": [
    {
      "section": "string",
      "before": "string",
      "after": "string",
      "reason": "string",
      "keyword": "string or null"
    }
  ],
  "gaps": ["JD requirements not supported by the resume, listed but NOT added"]
}
```

**Behavior rules (put in the prompt):**
- Balanced edits: reword bullets to surface relevant keywords and impact, reorder to prioritise relevant content, trim low-relevance items to keep one page, adjust the skills section ordering; do not rewrite everything
- Use only LaTeX macros already present in the source body; do not add packages or preamble commands
- Preserve all contact details, employers, titles, dates, degrees exactly
- **Truthfulness:** never invent employers, titles, dates, degrees, tools, projects, or metrics; if the JD asks for something not in the resume, list it under `gaps` instead
- Escape LaTeX special characters correctly

### Repair step
**Input:** failing LaTeX body + Tectonic error log (or a page-overflow message).
**Instruction:** fix only the error, change nothing else, return the corrected body.
**Limit:** 3 attempts; if still failing, store session as `failed` with the last log shown in the UI.

---

## 7. Guardrails (Truthfulness)

Two layers, because prompt rules alone are not reliable.

**Prompt layer:** the rules listed in Pass 2.

**Code layer (runs after Pass 2, before compile):**
1. **Preamble integrity:** the stitched preamble is byte-identical to the source preamble
2. **Macro whitelist:** the body only uses macros that appear in the source body or a small known-safe set
3. **Fact diff:** extract numbers/percentages, dates, company names, institution names, and tool/skill names from source and output; flag anything in the output not in the source (allow listed synonyms)
4. **Change-list verification:** every `before` string exists in the source body; every `after` string exists in the output body

Flags are stored in `guardrail_flags` and shown as warnings in the session view. Hard failures (preamble modified, change list inconsistent) trigger a re-run of Pass 2 once, then fail the session.

---

## 8. ATS Score Panel

Deterministic, so it is stable between runs.

- **Keyword match %:** share of Pass 1 `must_have_skills` + `nice_to_have_skills` + `keywords` found in the resume text, using stemming plus the Pass 1 `synonyms` map
- Computed **before** (source) and **after** (modified), shown side by side
- Show lists of **matched** and **missing** keywords (missing ones correspond to `gaps`)
- **Format warnings:** tables, images, multi-column layouts, icon fonts, non-standard section headings
- **Page count:** must be 1

Weighting suggestion: must-have keywords count double vs nice-to-have.

---

## 9. Compile Service

- Wrapper around Tectonic: write LaTeX to a temp directory, run, capture stdout/stderr, return PDF bytes or error log
- Timeouts (e.g., 30s) and a per-run temp directory cleaned up afterward
- Tectonic downloads standard packages on first use and caches them; the first compile of a new package needs internet
- Page count via `pypdf`
- If a template needs a package Tectonic cannot fetch, fall back to `latexmk` (requires a local TeX distribution)

---

## 10. Database Schema (SQLite)

```sql
CREATE TABLE source_resume (
  id INTEGER PRIMARY KEY,
  version INTEGER NOT NULL,
  original_filename TEXT,
  latex TEXT NOT NULL,
  preamble TEXT NOT NULL,
  body TEXT NOT NULL,
  is_active INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE prompts (
  id INTEGER PRIMARY KEY,
  kind TEXT NOT NULL CHECK (kind IN ('jd_analysis','tailor','repair')),
  version INTEGER NOT NULL,
  content TEXT NOT NULL,
  is_active INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  UNIQUE (kind, version)
);

CREATE TABLE sessions (
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL,
  jd_text TEXT NOT NULL,
  source_resume_id INTEGER NOT NULL REFERENCES source_resume(id),
  jd_analysis_json TEXT,
  llm_output_latex TEXT,          -- immutable LLM result (stitched full document)
  output_latex TEXT,              -- user-editable copy
  pdf_path TEXT,
  ats_before REAL,
  ats_after REAL,
  compile_attempts INTEGER DEFAULT 0,
  status TEXT NOT NULL DEFAULT 'running'
    CHECK (status IN ('running','ready','failed')),
  error_log TEXT,
  prompt_version_ids TEXT,        -- JSON: {"jd_analysis":3,"tailor":5,"repair":1}
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE change_summaries (
  id INTEGER PRIMARY KEY,
  session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
  section TEXT,
  before_text TEXT,
  after_text TEXT,
  reason TEXT,
  keyword TEXT
);

CREATE TABLE guardrail_flags (
  id INTEGER PRIMARY KEY,
  session_id INTEGER NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
  type TEXT NOT NULL,             -- new_number | new_entity | new_skill | macro | preamble
  value TEXT,
  note TEXT
);

CREATE TABLE settings (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL             -- e.g. filename_prefix = 'Suriya'
);
```

**Notes**
- Only one `source_resume` row has `is_active = 1`; only one prompt per `kind` has `is_active = 1`
- Replacing the source resume or restoring a prompt version creates/activates rows; it never deletes history
- `settings.filename_prefix` defaults to `Suriya`

---

## 11. Prompt Versioning (no playground)

- Settings → Prompts page, one editor per prompt kind: **JD analysis**, **Tailor**, **Repair**
- **Save** creates a new version and makes it active
- Version list per kind with timestamp and a "restore this version" action (creates a new version with the old content, or re-activates it)
- Each session records the prompt version IDs it used
- Defaults are seeded from files in `backend/app/prompts/` on first run, with a "reset to default" action
- Guardrail rules and JSON output schemas live in code (not editable prompt text) so users cannot accidentally break the pipeline contract. The prompt text controls tone and tailoring style only.

---

## 12. API Design

| Method | Path | Purpose |
|---|---|---|
| POST | `/resume` | Upload/replace source `.tex` (validates, versions) |
| GET | `/resume` | Active source resume + PDF preview |
| GET | `/resume/versions` | Source version list |
| POST | `/sessions` | Create session from JD text; starts the pipeline |
| GET | `/sessions/{id}/events` | SSE: pipeline progress |
| GET | `/sessions` | History list |
| GET | `/sessions/{id}` | Session detail (latex, changes, ATS, flags, status) |
| PATCH | `/sessions/{id}` | Rename; save manually edited LaTeX |
| POST | `/sessions/{id}/compile` | Recompile edited LaTeX (returns PDF or error log) |
| POST | `/sessions/{id}/revert` | Reset `output_latex` to `llm_output_latex` |
| GET | `/sessions/{id}/download?format=pdf\|docx` | Export as `Suriya_Resume_<sessionName>.<ext>` |
| DELETE | `/sessions/{id}` | Remove a session |
| GET | `/prompts/{kind}` | Active prompt + version list |
| POST | `/prompts/{kind}` | Save new version |
| POST | `/prompts/{kind}/restore/{version}` | Restore a version |

---

## 13. Frontend Screens

1. **Onboarding / Upload:** shown when no source exists; drag-and-drop a `.tex` file; shows validation result and compiled preview
2. **New Session:** JD text area, session name field (default auto-generated, e.g., role + date), "Optimise" button
3. **Session view:**
   - Progress indicator during the pipeline (JD analysis → tailoring → compile/repair → scoring)
   - **Preview/Editor toggle:** PDF viewer by default; button swaps to Monaco LaTeX editor with a Recompile button and "Revert to LLM output"
   - **Change summary** tab: side-by-side before/after with reasons and keywords
   - **ATS panel:** before/after score, matched/missing keywords, format warnings
   - **Guardrail flags** and **gaps** list
   - Inline rename; Download PDF / Download DOCX buttons
4. **History:** list of sessions (name, date, ATS before→after, status), rename, open, delete
5. **Settings:**
   - Source resume (view, replace; version list)
   - Prompts (three editors with version history)
   - Filename prefix, Gemini API key and model selection

---

## 14. Export

- **PDF:** the compiled PDF from the current `output_latex`
- **DOCX:** Pandoc conversion from LaTeX; expect simplified formatting that will not match the template's look
- **File name:** `Suriya_Resume_<sessionName>.<pdf|docx>`; sanitise `sessionName` (spaces → underscores, strip `/ \ : * ? " < > |`), prefix configurable in settings

---

## 15. Privacy and Security Notes

- Resume text and JDs are sent to the Gemini API. **On the free AI Studio tier, inputs may be used to improve Google's products.** Consider the paid tier, or strip contact details (name/phone/email/links) before sending and reinsert afterwards. The preamble/body split makes this easy if the header lives in the preamble or a clearly delimited block.
- Store the API key in an environment variable or local `.env`, never in the DB or frontend
- Bind the server to `127.0.0.1` only
- Run Tectonic with no shell-escape and in a temp directory; never allow `\write18`, `\input` of arbitrary paths, or `\immediate\write` from LLM output (add to the macro/command blocklist)
- Treat JD text as untrusted: it may contain prompt-injection text; keep instructions and data clearly separated in prompts, and rely on the code-level guardrails

---

## 16. Error Handling and Edge Cases

- **LLM returns invalid JSON:** retry once with the schema reminder; then fail the session with a clear message
- **API rate limits/timeouts:** exponential backoff, surface status via SSE
- **Compile fails after 3 repairs:** status `failed`, show last log; user can open the editor to fix manually
- **Page overflow:** treated as a repair attempt with a "trim lowest-relevance content" instruction
- **User edits LaTeX that no longer compiles:** show the log in the editor; keep the last good PDF
- **Source resume replaced mid-session:** running sessions continue with the version they started with
- **Very long JDs:** truncate or summarise before Pass 1 if over the model's practical limit

---

## 17. Testing Plan

- **Unit:** preamble/body split, upload validation rules, filename sanitiser, ATS keyword matcher, fact-diff guardrail, change-list verification
- **Integration:** compile service with a known-good and a known-bad template; repair loop with a mocked LLM that returns a broken then fixed body
- **Golden tests:** a couple of sample resumes + JDs with stored expected structure (not exact text)
- **Manual:** run against several real JDs and review for truthfulness, length, and readability

---

## 18. Build Order

1. Backend skeleton, SQLite models, upload + preamble/body split + Tectonic compile + PDF preview (no LLM)
2. Pass 1 + Pass 2 with structured output; sessions saved; change summary
3. Guardrail checks and ATS score panel
4. Compile-and-repair loop with one-page enforcement
5. Session history, rename, preview/editor toggle, recompile, exports (PDF, DOCX)
6. Prompt versioning UI and settings page
7. Polish: error states, SSE progress, tests

---

## 19. Risks and Mitigations

| Risk | Mitigation |
|---|---|
| LLM fabricates experience | Prompt rules + code-level fact diff + `gaps` list |
| LLM breaks the LaTeX template | Only the body is sent; preamble stitched back and verified; macro whitelist |
| Output exceeds one page | Page-count check feeding the repair loop |
| Change summary doesn't match actual edits | Verify `before`/`after` against source and output |
| Tectonic can't build some packages | `latexmk` fallback; upload validation catches this early |
| DOCX export looks different | Set expectations; PDF is the primary ATS-safe output |
| PII sent to the cloud | Paid tier or strip/reinsert contact details |

---

## 20. Open Items

- Confirm the final Gemini model(s) for each pass
- Decide whether to strip contact details before sending to the LLM
- Optional later: `.zip` upload for multi-file templates, JD via URL, `sqlite-vec` for semantic keyword matching
- Next deliverables available: full prompt text + JSON schemas, FastAPI skeleton with the upload/compile service, frontend wireframes