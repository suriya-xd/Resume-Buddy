"""
Guardrail checks for truthfulness and structural integrity.
"""
import re
from typing import List, Tuple
from .latex_split import check_macro_whitelist, check_preamble_integrity


class GuardrailResult:
    def __init__(self):
        self.flags: List[dict] = []
        self.hard_fail: bool = False
        self.hard_fail_reason: str = ""

    def add_flag(self, type_: str, value: str, note: str):
        self.flags.append({"type": type_, "value": value, "note": note})

    def set_hard_fail(self, reason: str):
        self.hard_fail = True
        self.hard_fail_reason = reason


def _extract_numbers(text: str) -> set:
    """Extract numbers and percentages from text."""
    # Match: 42, 42%, $42K, 42,000, 3.5x, etc.
    patterns = re.findall(r'\b\d+(?:[.,]\d+)*(?:%|[xXkKmMbB])?(?!\w)', text)
    return set(patterns)


def _extract_dates(text: str) -> set:
    """Extract date-like strings from text."""
    patterns = re.findall(
        r'\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{4}\b'
        r'|\b\d{4}\s*[-–]\s*(?:\d{4}|Present|present|current|Current)\b'
        r'|\b\d{1,2}/\d{4}\b',
        text
    )
    return {p.strip() for p in patterns}


def _extract_organizations(text: str) -> set:
    """Heuristic: extract capitalized multi-word phrases as potential org names."""
    # This is a heuristic - look for sequences of capitalized words
    orgs = set()
    matches = re.findall(r'(?:[A-Z][a-z]+\s+){1,4}(?:Inc|Corp|Ltd|LLC|University|College|Institute|Labs|Technologies|Solutions|Systems|Group|Company|Co|LLP)?\.?', text)
    for m in matches:
        m = m.strip()
        if len(m) > 4:
            orgs.add(m)
    return orgs


def _extract_tools_skills(text: str) -> set:
    """Extract likely tool/skill names (camelCase, all-caps, or known patterns)."""
    # All-caps abbreviations: AWS, GCP, API, SQL
    abbrevs = set(re.findall(r'\b[A-Z]{2,}\b', text))
    # CamelCase words
    camel = set(re.findall(r'\b[A-Z][a-z]+[A-Z][a-zA-Z]+\b', text))
    # Programming languages and tools (common patterns)
    tools = set(re.findall(r'\b(?:Python|Java|JavaScript|TypeScript|React|Node|Docker|Kubernetes|AWS|GCP|Azure|SQL|NoSQL|PostgreSQL|MongoDB|Redis|Kafka|Spark|TensorFlow|PyTorch|scikit|pandas|numpy|FastAPI|Django|Flask|Spring|Rust|Go|Ruby|Swift|Kotlin|C\+\+|C#)\b', text))
    return abbrevs | camel | tools


def run_guardrails(
    source_preamble: str,
    source_body: str,
    output_preamble: str,
    output_body: str,
    changes: List[dict],
    synonyms: dict = None,
) -> GuardrailResult:
    """
    Run all guardrail checks on the LLM output.
    
    Returns a GuardrailResult with any flags and hard_fail status.
    """
    result = GuardrailResult()
    synonyms = synonyms or {}

    # 1. Preamble integrity
    if not check_preamble_integrity(source_preamble, output_preamble):
        result.add_flag(
            "preamble",
            "preamble_modified",
            "The output preamble differs from the source preamble. This is a critical violation."
        )
        result.set_hard_fail("Preamble was modified by LLM")

    # 2. Macro whitelist
    new_macros = check_macro_whitelist(source_body, output_body)
    for macro in new_macros:
        result.add_flag(
            "macro",
            f"\\{macro}",
            f"New macro \\{macro} used in output but not present in source"
        )

    # 3. Fact diff
    # Numbers
    source_nums = _extract_numbers(source_body)
    output_nums = _extract_numbers(output_body)
    new_nums = output_nums - source_nums
    for num in new_nums:
        result.add_flag(
            "new_number",
            num,
            f"Number '{num}' appears in output but not in source resume"
        )

    # Dates
    source_dates = _extract_dates(source_body)
    output_dates = _extract_dates(output_body)
    new_dates = output_dates - source_dates
    for date in new_dates:
        result.add_flag(
            "new_entity",
            date,
            f"Date '{date}' appears in output but not in source resume"
        )

    # Skills/tools
    source_skills = _extract_tools_skills(source_body)
    output_skills = _extract_tools_skills(output_body)
    new_skills = output_skills - source_skills
    # Filter out synonyms
    all_synonym_values = set()
    for syns in synonyms.values():
        all_synonym_values.update(s.upper() for s in syns)
    for skill in new_skills:
        if skill.upper() not in all_synonym_values:
            result.add_flag(
                "new_skill",
                skill,
                f"Skill/tool '{skill}' appears in output but not in source resume"
            )

    # 4. Change-list verification
    for change in changes:
        before = change.get("before", "")
        after = change.get("after", "")
        if before and before not in source_body:
            result.add_flag(
                "change_inconsistency",
                before[:80],
                f"Change 'before' text not found in source body: '{before[:80]}'"
            )
            result.set_hard_fail("Change list verification failed: before text not in source")
        if after and after not in output_body:
            result.add_flag(
                "change_inconsistency",
                after[:80],
                f"Change 'after' text not found in output body: '{after[:80]}'"
            )

    return result
