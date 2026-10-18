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
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "keyword": {"type": "string"},
                    "alternatives": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["keyword", "alternatives"],
            },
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


def _render_prompt(template: str, **kwargs) -> str:
    """Safely replace {key} placeholders in prompt templates without breaking on LaTeX or JSON braces."""
    rendered = template
    for key, value in kwargs.items():
        rendered = rendered.replace(f"{{{key}}}", str(value))
    return rendered


def _normalize_synonyms(data: Dict) -> Dict:
    """Normalize synonyms array of {keyword, alternatives} into a dict {keyword: [alternatives]}."""
    synonyms_raw = data.get("synonyms")
    if isinstance(synonyms_raw, list):
        syn_dict = {}
        for item in synonyms_raw:
            if isinstance(item, dict) and "keyword" in item:
                syn_dict[item["keyword"]] = item.get("alternatives", [])
        data["synonyms"] = syn_dict
    elif not isinstance(synonyms_raw, dict):
        data["synonyms"] = {}
    return data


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
    prompt = _render_prompt(prompt_template, jd_text=jd_text)
    
    raw = _call_with_retry(client, model, prompt, response_schema=JD_ANALYSIS_SCHEMA)
    
    try:
        data = json.loads(raw)
        return _normalize_synonyms(data)
    except json.JSONDecodeError:
        # Retry once with schema reminder
        reminder = "\n\nIMPORTANT: Return ONLY valid JSON matching the schema. No markdown, no explanation."
        raw = _call_with_retry(client, model, prompt + reminder)
        try:
            data = json.loads(raw)
            return _normalize_synonyms(data)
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
    prompt = _render_prompt(
        prompt_template,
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
    prompt = _render_prompt(
        prompt_template,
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


ADD_SKILL_SCHEMA = {
    "type": "object",
    "properties": {
        "modified_body_latex": {"type": "string"},
        "section": {"type": "string"},
        "before": {"type": "string"},
        "after": {"type": "string"},
        "reason": {"type": "string"},
    },
    "required": ["modified_body_latex", "section", "before", "after", "reason"],
}


def run_add_skill(
    api_key: str,
    model: str,
    current_body: str,
    skill: str,
) -> Dict:
    """
    Incorporate a user-approved missing skill/gap into the LaTeX resume body.
    Returns parsed JSON dict with modified_body_latex, section, before, after, reason.
    """
    client = _get_client(api_key)
    prompt = f"""You are an expert LaTeX resume editor. The user wants to add a missing skill or requirement from a job description into their resume.

Skill/Requirement to add:
"{skill}"

Current LaTeX body:
{current_body}

INSTRUCTIONS:
1. Integrate this skill naturally into the most appropriate place in the resume (typically the "Technical Skills" section, under the most suitable category like Languages, Tools, Databases, Frameworks, or within an existing relevant bullet point).
2. Maintain existing LaTeX formatting, macros, indentation, and structure.
3. Do NOT invent new employers, dates, or degrees.
4. Keep the addition concise and natural so the resume stays on one page.
5. Return a JSON object matching the schema."""

    raw = _call_with_retry(client, model, prompt, response_schema=ADD_SKILL_SCHEMA)
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        reminder = "\n\nIMPORTANT: Return ONLY valid JSON matching the schema. No markdown, no explanation."
        raw = _call_with_retry(client, model, prompt + reminder)
        try:
            return json.loads(raw)
        except json.JSONDecodeError as e:
            raise LLMError(f"Add skill returned invalid JSON after retry: {e}")


JUDGE_SCHEMA = {
    "type": "object",
    "properties": {
        "irrelevant_points": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "section": {"type": "string"},
                    "point_text": {"type": "string"},
                    "reason": {"type": "string"},
                },
                "required": ["id", "section", "point_text", "reason"],
            },
        },
        "overall_critique": {"type": "string"},
    },
    "required": ["irrelevant_points", "overall_critique"],
}


def run_judge_agent(
    api_key: str,
    model: str,
    source_resume: str,
    tailored_resume: str,
    jd_text: str,
    jd_analysis: Dict,
) -> Dict:
    """
    Judge Agent: Evaluates the tailored resume against the source resume and target JD.
    Detects points, experiences, or tools that are irrelevant, off-target, or low-impact.
    """
    client = _get_client(api_key)
    prompt = f"""You are an elite Resume Judge and Senior Hiring Manager.
Your job is to objectively critique the tailored resume against the target Job Description (JD).

Specifically, identify points (bullet points, projects, skills, or responsibilities) currently in the tailored resume that are:
1. Irrelevant to the target role described in the JD.
2. Low-impact, tangential, or distracting from the candidate's core qualifications for this role.
3. Outdated or misaligned with what the hiring manager is seeking.

Target Job Description:
{jd_text[:3000]}

Role Analysis:
{json.dumps(jd_analysis, indent=2)}

Tailored Resume (LaTeX Body):
{tailored_resume}

Source Master Resume:
{source_resume}

INSTRUCTIONS:
1. Find 1 to 4 specific points in the tailored resume that could be safely removed to make the resume sharper, more focused, and higher signal for this JD. If the resume is already completely relevant, return an empty list.
2. For each point:
   - Provide a unique ID (e.g. "irr_1", "irr_2").
   - Specify the section name (e.g., "Professional Experience", "Technical Skills", "Projects").
   - Quote the exact point_text (or bullet) from the tailored resume body so it can be located and removed.
   - Explain clearly WHY this point is irrelevant or low-value for this specific job, and how removing it improves the resume.
3. Provide an overall concise critique (1-2 sentences) of the resume's alignment with the role.
4. Return a JSON object matching the schema."""

    raw = _call_with_retry(client, model, prompt, response_schema=JUDGE_SCHEMA)
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        reminder = "\n\nIMPORTANT: Return ONLY valid JSON matching the schema. No markdown, no explanation."
        raw = _call_with_retry(client, model, prompt + reminder)
        try:
            return json.loads(raw)
        except json.JSONDecodeError as e:
            raise LLMError(f"Judge agent returned invalid JSON after retry: {e}")


REMOVE_POINT_SCHEMA = {
    "type": "object",
    "properties": {
        "modified_body_latex": {"type": "string"},
        "section": {"type": "string"},
        "removed_text": {"type": "string"},
        "reason": {"type": "string"},
    },
    "required": ["modified_body_latex", "section", "removed_text", "reason"],
}


def run_remove_point(
    api_key: str,
    model: str,
    current_body: str,
    point_text: str,
    reason: str = "",
) -> Dict:
    """
    Remove an irrelevant bullet point or item from the LaTeX resume body.
    """
    client = _get_client(api_key)
    prompt = f"""You are an expert LaTeX resume editor. The user wants to remove an irrelevant point from their resume based on a judge recommendation.

Point to remove:
"{point_text}"

Reason for removal:
"{reason}"

Current LaTeX Body:
{current_body}

INSTRUCTIONS:
1. Locate and cleanly delete the specified point/bullet from the LaTeX body.
2. Clean up any empty itemize environments, leftover commas, or orphan formatting.
3. Preserve all other resume sections and LaTeX macros intact.
4. Ensure the output is valid LaTeX and keeps the resume concise and single-page compatible.
5. Return a JSON object matching the schema."""

    raw = _call_with_retry(client, model, prompt, response_schema=REMOVE_POINT_SCHEMA)
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        reminder = "\n\nIMPORTANT: Return ONLY valid JSON matching the schema. No markdown, no explanation."
        raw = _call_with_retry(client, model, prompt + reminder)
        try:
            return json.loads(raw)
        except json.JSONDecodeError as e:
            raise LLMError(f"Remove point returned invalid JSON after retry: {e}")
