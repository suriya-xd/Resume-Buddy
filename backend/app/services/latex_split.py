"""
LaTeX preamble/body splitting and validation service.
"""
import re
from typing import Tuple


class LatexValidationError(Exception):
    """Raised when a LaTeX file fails validation."""
    pass


def validate_and_split(latex: str, filename: str = "") -> Tuple[str, str]:
    """
    Validate a LaTeX source file and split it into preamble and body.
    
    Rules:
    1. Valid UTF-8 text, .tex extension (caller checks extension)
    2. Exactly one \\documentclass, \\begin{document}, \\end{document}
    3. No \\includegraphics, \\input, \\include, or custom .cls/.sty
    
    Returns:
        (preamble, body) where:
        - preamble = everything up to and including \\begin{document}
        - body = everything between \\begin{document} and \\end{document} (exclusive)
    
    Raises:
        LatexValidationError with a descriptive message on failure.
    """
    # Check for forbidden self-containedness violations
    forbidden = [
        (r'\\includegraphics', "\\includegraphics is not allowed (resume must be self-contained)"),
        (r'\\input\s*\{', "\\input is not allowed (resume must be self-contained, single file)"),
        (r'\\include\s*\{', "\\include is not allowed (resume must be self-contained, single file)"),
        (r'\\usepackage\s*(?:\[[^\]]*\]\s*)?\{(?:[^}]*\.sty)[^}]*\}', "Custom .sty packages are not allowed"),
        (r'\\documentclass\s*(?:\[[^\]]*\]\s*)?\{(?:[^}]*\.cls)[^}]*\}', "Custom .cls classes are not allowed"),
    ]
    for pattern, msg in forbidden:
        if re.search(pattern, latex, re.IGNORECASE):
            raise LatexValidationError(msg)

    # Count required structural commands
    n_documentclass = len(re.findall(r'\\documentclass', latex))
    n_begin_doc = len(re.findall(r'\\begin\s*\{document\}', latex))
    n_end_doc = len(re.findall(r'\\end\s*\{document\}', latex))

    if n_documentclass != 1:
        raise LatexValidationError(
            f"Expected exactly one \\documentclass, found {n_documentclass}"
        )
    if n_begin_doc != 1:
        raise LatexValidationError(
            f"Expected exactly one \\begin{{document}}, found {n_begin_doc}"
        )
    if n_end_doc != 1:
        raise LatexValidationError(
            f"Expected exactly one \\end{{document}}, found {n_end_doc}"
        )

    # Split into preamble and body
    begin_match = re.search(r'\\begin\s*\{document\}', latex)
    end_match = re.search(r'\\end\s*\{document\}', latex)

    if not begin_match or not end_match:
        raise LatexValidationError("Could not locate \\begin{document} or \\end{document}")

    begin_pos = begin_match.end()
    end_pos = end_match.start()

    preamble = latex[:begin_pos]
    body = latex[begin_pos:end_pos]

    return preamble, body


def stitch(preamble: str, body: str) -> str:
    """Stitch preamble and body back into a complete LaTeX document."""
    # Ensure body ends before \end{document}
    return f"{preamble}{body}\\end{{document}}\n"


def extract_macros(latex: str) -> set:
    """Extract all macro names used in a LaTeX string."""
    return set(re.findall(r'\\([a-zA-Z@]+)', latex))


def check_macro_whitelist(source_body: str, output_body: str) -> list:
    """
    Check that the output body only uses macros present in the source body
    or a small set of known-safe LaTeX primitives.
    
    Returns a list of new macros found in the output not in the source.
    """
    SAFE_PRIMITIVES = {
        # Core LaTeX commands that are always safe
        'textbf', 'textit', 'texttt', 'textrm', 'textsc', 'textsf',
        'emph', 'underline', 'small', 'large', 'Large', 'huge', 'Huge',
        'tiny', 'footnotesize', 'normalsize', 'scriptsize',
        'begin', 'end', 'item', 'vspace', 'hspace', 'newline', 'noindent',
        'centering', 'raggedright', 'raggedleft', 'par', 'pagebreak',
        'newpage', 'clearpage', 'linebreak', 'break',
        'href', 'url', 'textcolor', 'color',
        'left', 'right', 'frac', 'sqrt', 'cdot',
        'hfill', 'vfill', 'quad', 'qquad', 'enspace', 'thinspace',
        'phantom', 'rule', 'hrule', 'dotfill', 'null',
        'maketitle', 'tableofcontents',
        'section', 'subsection', 'subsubsection', 'paragraph', 'subparagraph',
        'label', 'ref', 'cite', 'footnote',
        'alpha', 'beta', 'gamma', 'delta', 'pi', 'sigma',
        # Common resume-specific safe commands
        'resumeItem', 'resumeSubheading', 'resumeSubItem',
    }
    
    source_macros = extract_macros(source_body)
    output_macros = extract_macros(output_body)
    
    new_macros = output_macros - source_macros - SAFE_PRIMITIVES
    return list(new_macros)


def check_preamble_integrity(source_preamble: str, stitched_preamble: str) -> bool:
    """Check that the stitched preamble is byte-identical to the source preamble."""
    return source_preamble == stitched_preamble
