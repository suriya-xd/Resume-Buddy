"""
Resume router: upload/replace source resume, get active, list versions.
"""
import base64
from datetime import datetime
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session as DBSession

from ..db import get_db, SourceResume
from ..services.latex_split import validate_and_split, LatexValidationError
from ..services.compile import compile_latex, get_page_count, CompileError
from ..services.ats import check_ats_format_warnings, extract_resume_text

router = APIRouter(prefix="/resume", tags=["resume"])


@router.post("")
async def upload_resume(
    file: UploadFile = File(...),
    db: DBSession = Depends(get_db),
):
    """Upload or replace the source resume (.tex file)."""
    if not file.filename.endswith(".tex"):
        raise HTTPException(400, "Only .tex files are accepted")

    raw = await file.read()
    try:
        latex = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(400, "File must be valid UTF-8 text")

    # Validate and split
    try:
        preamble, body = validate_and_split(latex, file.filename)
    except LatexValidationError as e:
        raise HTTPException(400, str(e))

    # Compile validation
    try:
        pdf_bytes = compile_latex(latex)
    except CompileError as e:
        raise HTTPException(400, f"LaTeX compilation failed: {e.log or str(e)}")

    # Page count check
    try:
        pages = get_page_count(pdf_bytes)
    except CompileError as e:
        raise HTTPException(400, str(e))

    if pages != 1:
        raise HTTPException(400, f"Resume must be exactly 1 page, but compiled to {pages} pages")

    # Deactivate all previous source resumes
    db.query(SourceResume).filter(SourceResume.is_active == 1).update({"is_active": 0})

    # Get next version number
    latest = db.query(SourceResume).order_by(SourceResume.version.desc()).first()
    next_version = (latest.version + 1) if latest else 1

    # Create new source resume
    source = SourceResume(
        version=next_version,
        original_filename=file.filename,
        latex=latex,
        preamble=preamble,
        body=body,
        is_active=1,
    )
    db.add(source)
    db.commit()
    db.refresh(source)

    # ATS format warnings
    warnings = check_ats_format_warnings(latex)

    return {
        "id": source.id,
        "version": source.version,
        "filename": source.original_filename,
        "created_at": source.created_at,
        "ats_format_warnings": warnings,
        "pdf_base64": base64.b64encode(pdf_bytes).decode(),
        "pages": pages,
    }


@router.get("")
def get_active_resume(db: DBSession = Depends(get_db)):
    """Get the active source resume."""
    source = db.query(SourceResume).filter(SourceResume.is_active == 1).first()
    if not source:
        raise HTTPException(404, "No source resume uploaded yet")

    warnings = check_ats_format_warnings(source.latex)

    return {
        "id": source.id,
        "version": source.version,
        "filename": source.original_filename,
        "created_at": source.created_at,
        "ats_format_warnings": warnings,
        "preamble": source.preamble,
        "body": source.body,
    }


@router.get("/versions")
def get_resume_versions(db: DBSession = Depends(get_db)):
    """List all source resume versions."""
    sources = db.query(SourceResume).order_by(SourceResume.version.desc()).all()
    return [
        {
            "id": s.id,
            "version": s.version,
            "filename": s.original_filename,
            "is_active": bool(s.is_active),
            "created_at": s.created_at,
        }
        for s in sources
    ]


@router.get("/preview")
def get_resume_preview(db: DBSession = Depends(get_db)):
    """Compile and return a PDF preview of the active source resume."""
    source = db.query(SourceResume).filter(SourceResume.is_active == 1).first()
    if not source:
        raise HTTPException(404, "No source resume uploaded yet")

    try:
        pdf_bytes = compile_latex(source.latex)
    except CompileError as e:
        raise HTTPException(500, f"Compilation failed: {e.log or str(e)}")

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": "inline; filename=source_resume.pdf"},
    )
