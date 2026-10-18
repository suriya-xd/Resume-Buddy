"""
ATS scoring service - deterministic keyword matching with stemming.
"""
import re
from typing import Dict, List, Tuple


def _stem(word: str) -> str:
    """Simple suffix-stripping stemmer (no NLTK dependency required)."""
    word = word.lower()
    suffixes = ['ing', 'ion', 'ions', 'tion', 'tions', 'ation', 'ations',
                'ness', 'ment', 'ments', 'ful', 'ous', 'ive', 'ized', 'ise',
                'ize', 'ising', 'izing', 'ed', 'er', 'ers', 'ly', 'es', 's']
    for suffix in sorted(suffixes, key=len, reverse=True):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[: -len(suffix)]
    return word


def _tokenize(text: str) -> set:
    """Extract lowercase word tokens from text."""
    words = re.findall(r'[a-zA-Z][a-zA-Z0-9+#.-]*', text)
    return {w.lower() for w in words}


def _keyword_in_text(keyword: str, text_tokens: set, text: str, synonyms: dict) -> bool:
    """Check if a keyword (or any synonym) appears in the text."""
    # Direct check (case insensitive)
    kw_lower = keyword.lower()
    if kw_lower in text.lower():
        return True
    
    # Stem check
    kw_stemmed = _stem(kw_lower)
    for token in text_tokens:
        if _stem(token) == kw_stemmed:
            return True
    
    # Synonym check
    alts = synonyms.get(keyword, synonyms.get(kw_lower, []))
    for alt in alts:
        if alt.lower() in text.lower():
            return True
    
    # Multi-word keyword (e.g., "machine learning")
    parts = kw_lower.split()
    if len(parts) > 1:
        # Check if all parts appear near each other
        if all(part in text.lower() for part in parts):
            return True
    
    return False


def compute_ats_score(
    resume_text: str,
    jd_analysis: dict,
) -> Tuple[float, List[str], List[str]]:
    """
    Compute an ATS keyword match score.
    
    Returns:
        (score_pct, matched_keywords, missing_keywords)
        score_pct: 0.0-100.0
    """
    synonyms: dict = jd_analysis.get("synonyms", {})
    must_have: list = jd_analysis.get("must_have_skills", [])
    nice_to_have: list = jd_analysis.get("nice_to_have_skills", [])
    keywords: list = jd_analysis.get("keywords", [])
    
    # Deduplicate: combine all keywords, weighting must-haves double
    all_keywords: List[Tuple[str, float]] = []
    seen = set()
    
    for kw in must_have:
        k = kw.strip()
        if k and k.lower() not in seen:
            all_keywords.append((k, 2.0))  # double weight
            seen.add(k.lower())
    
    for kw in nice_to_have:
        k = kw.strip()
        if k and k.lower() not in seen:
            all_keywords.append((k, 1.0))
            seen.add(k.lower())
    
    for kw in keywords:
        k = kw.strip()
        if k and k.lower() not in seen:
            all_keywords.append((k, 1.0))
            seen.add(k.lower())
    
    if not all_keywords:
        return 0.0, [], []
    
    text_tokens = _tokenize(resume_text)
    matched = []
    missing = []
    total_weight = sum(w for _, w in all_keywords)
    matched_weight = 0.0
    
    for kw, weight in all_keywords:
        if _keyword_in_text(kw, text_tokens, resume_text, synonyms):
            matched.append(kw)
            matched_weight += weight
        else:
            missing.append(kw)
    
    score = (matched_weight / total_weight) * 100.0 if total_weight > 0 else 0.0
    return round(score, 1), matched, missing


def check_ats_format_warnings(latex: str) -> List[str]:
    """
    Check for ATS-unfriendly elements in LaTeX source.
    Returns a list of warning strings.
    """
    warnings = []
    
    # Tables
    if re.search(r'\\begin\s*\{(?:tabular|table|longtable|tabu)\}', latex, re.IGNORECASE):
        warnings.append("Contains tables — ATS parsers often cannot read table content reliably")
    
    # Images
    if re.search(r'\\includegraphics', latex, re.IGNORECASE):
        warnings.append("Contains images — ATS parsers ignore images")
    
    # Multi-column layouts
    if re.search(r'\\begin\s*\{(?:multicol|minipage|columns)\}', latex, re.IGNORECASE):
        warnings.append("Uses multi-column layout — may confuse ATS parsers")
    
    # Icon fonts (FontAwesome, etc.)
    if re.search(r'\\(?:fa[A-Z]|faicon|fontawesome)', latex, re.IGNORECASE):
        warnings.append("Uses icon fonts (FontAwesome) — icons are often not readable by ATS")
    
    # Non-standard section headings (heuristic: section-like commands that aren't \\section)
    if re.search(r'\\(?:cvsection|cventry|cvitem)', latex, re.IGNORECASE):
        warnings.append("Uses non-standard section commands — ATS may not recognise section boundaries")
    
    # Hyperlinks that might obscure text
    if re.search(r'\\href\s*\{[^}]+\}\s*\{\s*\\(?:faicon|fa)', latex):
        warnings.append("Icon-only hyperlinks — text is not readable by ATS")
    
    return warnings


def extract_resume_text(latex: str) -> str:
    """
    Extract plain text from LaTeX for ATS scoring.
    Strips LaTeX commands while keeping the readable content.
    """
    text = latex
    
    # Remove comments
    text = re.sub(r'%.*$', '', text, flags=re.MULTILINE)
    
    # Remove common formatting commands but keep content
    text = re.sub(r'\\(?:textbf|textit|texttt|emph|underline|small|large|Large|tiny|huge|Huge|normalsize)\s*\{([^}]*)\}', r'\1', text)
    text = re.sub(r'\\(?:href|url)\s*\{[^}]*\}\s*\{([^}]*)\}', r'\1', text)
    text = re.sub(r'\\(?:href|url)\s*\{([^}]*)\}', r'\1', text)
    
    # Remove environment wrappers
    text = re.sub(r'\\(?:begin|end)\s*\{[^}]*\}', '', text)
    
    # Remove remaining LaTeX commands (keep their arguments if in braces)
    text = re.sub(r'\\[a-zA-Z@]+\s*(?:\[[^\]]*\])?\s*\{([^{}]*)\}', r'\1', text)
    text = re.sub(r'\\[a-zA-Z@]+(?:\[[^\]]*\])?\s*', ' ', text)
    
    # Remove braces
    text = re.sub(r'[{}]', ' ', text)
    
    # Clean up whitespace
    text = re.sub(r'\s+', ' ', text).strip()
    
    return text
