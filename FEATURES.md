# Resume Optimizer (Resume-Buddy) — Feature Catalog
## 🌟 Overview

**Resume Optimizer (Resume-Buddy)** is a local, privacy-respecting, AI-assisted platform engineered specifically for **LaTeX resumes**. It dynamically adapts a candidate's resume to a target job description (JD) to pass Applicant Tracking Systems (ATS) while enforcing strict truthfulness, structural integrity, and a hard one-page limit.

---

## 📄 1. Source Resume Management & LaTeX Engine

* **LaTeX-Native Source Master**:
  * Direct upload and storage of single-file `.tex` master resumes.
  * Preserves original document typography, layouts, packages, and custom stylistic environments.
* **Deterministic Preamble / Body Splitting**:
  * Intelligently parses and splits resumes into an immutable `preamble` (document class, geometry, styling packages, macros) and a mutable `body`.
  * Protects the preamble against LLM tampering—ensuring layout and style definitions remain 100% stable.
* **Strict Pre-Upload Validation**:
  * UTF-8 character encoding verification.
  * Structural checks ensuring exactly one `\documentclass`, `\begin{document}`, and `\end{document}`.
  * Self-contained template enforcement: detects and disallows external file dependencies (`\input`, `\include`, `\includegraphics`, custom `.cls`/`.sty`).
* **One-Page Enforcer**:
  * Uses `Tectonic` and `pypdf` to guarantee the uploaded source resume compiles to exactly **1 page** before allowing it into the system.
* **Versioned Master Resume History**:
  * Every new upload creates a new active version without deleting past versions.
  * Past optimization sessions remain locked to the specific source resume version they were created with.
* **Live In-App PDF Preview**:
  * Immediate visual verification of the compiled master resume on initial upload and in the settings view.

---

## ⚡ 2. Multi-Stage AI Tailoring Pipeline

* **Pass 1 — Structured Job Description Analysis**:
  * Extracts metadata: Target Role Title, Seniority Level, and Domain.
  * Classifies skills into **Must-Have Skills** vs. **Nice-to-Have Skills**.
  * Identifies core responsibilities and essential ATS keywords.
  * Generates an intelligent **Synonym Mapping Dictionary** for flexible ATS scoring without redundant LLM calls.
* **Pass 2 — Precision Resume Tailoring**:
  * Sends only the mutable body (preamble is kept secure on the server) along with Pass 1 analysis and raw JD.
  * **Balanced Editing Strategy**: Rewrites bullet points to highlight quantified achievements and aligned keywords without wiping out authentic experience.
  * **Factual Invariance**: Locks candidate contact details, employers, job titles, dates, degrees, and academic institutions against alteration.
  * Generates a structured JSON change log detailing modified sections, before/after snippets, rationale, and targeted keywords.
  * Surfaced **Gaps List**: Highlights JD requirements missing from the candidate's background rather than fabricating experience.
* **Real-Time Progress Streaming (SSE)**:
  * Server-Sent Events (SSE) feed live step-by-step progress updates to the UI (`JD Analysis` ➔ `Tailoring` ➔ `Guardrails` ➔ `LaTeX Compile` ➔ `Complete`).
* **Autonomous Self-Healing Repair Loop**:
  * If LaTeX compilation fails or output exceeds 1 page, compiler error logs or page-overflow diagnostics are piped directly back to the LLM.
  * The LLM executes surgical fixes or trims low-relevance content (up to 3 automated iterations).

---

## 🛡️ 3. Anti-Hallucination Guardrails & Safety Layer

A dual-tier safety architecture combining prompt constraints with deterministic backend code checks:

* **Preamble Integrity Guarantee**:
  * Cryptographic verification confirming the document preamble is byte-for-byte identical to the original source.
* **Macro Whitelist Validation**:
  * Blocks arbitrary LaTeX packages or undeclared macros; only macros existing in the original master document or safe standard sets are permitted.
* **Fact-Diffing Engine**:
  * Automatically inspects source vs. generated resume text to extract numbers, percentages, metrics, dates, company names, institutions, and tools.
  * Flags newly introduced unearned metrics, dates, or tools as guardrail warnings.
* **Change-List Integrity Verification**:
  * Verifies every reported change: validates that the `before` text existed in the source document and the `after` text appears in the generated output.
* **Audit Dashboard**:
  * Visual Guardrails tab in the session view reporting all safety flags, verification statuses, and gap summaries.

---

## 🤝 4. Human-in-the-Loop Interactive Refinement

* **1-Click Missing Skill (Gap) Integration**:
  * Users can review skills identified in the JD that were omitted from the resume.
  * With one click, the user can approve a gap skill; the backend calls a targeted LLM agent to naturally integrate the skill into the appropriate technical section while enforcing the 1-page ceiling.
* **AI Judge Agent (Hiring Manager Critique)**:
  * An integrated Senior Hiring Manager LLM evaluates the tailored resume against the target role.
  * Identifies low-impact, outdated, or irrelevant points/bullets that distract from the candidate's core qualifications.
  * Explains why a specific point should be trimmed to elevate resume signal.
* **1-Click Irrelevant Point Removal**:
  * Allows the candidate to accept the Judge’s recommendation with a single click.
  * Automatically cleanses the LaTeX body, recompiles the PDF, and updates the ATS score.
* **Re-Judge on Demand**:
  * Ability to re-trigger the Judge Agent critique at any point during review.

---

## 🎯 5. ATS Scoring & Compliance Diagnostics

* **Deterministic Keyword Matching Engine**:
  * Calculates match percentages based on Pass 1 must-have skills, nice-to-have skills, and keywords.
  * Word stemming and synonym recognition (e.g., matching "PostgreSQL" with "Postgres").
  * Must-have skills carry 2x weight relative to nice-to-have skills.
* **Before vs. After Scoring Comparison**:
  * Clear numerical ATS score comparison displaying pre-tailoring vs. post-tailoring performance.
* **Visual ATS Score Ring**:
  * Sleek radial score indicator with color-coded qualification tiers.
* **Keyword Breakdown Badges**:
  * Interactive view of **Matched Keywords** and **Missing Keywords / Gaps**.
* **ATS Format Compatibility Warnings**:
  * Proactive scanning for parsing hazards that disrupt automated parsers:
    * Tables (`\begin{tabular}`)
    * Multi-column environments (`\begin{multicols}`)
    * Custom icon fonts (`fontawesome`, `pifont`)
    * Complex graphics (`tikz`, `picture`)
    * Non-standard section headings

---

## 💻 6. Split-View Workspace & In-Browser Monaco Editor

* **Dual-Mode Viewer**:
  * Seamless one-click switching between high-fidelity embedded PDF preview (`react-pdf`) and source code editor.
* **Monaco LaTeX Code Editor**:
  * Syntax highlighting, line numbers, and indentation for LaTeX.
  * Live in-editor **Recompile** action to instantly test manual LaTeX edits.
  * Inline compiler error feedback reporting exact syntax issues.
* **Rollback to Original LLM Output**:
  * One-click "Revert to LLM Output" button restores original generated LaTeX if manual edits break styling or formatting.
* **Side-by-Side Change Summary**:
  * Collapsible diff cards showing sections, previous text, new text, rationale, and target keywords.

---

## 📂 7. Session History & Export Capabilities

* **Intelligent Auto-Naming**:
  * Sessions automatically named based on analyzed job title and timestamp (e.g., `Senior_Backend_Engineer_20261018`).
* **Inline Session Renaming**:
  * Editable session title directly in the session workspace header.
* **Comprehensive History Dashboard**:
  * Sortable overview of all past sessions showing session name, creation timestamp, status badge (`Ready`, `Running`, `Failed`), and ATS progression (`before ➔ after`).
* **Multi-Format Export**:
  * **PDF Export**: Instant download of the compiled, one-page PDF.
  * **DOCX Export**: Integrated `Pandoc` conversion for applications requiring Word documents.
  * Clean filename sanitization with customizable user prefix (`<Prefix>_Resume_<SessionName>.<ext>`).
* **Session Deletion & Cleanup**:
  * Full session removal including disk cleanup of generated PDF artifacts and database records.

---

## ⚙️ 8. Prompt Versioning & System Configuration

* **Prompt Management Engine**:
  * Dedicated prompt management for all three pipeline stages:
    1. **JD Analysis Prompt**
    2. **Tailoring Prompt**
    3. **Repair Prompt**
  * Create, update, and track prompt iterations with timestamps and version numbers.
  * Safe architecture: core JSON schemas and guardrail constraints are enforced in application code, preventing broken output formats during prompt experimentation.
* **Prompt Version Rollback**:
  * Restore any previous prompt version with a single click.
  * "Reset to Default" action to restore factory prompt templates.
* **Session-Level Prompt Tracking**:
  * Each session stores the exact prompt version IDs used to generate it for reproducible results.
* **System Settings & Key Management**:
  * In-app Google Gemini API key configuration with secure masking (`***`).
  * Instant API key validity status check.
  * Configurable model selectors for Pass 1, Pass 2, and Repair stages (e.g., `gemini-3.8-flash`, `gemini-2.5-pro`).
  * Configurable resume export filename prefix (defaults to user's name).

---

## 🛠️ Technical Specifications

| Component | Technology | Role |
|---|---|---|
| **Backend Framework** | FastAPI (Python 3.11+) | Async REST API, SSE Streaming, Background Tasks |
| **Database** | SQLite + SQLAlchemy | Zero-configuration local database for sessions and versioning |
| **AI / LLM Integration** | Google Gemini (`google-genai` SDK) | Structured JSON outputs for analysis, tailoring, judging, and repair |
| **LaTeX Compilation** | Tectonic / pdflatex | Fast, modern, self-contained LaTeX compiler engine |
| **Page Verification** | `pypdf` | Byte-level PDF inspection and page-count enforcement |
| **Document Conversion** | Pandoc | Conversion from tailored LaTeX to DOCX format |
| **Frontend Framework** | React 19 + TypeScript + Vite | Responsive, dark-themed modern SPA |
| **Code Editor** | Monaco Editor | In-browser LaTeX editing with live recompile |
| **PDF Rendering** | `react-pdf` (PDF.js) | In-browser PDF preview with zoom and page controls |
| **UI Design System** | Custom Vanilla CSS + Lucide Icons | High-performance, glassmorphic dark-mode interface |
