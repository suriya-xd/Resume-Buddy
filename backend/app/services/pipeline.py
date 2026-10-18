"""
Main pipeline service: orchestrates JD analysis → tailoring → compile → guardrails → ATS scoring.
SSE progress events are sent via an async generator.
"""
import asyncio
import json
import time
from datetime import datetime
from pathlib import Path
from typing import AsyncGenerator

from sqlalchemy.orm import Session as DBSession

from ..db.models import Session as SessionModel, ChangeSummary, GuardrailFlag, Setting, Prompt
from ..llm.gemini import run_jd_analysis, run_tailor, run_repair, run_judge_agent, LLMError
from ..services.compile import compile_latex, get_page_count, CompileError
from ..services.latex_split import stitch
from ..services.guardrails import run_guardrails
from ..services.ats import compute_ats_score, extract_resume_text


MAX_REPAIR_ATTEMPTS = 3
PDF_DIR = Path(__file__).parent.parent.parent.parent / "data" / "pdfs"
PDF_DIR.mkdir(exist_ok=True, parents=True)


def _get_setting(db: DBSession, key: str, default: str = "") -> str:
    row = db.query(Setting).filter(Setting.key == key).first()
    if row and row.value:
        return row.value
    import os
    env_val = os.environ.get(key.upper())
    if env_val:
        return env_val
    return default


def _get_active_prompt(db: DBSession, kind: str) -> str:
    row = db.query(Prompt).filter(Prompt.kind == kind, Prompt.is_active == 1).first()
    if not row:
        raise RuntimeError(f"No active prompt found for kind '{kind}'")
    return row.content, row.id


def _save_pdf(session_id: int, pdf_bytes: bytes) -> str:
    pdf_path = PDF_DIR / f"session_{session_id}.pdf"
    pdf_path.write_bytes(pdf_bytes)
    return str(pdf_path)


async def run_pipeline(
    session_id: int,
    db: DBSession,
    progress_callback=None,
) -> None:
    """
    Run the full pipeline for a session.
    progress_callback: optional async callable(event_name: str, data: dict)
    """

    async def emit(event: str, data: dict = None):
        if progress_callback:
            await progress_callback(event, data or {})

    session = db.query(SessionModel).filter(SessionModel.id == session_id).first()
    if not session:
        return

    source = session.source_resume
    jd_text = session.jd_text

    try:
        # Get settings
        api_key = _get_setting(db, "gemini_api_key")
        if not api_key:
            raise RuntimeError("Gemini API key not configured. Please set it in Settings.")
        
        model_pass1 = _get_setting(db, "gemini_model_pass1", "gemini-2.0-flash")
        model_pass2 = _get_setting(db, "gemini_model_pass2", "gemini-2.5-pro")
        model_repair = _get_setting(db, "gemini_model_repair", "gemini-2.0-flash")

        prompt_jda, prompt_jda_id = _get_active_prompt(db, "jd_analysis")
        prompt_tailor, prompt_tailor_id = _get_active_prompt(db, "tailor")
        prompt_repair, prompt_repair_id = _get_active_prompt(db, "repair")

        session.prompt_version_ids = json.dumps({
            "jd_analysis": prompt_jda_id,
            "tailor": prompt_tailor_id,
            "repair": prompt_repair_id,
        })
        db.commit()

        # ── Pass 1: JD Analysis ──────────────────────────────────────────────
        await emit("progress", {"step": "jd_analysis", "message": "Analysing job description..."})
        
        jd_analysis = await asyncio.to_thread(
            run_jd_analysis, api_key, model_pass1, prompt_jda, jd_text
        )
        
        session.jd_analysis_json = json.dumps(jd_analysis)
        db.commit()
        await emit("progress", {"step": "jd_analysis_done", "message": "JD analysis complete", "data": jd_analysis})

        # Compute ATS score BEFORE tailoring
        source_text = extract_resume_text(source.body)
        ats_before, _, _ = compute_ats_score(source_text, jd_analysis)
        session.ats_before = ats_before
        db.commit()

        # ── Pass 2: Tailor ───────────────────────────────────────────────────
        await emit("progress", {"step": "tailoring", "message": "Tailoring resume..."})
        
        tailor_result = await asyncio.to_thread(
            run_tailor, api_key, model_pass2, prompt_tailor,
            source.body, jd_text, jd_analysis
        )

        modified_body = tailor_result["modified_body_latex"]
        changes = tailor_result.get("changes", [])
        gaps = tailor_result.get("gaps", [])

        await emit("progress", {"step": "tailoring_done", "message": f"Tailoring done. {len(changes)} changes made."})

        # ── Guardrails ───────────────────────────────────────────────────────
        await emit("progress", {"step": "guardrails", "message": "Running guardrail checks..."})
        
        stitched_full = stitch(source.preamble, modified_body)
        guardrail_result = run_guardrails(
            source_preamble=source.preamble,
            source_body=source.body,
            output_preamble=source.preamble,  # preamble is never sent to LLM, so it's always the source
            output_body=modified_body,
            changes=changes,
            synonyms=jd_analysis.get("synonyms", {}),
        )

        # Save guardrail flags
        for flag in guardrail_result.flags:
            db.add(GuardrailFlag(
                session_id=session_id,
                type=flag["type"],
                value=flag.get("value", ""),
                note=flag.get("note", ""),
            ))
        db.commit()

        if guardrail_result.hard_fail:
            # Retry Pass 2 once
            await emit("progress", {"step": "guardrail_retry", "message": f"Guardrail hard fail: {guardrail_result.hard_fail_reason}. Retrying..."})
            
            tailor_result = await asyncio.to_thread(
                run_tailor, api_key, model_pass2, prompt_tailor,
                source.body, jd_text, jd_analysis
            )
            modified_body = tailor_result["modified_body_latex"]
            changes = tailor_result.get("changes", [])
            gaps = tailor_result.get("gaps", [])
            stitched_full = stitch(source.preamble, modified_body)
            
            # Re-run guardrails after retry
            guardrail_result = run_guardrails(
                source_preamble=source.preamble,
                source_body=source.body,
                output_preamble=source.preamble,
                output_body=modified_body,
                changes=changes,
                synonyms=jd_analysis.get("synonyms", {}),
            )
            if guardrail_result.hard_fail:
                raise RuntimeError(f"Guardrail hard fail after retry: {guardrail_result.hard_fail_reason}")

        # ── Save change summaries ─────────────────────────────────────────────
        for change in changes:
            db.add(ChangeSummary(
                session_id=session_id,
                section=change.get("section", ""),
                before_text=change.get("before", ""),
                after_text=change.get("after", ""),
                reason=change.get("reason", ""),
                keyword=change.get("keyword"),
            ))
        
        # Save gaps as guardrail flags of type "gap"
        for gap in gaps:
            db.add(GuardrailFlag(
                session_id=session_id,
                type="gap",
                value=gap,
                note="JD requirement not present in source resume",
            ))
        
        session.llm_output_latex = stitched_full
        session.output_latex = stitched_full
        db.commit()

        # ── Compile + Repair loop ─────────────────────────────────────────────
        await emit("progress", {"step": "compile", "message": "Compiling LaTeX..."})
        
        current_body = modified_body
        current_full = stitched_full
        compile_error_log = ""
        pdf_bytes = None
        
        for attempt in range(MAX_REPAIR_ATTEMPTS + 1):
            session.compile_attempts = attempt + 1
            db.commit()
            
            try:
                pdf_bytes = await asyncio.to_thread(compile_latex, current_full)
                
                # Check page count
                page_count = get_page_count(pdf_bytes)
                if page_count > 1:
                    if attempt >= MAX_REPAIR_ATTEMPTS:
                        raise CompileError(
                            f"Resume is {page_count} pages after {MAX_REPAIR_ATTEMPTS} repair attempts",
                            f"Page count is {page_count} (must be 1)"
                        )
                    
                    await emit("progress", {
                        "step": "repair",
                        "message": f"Resume is {page_count} pages. Trimming... (attempt {attempt + 1})"
                    })
                    trim_log = f"The compiled resume is {page_count} pages but must be exactly 1 page. Trim the lowest-relevance content to make it fit on one page. Remove bullets, shorten descriptions, or remove less relevant roles/projects."
                    
                    current_body = await asyncio.to_thread(
                        run_repair, api_key, model_repair, prompt_repair,
                        current_body, trim_log
                    )
                    current_full = stitch(source.preamble, current_body)
                    continue
                
                # Compile succeeded, page count OK
                break
                
            except CompileError as e:
                compile_error_log = e.log
                
                if attempt >= MAX_REPAIR_ATTEMPTS:
                    raise
                
                await emit("progress", {
                    "step": "repair",
                    "message": f"Compile failed. Repairing... (attempt {attempt + 1}/{MAX_REPAIR_ATTEMPTS})"
                })
                
                current_body = await asyncio.to_thread(
                    run_repair, api_key, model_repair, prompt_repair,
                    current_body, compile_error_log
                )
                current_full = stitch(source.preamble, current_body)
        
        # ── Save PDF ─────────────────────────────────────────────────────────
        pdf_path = _save_pdf(session_id, pdf_bytes)
        session.pdf_path = pdf_path
        session.output_latex = current_full
        session.llm_output_latex = current_full  # final repaired version
        
        # ── ATS score AFTER ───────────────────────────────────────────────────
        output_text = extract_resume_text(current_body)
        ats_after, matched, missing = compute_ats_score(output_text, jd_analysis)
        session.ats_after = ats_after

        # ── Judge Agent: Identify irrelevant points ─────────────────────────
        await emit("progress", {"step": "judge", "message": "Judge agent reviewing resume relevance against JD..."})
        try:
            judge_result = await asyncio.to_thread(
                run_judge_agent, api_key, model_pass1, source.body, current_body, jd_text, jd_analysis
            )
            session.judge_analysis_json = json.dumps(judge_result)
        except Exception as e:
            session.judge_analysis_json = json.dumps({
                "irrelevant_points": [],
                "overall_critique": f"Judge review completed with note: {e}",
            })

        session.status = "ready"
        session.updated_at = datetime.utcnow().isoformat()
        db.commit()

        await emit("done", {
            "session_id": session_id,
            "ats_before": ats_before,
            "ats_after": ats_after,
            "changes_count": len(changes),
            "gaps_count": len(gaps),
        })

    except (LLMError, CompileError, RuntimeError) as e:
        err_msg = str(e)
        log = getattr(e, 'log', '') or err_msg
        session.status = "failed"
        session.error_log = log
        session.updated_at = datetime.utcnow().isoformat()
        db.commit()
        await emit("error", {"message": err_msg, "log": log})
    
    except Exception as e:
        session.status = "failed"
        session.error_log = str(e)
        session.updated_at = datetime.utcnow().isoformat()
        db.commit()
        await emit("error", {"message": f"Unexpected error: {e}"})
