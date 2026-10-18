"""
Settings router: get/update key-value settings.
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session as DBSession
from typing import Optional

from ..db import get_db
from ..db.models import Setting

router = APIRouter(prefix="/settings", tags=["settings"])

ALLOWED_KEYS = {
    "filename_prefix",
    "gemini_api_key",
    "gemini_model_pass1",
    "gemini_model_pass2",
    "gemini_model_repair",
}


class UpdateSettingRequest(BaseModel):
    value: str


@router.get("")
def get_settings(db: DBSession = Depends(get_db)):
    """Get all settings (API key is masked)."""
    rows = db.query(Setting).all()
    result = {}
    for row in rows:
        if row.key == "gemini_api_key":
            result[row.key] = "***" if row.value else ""
        else:
            result[row.key] = row.value
    return result


@router.get("/{key}")
def get_setting(key: str, db: DBSession = Depends(get_db)):
    """Get a single setting."""
    if key not in ALLOWED_KEYS:
        raise HTTPException(400, f"Unknown setting key: {key}")
    row = db.query(Setting).filter(Setting.key == key).first()
    if not row:
        raise HTTPException(404, f"Setting '{key}' not found")
    value = "***" if key == "gemini_api_key" and row.value else row.value
    return {"key": key, "value": value}


@router.put("/{key}")
def update_setting(key: str, req: UpdateSettingRequest, db: DBSession = Depends(get_db)):
    """Update a setting."""
    if key not in ALLOWED_KEYS:
        raise HTTPException(400, f"Unknown setting key: {key}")
    row = db.query(Setting).filter(Setting.key == key).first()
    if row:
        row.value = req.value
    else:
        db.add(Setting(key=key, value=req.value))
    db.commit()
    return {"key": key, "updated": True}


@router.get("/check/api-key")
def check_api_key(db: DBSession = Depends(get_db)):
    """Check if a Gemini API key is configured (without revealing it)."""
    row = db.query(Setting).filter(Setting.key == "gemini_api_key").first()
    has_key = bool(row and row.value and row.value.strip())
    return {"has_key": has_key}
