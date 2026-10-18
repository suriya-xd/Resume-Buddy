"""
Sessions router: create, list, get, patch, compile, revert, download, delete, SSE events.
"""
import asyncio
import json
import os
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Optional, AsyncGenerator

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session as DBSession

from ..db import get_db, Session as SessionModel, SourceResume, GuardrailFlag, ChangeSummary, Setting
from ..services.compile import compile_latex, get_page_count, CompileError
from ..services.ats import compute_ats_score, extract_resume_text, check_ats_format_warnings
from ..services.export import get_pdf_filename, get_docx_filename, export_docx
from ..services.pipeline import run_pipeline, _get_active_prompt, _save_pdf
from ..services.latex_split import validate_and_split, stitch
from ..llm.gemini import run_add_skill, run_repair, run_judge_agent, run_remove_point

router = APIRouter(prefix="/sessions", tags=["sessions"])

# In-memory SSE queues per session_id
_sse_queues: dict[int, asyncio.Queue] = {}
_active_tasks: set[asyncio.Task] = set()


class CreateSessionRequest(BaseModel):
    jd_text: str
    name: Optional[str] = None


class PatchSessionRequest(BaseModel):
    name: Optional[str] = None
    output_latex: Optional[str] = None


class AddGapRequest(BaseModel):
    skill: str


class RemovePointRequest(BaseModel):
    point_id: Optional[str] = None
    point_text: str
    reason: Optional[str] = None


def _get_setting(db: DBSession, key: str, default: str = "") -> str:
    from ..db.models import Setting
    row = db.query(Setting).filter(Setting.key == key).first()
    return row.value if row else default


def _auto_session_name(jd_analysis: dict = None) -> str:
    """Generate an auto session name."""
    now = datetime.utcnow().strftime("%Y%m%d_%H%M")
    if jd_analysis:
        role = jd_analysis.get("role_title", "")
        if role:
            role_slug = role[:30].replace(" ", "_")
            return f"{role_slug}_{now}"
    return f"Session_{now}"


@router.post("")
async def create_session(
    req: CreateSessionRequest,
    db: DBSession = Depends(get_db),
):
    """Create a new optimization session and start the pipeline."""
    source = db.query(SourceResume).filter(SourceResume.is_active == 1).first()
    if not source:
        raise HTTPException(400, "No source resume uploaded. Please upload a .tex file first.")

    if not req.jd_text.strip():
        raise HTTPException(400, "Job description text cannot be empty")

    session_name = req.name or _auto_session_name()

    session = SessionModel(
        name=session_name,
        jd_text=req.jd_text,
        source_resume_id=source.id,
        status="running",
    )
    db.add(session)
    db.commit()
    db.refresh(session)

    session_id = session.id
    _sse_queues[session_id] = asyncio.Queue()

    async def progress_callback(event: str, data: dict):
        q = _sse_queues.get(session_id)
        if q:
            await q.put({"event": event, "data": data})

    async def run_and_cleanup():
        from ..db.session import SessionLocal
        db2 = SessionLocal()
        try:
            await run_pipeline(session_id, db2, progress_callback)
        finally:
            db2.close()
            # Signal SSE done
            q = _sse_queues.get(session_id)
            if q:
                await q.put(None)  # sentinel

    task = asyncio.create_task(run_and_cleanup())
    _active_tasks.add(task)
    task.add_done_callback(_active_tasks.discard)

    return {"id": session_id, "name": session_name, "status": "running"}


@router.get("/{session_id}/events")
async def session_events(session_id: int, db: DBSession = Depends(get_db)):
    """SSE endpoint for pipeline progress."""
    session = db.query(SessionModel).filter(SessionModel.id == session_id).first()
    if not session:
        raise HTTPException(404, "Session not found")

    async def event_generator() -> AsyncGenerator[str, None]:
        # If session is already done, just send current status
        if session.status in ("ready", "failed"):
            data = json.dumps({"status": session.status})
            yield f"event: status\ndata: {data}\n\n"
            return

        q = _sse_queues.get(session_id)
        if not q:
            # Create a queue for this session (pipeline may already be running)
            q = asyncio.Queue()
            _sse_queues[session_id] = q

        while True:
            try:
                msg = await asyncio.wait_for(q.get(), timeout=30)
            except asyncio.TimeoutError:
                yield "event: heartbeat\ndata: {}\n\n"
                continue

            if msg is None:  # sentinel: pipeline done
                break

            event = msg.get("event", "progress")
            data = json.dumps(msg.get("data", {}))
            yield f"event: {event}\ndata: {data}\n\n"

        # Clean up queue
        _sse_queues.pop(session_id, None)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("")
def list_sessions(db: DBSession = Depends(get_db)):
    """List all sessions (history)."""
    sessions = db.query(SessionModel).order_by(SessionModel.created_at.desc()).all()
    return [
        {
            "id": s.id,
            "name": s.name,
            "status": s.status,
            "ats_before": s.ats_before,
            "ats_after": s.ats_after,
            "created_at": s.created_at,
            "updated_at": s.updated_at,
        }
        for s in sessions
    ]


@router.get("/{session_id}")
def get_session(session_id: int, db: DBSession = Depends(get_db)):
    """Get full session detail."""
    session = db.query(SessionModel).filter(SessionModel.id == session_id).first()
    if not session:
        raise HTTPException(404, "Session not found")

    changes = [
        {
            "id": c.id,
            "section": c.section,
            "before_text": c.before_text,
            "after_text": c.after_text,
            "reason": c.reason,
            "keyword": c.keyword,
        }
        for c in session.change_summaries
    ]

    flags = [
        {
            "id": f.id,
            "type": f.type,
            "value": f.value,
            "note": f.note,
        }
        for f in session.guardrail_flags
    ]

    guardrail_flags = [f for f in flags if f["type"] != "gap"]
    gaps = [f["value"] for f in flags if f["type"] == "gap"]

    jd_analysis = None
    if session.jd_analysis_json:
        try:
            jd_analysis = json.loads(session.jd_analysis_json)
        except Exception:
            pass

    judge_analysis = None
    if session.judge_analysis_json:
        try:
            judge_analysis = json.loads(session.judge_analysis_json)
        except Exception:
            pass

    # Compute ATS keyword lists if analysis is available
    ats_matched = []
    ats_missing = []
    format_warnings = []
    if jd_analysis and session.output_latex:
        output_text = extract_resume_text(session.output_latex)
        _, ats_matched, ats_missing = compute_ats_score(output_text, jd_analysis)
        format_warnings = check_ats_format_warnings(session.output_latex)

    return {
        "id": session.id,
        "name": session.name,
        "status": session.status,
        "jd_text": session.jd_text,
        "jd_analysis": jd_analysis,
        "output_latex": session.output_latex,
        "llm_output_latex": session.llm_output_latex,
        "pdf_path": session.pdf_path,
        "ats_before": session.ats_before,
        "ats_after": session.ats_after,
        "ats_matched_keywords": ats_matched,
        "ats_missing_keywords": ats_missing,
        "ats_format_warnings": format_warnings,
        "compile_attempts": session.compile_attempts,
        "error_log": session.error_log,
        "changes": changes,
        "guardrail_flags": guardrail_flags,
        "gaps": gaps,
        "judge_analysis": judge_analysis,
        "prompt_version_ids": session.prompt_version_ids,
        "created_at": session.created_at,
        "updated_at": session.updated_at,
    }


@router.patch("/{session_id}")
def patch_session(
    session_id: int,
    req: PatchSessionRequest,
    db: DBSession = Depends(get_db),
):
    """Rename session or save edited LaTeX."""
    session = db.query(SessionModel).filter(SessionModel.id == session_id).first()
    if not session:
        raise HTTPException(404, "Session not found")

    if req.name is not None:
        session.name = req.name
    if req.output_latex is not None:
        session.output_latex = req.output_latex

    session.updated_at = datetime.utcnow().isoformat()
    db.commit()
    return {"id": session.id, "name": session.name, "status": session.status}


@router.post("/{session_id}/compile")
def recompile_session(session_id: int, db: DBSession = Depends(get_db)):
    """Recompile the user-edited LaTeX and update the PDF."""
    session = db.query(SessionModel).filter(SessionModel.id == session_id).first()
    if not session:
        raise HTTPException(404, "Session not found")

    if not session.output_latex:
        raise HTTPException(400, "No LaTeX to compile")

    try:
        pdf_bytes = compile_latex(session.output_latex)
        pages = get_page_count(pdf_bytes)
    except CompileError as e:
        return {"success": False, "error_log": e.log or str(e)}

    # Save PDF
    from ..services.pipeline import _save_pdf
    pdf_path = _save_pdf(session_id, pdf_bytes)
    session.pdf_path = pdf_path
    session.updated_at = datetime.utcnow().isoformat()
    db.commit()

    import base64
    return {
        "success": True,
        "pages": pages,
        "pdf_base64": base64.b64encode(pdf_bytes).decode(),
    }


@router.post("/{session_id}/revert")
def revert_session(session_id: int, db: DBSession = Depends(get_db)):
    """Revert output_latex to the original LLM output."""
    session = db.query(SessionModel).filter(SessionModel.id == session_id).first()
    if not session:
        raise HTTPException(404, "Session not found")

    session.output_latex = session.llm_output_latex
    session.updated_at = datetime.utcnow().isoformat()
    db.commit()
    return {"id": session.id, "status": "reverted"}


@router.get("/{session_id}/preview")
def preview_session(
    session_id: int,
    db: DBSession = Depends(get_db),
):
    """Serve session PDF inline for preview."""
    session = db.query(SessionModel).filter(SessionModel.id == session_id).first()
    if not session:
        raise HTTPException(404, "Session not found")

    if not session.pdf_path or not Path(session.pdf_path).exists():
        if session.output_latex:
            try:
                pdf_bytes = compile_latex(session.output_latex)
            except CompileError as e:
                raise HTTPException(500, f"Compilation failed: {e.log or str(e)}")
        else:
            raise HTTPException(404, "No PDF available for this session")
    else:
        pdf_bytes = Path(session.pdf_path).read_bytes()

    prefix = _get_setting(db, "filename_prefix", "Suriya")
    filename = get_pdf_filename(prefix, session.name)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{filename}"'},
    )


@router.get("/{session_id}/download")
def download_session(
    session_id: int,
    format: str = Query("pdf", pattern="^(pdf|docx)$"),
    inline: bool = Query(False),
    db: DBSession = Depends(get_db),
):
    """Download session as PDF or DOCX."""
    session = db.query(SessionModel).filter(SessionModel.id == session_id).first()
    if not session:
        raise HTTPException(404, "Session not found")

    if session.status != "ready":
        raise HTTPException(400, f"Session is not ready (status: {session.status})")

    prefix = _get_setting(db, "filename_prefix", "Suriya")

    if format == "pdf":
        if not session.pdf_path or not Path(session.pdf_path).exists():
            # Recompile
            try:
                pdf_bytes = compile_latex(session.output_latex)
            except CompileError as e:
                raise HTTPException(500, f"Compilation failed: {e.log or str(e)}")
        else:
            pdf_bytes = Path(session.pdf_path).read_bytes()

        filename = get_pdf_filename(prefix, session.name)
        disposition = "inline" if inline else "attachment"
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'{disposition}; filename="{filename}"'},
        )

    elif format == "docx":
        filename = get_docx_filename(prefix, session.name)
        with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as tmp:
            tmp_path = Path(tmp.name)

        try:
            export_docx(session.output_latex, tmp_path)
            docx_bytes = tmp_path.read_bytes()
        except Exception as e:
            raise HTTPException(500, f"DOCX export failed: {e}")
        finally:
            tmp_path.unlink(missing_ok=True)

        return Response(
            content=docx_bytes,
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )


@router.delete("/{session_id}")
def delete_session(session_id: int, db: DBSession = Depends(get_db)):
    """Delete a session."""
    session = db.query(SessionModel).filter(SessionModel.id == session_id).first()
    if not session:
        raise HTTPException(404, "Session not found")

    # Delete PDF file
    if session.pdf_path:
        Path(session.pdf_path).unlink(missing_ok=True)

    db.delete(session)
    db.commit()
    return {"deleted": session_id}


@router.post("/{session_id}/add-gap")
async def add_gap_skill(
    session_id: int,
    req: AddGapRequest,
    db: DBSession = Depends(get_db),
):
    """Incorporate an identified gap skill into the tailored resume upon user confirmation."""
    session = db.query(SessionModel).filter(SessionModel.id == session_id).first()
    if not session:
        raise HTTPException(404, "Session not found")
    if session.status != "ready":
        raise HTTPException(400, "Session is not ready")

    skill = req.skill.strip()
    if not skill:
        raise HTTPException(400, "Skill cannot be empty")

    api_key = _get_setting(db, "gemini_api_key")
    if not api_key:
        raise HTTPException(400, "Gemini API key not configured")

    model = _get_setting(db, "gemini_model_pass2", "gemini-3.8-flash")
    model_repair = _get_setting(db, "gemini_model_repair", "gemini-3.8-flash")

    # Split current output latex into preamble and body
    try:
        preamble, body = validate_and_split(session.output_latex)
    except Exception as e:
        raise HTTPException(500, f"Failed to parse resume LaTeX: {e}")

    # Call LLM to add the skill
    try:
        add_result = await asyncio.to_thread(run_add_skill, api_key, model, body, skill)
    except Exception as e:
        raise HTTPException(500, f"LLM failed to add skill: {e}")

    modified_body = add_result.get("modified_body_latex", body)
    current_full = stitch(preamble, modified_body)

    # Compile validation & repair loop (up to 2 repair attempts if page count > 1)
    prompt_repair, _ = _get_active_prompt(db, "repair")

    pdf_bytes = None
    for attempt in range(2):
        try:
            pdf_bytes = await asyncio.to_thread(compile_latex, current_full)
            page_count = get_page_count(pdf_bytes)
            if page_count > 1:
                trim_log = (
                    f"The compiled resume is {page_count} pages but must be exactly 1 page. "
                    "Trim the lowest-relevance content or shorten descriptions to make it fit on one page."
                )
                modified_body = await asyncio.to_thread(
                    run_repair, api_key, model_repair, prompt_repair, modified_body, trim_log
                )
                current_full = stitch(preamble, modified_body)
                continue
            break
        except CompileError as e:
            modified_body = await asyncio.to_thread(
                run_repair, api_key, model_repair, prompt_repair, modified_body, e.log
            )
            current_full = stitch(preamble, modified_body)

    if not pdf_bytes:
        try:
            pdf_bytes = await asyncio.to_thread(compile_latex, current_full)
        except CompileError as e:
            raise HTTPException(400, f"LaTeX compilation failed after adding skill: {e.log or str(e)}")

    # Save PDF
    pdf_path = _save_pdf(session_id, pdf_bytes)
    session.pdf_path = pdf_path
    session.output_latex = current_full
    session.updated_at = datetime.utcnow().isoformat()

    # Add change summary
    change = ChangeSummary(
        session_id=session_id,
        section=add_result.get("section", "Technical Skills"),
        before_text=add_result.get("before", ""),
        after_text=add_result.get("after", ""),
        reason=add_result.get("reason", f"Added user-authorized skill: {skill}"),
        keyword=skill,
    )
    db.add(change)

    # Remove this gap from guardrail flags
    db.query(GuardrailFlag).filter(
        GuardrailFlag.session_id == session_id,
        GuardrailFlag.type == "gap",
        GuardrailFlag.value == skill,
    ).delete()

    # Recompute ATS score
    if session.jd_analysis_json:
        try:
            jd_analysis = json.loads(session.jd_analysis_json)
            output_text = extract_resume_text(modified_body)
            ats_after, _, _ = compute_ats_score(output_text, jd_analysis)
            session.ats_after = ats_after
        except Exception:
            pass

    db.commit()

    return {
        "success": True,
        "message": f"Added '{skill}' to resume",
        "section": add_result.get("section"),
        "ats_after": session.ats_after,
    }


@router.post("/{session_id}/judge")
async def run_judge_for_session(
    session_id: int,
    db: DBSession = Depends(get_db),
):
    """Run or re-run the Judge Agent for this session."""
    session = db.query(SessionModel).filter(SessionModel.id == session_id).first()
    if not session:
        raise HTTPException(404, "Session not found")
    if session.status != "ready":
        raise HTTPException(400, "Session is not ready")

    api_key = _get_setting(db, "gemini_api_key")
    if not api_key:
        raise HTTPException(400, "Gemini API key not configured")

    model = _get_setting(db, "gemini_model_pass1", "gemini-3.8-flash")
    jd_analysis = json.loads(session.jd_analysis_json) if session.jd_analysis_json else {}
    source = session.source_resume

    try:
        judge_result = await asyncio.to_thread(
            run_judge_agent, api_key, model, source.body, session.output_latex, session.jd_text, jd_analysis
        )
    except Exception as e:
        raise HTTPException(500, f"Judge agent failed: {e}")

    session.judge_analysis_json = json.dumps(judge_result)
    session.updated_at = datetime.utcnow().isoformat()
    db.commit()

    return judge_result


@router.post("/{session_id}/remove-point")
async def remove_irrelevant_point(
    session_id: int,
    req: RemovePointRequest,
    db: DBSession = Depends(get_db),
):
    """Remove a Judge-identified irrelevant point from the resume upon user confirmation."""
    session = db.query(SessionModel).filter(SessionModel.id == session_id).first()
    if not session:
        raise HTTPException(404, "Session not found")
    if session.status != "ready":
        raise HTTPException(400, "Session is not ready")

    point_text = req.point_text.strip()
    if not point_text:
        raise HTTPException(400, "Point text cannot be empty")

    api_key = _get_setting(db, "gemini_api_key")
    if not api_key:
        raise HTTPException(400, "Gemini API key not configured")

    model = _get_setting(db, "gemini_model_pass2", "gemini-3.8-flash")
    model_repair = _get_setting(db, "gemini_model_repair", "gemini-3.8-flash")

    try:
        preamble, body = validate_and_split(session.output_latex)
    except Exception as e:
        raise HTTPException(500, f"Failed to parse resume LaTeX: {e}")

    try:
        remove_result = await asyncio.to_thread(
            run_remove_point, api_key, model, body, point_text, req.reason or ""
        )
    except Exception as e:
        raise HTTPException(500, f"LLM failed to remove point: {e}")

    modified_body = remove_result.get("modified_body_latex", body)
    current_full = stitch(preamble, modified_body)

    prompt_repair, _ = _get_active_prompt(db, "repair")
    pdf_bytes = None
    for attempt in range(2):
        try:
            pdf_bytes = await asyncio.to_thread(compile_latex, current_full)
            page_count = get_page_count(pdf_bytes)
            if page_count > 1:
                trim_log = "The resume is more than 1 page. Trim lower relevance items to fit on 1 page."
                modified_body = await asyncio.to_thread(
                    run_repair, api_key, model_repair, prompt_repair, modified_body, trim_log
                )
                current_full = stitch(preamble, modified_body)
                continue
            break
        except CompileError as e:
            modified_body = await asyncio.to_thread(
                run_repair, api_key, model_repair, prompt_repair, modified_body, e.log
            )
            current_full = stitch(preamble, modified_body)

    if not pdf_bytes:
        try:
            pdf_bytes = await asyncio.to_thread(compile_latex, current_full)
        except CompileError as e:
            raise HTTPException(400, f"LaTeX compilation failed after removing point: {e.log or str(e)}")

    pdf_path = _save_pdf(session_id, pdf_bytes)
    session.pdf_path = pdf_path
    session.output_latex = current_full
    session.updated_at = datetime.utcnow().isoformat()

    # Add change summary
    change = ChangeSummary(
        session_id=session_id,
        section=remove_result.get("section", "Experience / Skills"),
        before_text=point_text,
        after_text="(Removed by Judge)",
        reason=req.reason or "Removed irrelevant point per Judge recommendation",
        keyword=None,
    )
    db.add(change)

    # Update judge_analysis_json to remove this item
    if session.judge_analysis_json:
        try:
            judge_data = json.loads(session.judge_analysis_json)
            pts = judge_data.get("irrelevant_points", [])
            updated_pts = [p for p in pts if p.get("id") != req.point_id and p.get("point_text") != point_text]
            judge_data["irrelevant_points"] = updated_pts
            session.judge_analysis_json = json.dumps(judge_data)
        except Exception:
            pass

    # Recompute ATS score
    if session.jd_analysis_json:
        try:
            jd_analysis = json.loads(session.jd_analysis_json)
            output_text = extract_resume_text(modified_body)
            ats_after, _, _ = compute_ats_score(output_text, jd_analysis)
            session.ats_after = ats_after
        except Exception:
            pass

    db.commit()

    return {
        "success": True,
        "message": "Removed point from resume",
        "ats_after": session.ats_after,
    }
