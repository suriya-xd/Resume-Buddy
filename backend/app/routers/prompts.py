"""
Prompts router: get active prompt, save new version, restore version.
"""
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import BaseModel
from sqlalchemy.orm import Session as DBSession

from ..db import get_db, Prompt

router = APIRouter(prefix="/prompts", tags=["prompts"])

VALID_KINDS = {"jd_analysis", "tailor", "repair"}


class SavePromptRequest(BaseModel):
    content: str


@router.get("/{kind}")
def get_prompt(
    kind: str = Path(...),
    db: DBSession = Depends(get_db),
):
    """Get the active prompt and full version history for a kind."""
    if kind not in VALID_KINDS:
        raise HTTPException(400, f"Invalid kind. Must be one of: {', '.join(VALID_KINDS)}")

    active = db.query(Prompt).filter(Prompt.kind == kind, Prompt.is_active == 1).first()
    versions = db.query(Prompt).filter(Prompt.kind == kind).order_by(Prompt.version.desc()).all()

    return {
        "kind": kind,
        "active": {
            "id": active.id,
            "version": active.version,
            "content": active.content,
            "created_at": active.created_at,
        } if active else None,
        "versions": [
            {
                "id": p.id,
                "version": p.version,
                "is_active": bool(p.is_active),
                "created_at": p.created_at,
                "content_preview": p.content[:200] + "..." if len(p.content) > 200 else p.content,
            }
            for p in versions
        ],
    }


@router.post("/{kind}")
def save_prompt(
    req: SavePromptRequest,
    kind: str = Path(...),
    db: DBSession = Depends(get_db),
):
    """Save a new prompt version and make it active."""
    if kind not in VALID_KINDS:
        raise HTTPException(400, f"Invalid kind. Must be one of: {', '.join(VALID_KINDS)}")

    if not req.content.strip():
        raise HTTPException(400, "Prompt content cannot be empty")

    # Deactivate current active
    db.query(Prompt).filter(Prompt.kind == kind, Prompt.is_active == 1).update({"is_active": 0})

    # Get next version
    latest = db.query(Prompt).filter(Prompt.kind == kind).order_by(Prompt.version.desc()).first()
    next_version = (latest.version + 1) if latest else 1

    prompt = Prompt(
        kind=kind,
        version=next_version,
        content=req.content,
        is_active=1,
    )
    db.add(prompt)
    db.commit()
    db.refresh(prompt)

    return {
        "id": prompt.id,
        "kind": kind,
        "version": prompt.version,
        "created_at": prompt.created_at,
    }


@router.post("/{kind}/restore/{version}")
def restore_prompt(
    kind: str = Path(...),
    version: int = Path(...),
    db: DBSession = Depends(get_db),
):
    """Restore a previous prompt version by creating a new version with the old content."""
    if kind not in VALID_KINDS:
        raise HTTPException(400, f"Invalid kind. Must be one of: {', '.join(VALID_KINDS)}")

    target = db.query(Prompt).filter(Prompt.kind == kind, Prompt.version == version).first()
    if not target:
        raise HTTPException(404, f"Prompt version {version} not found for kind '{kind}'")

    # Deactivate current active
    db.query(Prompt).filter(Prompt.kind == kind, Prompt.is_active == 1).update({"is_active": 0})

    # Create new version with the old content
    latest = db.query(Prompt).filter(Prompt.kind == kind).order_by(Prompt.version.desc()).first()
    next_version = (latest.version + 1) if latest else 1

    prompt = Prompt(
        kind=kind,
        version=next_version,
        content=target.content,
        is_active=1,
    )
    db.add(prompt)
    db.commit()
    db.refresh(prompt)

    return {
        "id": prompt.id,
        "kind": kind,
        "version": prompt.version,
        "restored_from": version,
        "created_at": prompt.created_at,
    }
