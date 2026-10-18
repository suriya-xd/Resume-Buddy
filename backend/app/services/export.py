"""
Export service (PDF and DOCX).
"""
import re
from pathlib import Path
from .compile import latex_to_docx, CompileError


def sanitize_session_name(name: str) -> str:
    """Sanitise a session name for use in filenames."""
    # Strip forbidden chars: / \ : * ? " < > | ( ) [ ] { }
    name = re.sub(r'[/\\:*?"<>|()[\]{}]', '', name)
    # Replace spaces and dashes with underscores
    name = re.sub(r'[\s\-]+', '_', name)
    # Remove leading/trailing underscores
    name = name.strip('_')
    return name or "Session"


def get_pdf_filename(prefix: str, session_name: str) -> str:
    """Build the PDF download filename."""
    return f"{prefix}_Resume_{sanitize_session_name(session_name)}.pdf"


def get_docx_filename(prefix: str, session_name: str) -> str:
    """Build the DOCX download filename."""
    return f"{prefix}_Resume_{sanitize_session_name(session_name)}.docx"


def export_docx(latex: str, output_path: Path) -> None:
    """Export LaTeX to DOCX using Pandoc."""
    latex_to_docx(latex, output_path)
