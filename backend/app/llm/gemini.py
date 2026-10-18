"""
Gemini LLM client for the Resume Optimizer pipeline.
Uses google-genai SDK with structured output (JSON schema).
"""
import json
import os
import time
from typing import Any, Dict

from google import genai
from google.genai import types


class LLMError(Exception):
    """Raised on unrecoverable LLM errors."""
    pass


def _get_client(api_key: str):
    """Create a Gemini API client."""
    return genai.Client(api_key=api_key)


def _call_with_retry(
    client,
    model: str,
    prompt: str,
    response_schema=None,
    max_retries: int = 3,
    initial_delay: float = 2.0,
) -> Any:
    """Call Gemini with exponential backoff on rate limit / transient errors."""
    delay = initial_delay
    last_exc = None
    
    for attempt in range(max_retries):
        try:
            if response_schema:
                response = client.models.generate_content(
                    model=model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=response_schema,
                        temperature=0.2,
                    ),
                )
            else:
                response = client.models.generate_content(
                    model=model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        temperature=0.2,
                    ),
                )
            return response.text
        except Exception as e:
            last_exc = e
            err_str = str(e).lower()
            if "rate" in err_str or "quota" in err_str or "429" in err_str or "503" in err_str:
                time.sleep(delay)
                delay *= 2
            else:
                raise LLMError(f"LLM call failed: {e}") from e
    
    raise LLMError(f"LLM failed after {max_retries} retries: {last_exc}") from last_exc


# JSON schemas for structured output

JD_ANALYSIS_SCHEMA = {
    "type": "object",
    "properties": {
        "role_title": {"type": "string"},
        "seniority": {"type": "string"},
        "domain": {"type": "string"},
        "must_have_skills": {"type": "array", "items": {"type": "string"}},
        "nice_to_have_skills": {"type": "array", "items": {"type": "string"}},
        "keywords": {"type": "array", "items": {"type": "string"}},
        "responsibilities": {"type": "array", "items": {"type": "string"}},
        "synonyms": {
            "type": "object",
            "additionalProperties": {"type": "array", "items": {"type": "string"}},
        },
    },
    "required": ["role_title", "seniority", "domain", "must_have_skills",
                 "nice_to_have_skills", "keywords", "responsibilities", "synonyms"],
}

TAILOR_SCHEMA = {
    "type": "object",
    "properties": {
        "modified_body_latex": {"type": "string"},
        "changes": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "section": {"type": "string"},
                    "before": {"type": "string"},
                    "after": {"type": "string"},
                    "reason": {"type": "string"},
                    "keyword": {"type": "string"},
                },
                "required": ["section", "before", "after", "reason"],
            },
        },
        "gaps": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["modified_body_latex", "changes", "gaps"],
}


def run_jd_analysis(
    api_key: str,
    model: str,
    prompt_template: str,
    jd_text: str,
) -> Dict:
    """
    Pass 1: Analyse the job description.
    Returns parsed JSON dict.
    """
    client = _get_client(api_key)
    prompt = prompt_template.format(jd_text=jd_text)
    
    raw = _call_with_retry(client, model, prompt, response_schema=JD_ANALYSIS_SCHEMA)
    
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        # Retry once with schema reminder
        reminder = "\n\nIMPORTANT: Return ONLY valid JSON matching the schema. No markdown, no explanation."
        raw = _call_with_retry(client, model, prompt + reminder)
        try:
            return json.loads(raw)
        except json.JSONDecodeError as e:
            raise LLMError(f"JD analysis returned invalid JSON after retry: {e}")


def run_tailor(
    api_key: str,
    model: str,
    prompt_template: str,
    source_body: str,
    jd_text: str,
    jd_analysis: Dict,
) -> Dict:
    """
    Pass 2: Tailor the resume body.
    Returns parsed JSON dict with modified_body_latex, changes, gaps.
    """
    client = _get_client(api_key)
    prompt = prompt_template.format(
        source_body=source_body,
        jd_text=jd_text,
        jd_analysis=json.dumps(jd_analysis, indent=2),
    )
    
    raw = _call_with_retry(client, model, prompt, response_schema=TAILOR_SCHEMA)
    
    try:
        result = json.loads(raw)
    except json.JSONDecodeError:
        reminder = "\n\nIMPORTANT: Return ONLY valid JSON matching the schema. No markdown, no explanation."
        raw = _call_with_retry(client, model, prompt + reminder)
        try:
            result = json.loads(raw)
        except json.JSONDecodeError as e:
            raise LLMError(f"Tailor returned invalid JSON after retry: {e}")
    
    return result


def run_repair(
    api_key: str,
    model: str,
    prompt_template: str,
    latex_body: str,
    error_log: str,
) -> str:
    """
    Repair step: Fix a compilation error in the LaTeX body.
    Returns the repaired LaTeX body string.
    """
    client = _get_client(api_key)
    prompt = prompt_template.format(
        error_log=error_log,
        latex_body=latex_body,
    )
    
    raw = _call_with_retry(client, model, prompt)
    
    # Strip any markdown code fences if the LLM added them
    raw = raw.strip()
    if raw.startswith("```"):
        lines = raw.split("\n")
        # Remove first line (```latex or ```) and last line (```)
        raw = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
    
    return raw
