"""
Tectonic compile service with fallback to latexmk.
"""
import os
import subprocess
import shutil
import tempfile
from pathlib import Path
from typing import Tuple, Optional

TECTONIC_PATH = Path(os.environ.get(
    "TECTONIC_PATH",
    r"C:\Users\asuri\AppData\Local\resume-optimizer\bin\tectonic.exe"
))
PANDOC_PATH = Path(os.environ.get(
    "PANDOC_PATH",
    r"C:\Users\asuri\AppData\Local\resume-optimizer\bin\pandoc.exe"
))

COMPILE_TIMEOUT = int(os.environ.get("COMPILE_TIMEOUT", "60"))


class CompileError(Exception):
    """Raised when LaTeX compilation fails."""
    def __init__(self, message: str, log: str = ""):
        super().__init__(message)
        self.log = log


def compile_latex(latex: str, timeout: int = COMPILE_TIMEOUT) -> bytes:
    """
    Compile a LaTeX string using Tectonic and return the PDF bytes.
    
    Raises:
        CompileError: if compilation fails, with .log containing the error output
    """
    with tempfile.TemporaryDirectory(prefix="resume_compile_") as tmpdir:
        tex_file = Path(tmpdir) / "resume.tex"
        tex_file.write_text(latex, encoding="utf-8")
        
        tectonic_exe = str(TECTONIC_PATH)
        if not Path(tectonic_exe).exists():
            # Try system PATH
            tectonic_exe = "tectonic"
        
        cmd = [
            tectonic_exe,
            "--outdir", tmpdir,
            "--print",  # print log to stderr
            "--keep-logs",
            str(tex_file),
        ]
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout,
                cwd=tmpdir,
            )
        except subprocess.TimeoutExpired:
            raise CompileError(
                f"Compilation timed out after {timeout}s",
                "Compilation timed out."
            )
        except FileNotFoundError:
            raise CompileError(
                "Tectonic not found. Please check TECTONIC_PATH.",
                "Tectonic binary not found."
            )
        
        if result.returncode != 0:
            log = result.stderr or result.stdout or "Unknown error"
            raise CompileError("Compilation failed", log)
        
        pdf_file = Path(tmpdir) / "resume.pdf"
        if not pdf_file.exists():
            raise CompileError(
                "Compilation succeeded but no PDF was produced",
                result.stderr
            )
        
        return pdf_file.read_bytes()


def get_page_count(pdf_bytes: bytes) -> int:
    """Count pages in a PDF using pypdf."""
    try:
        from pypdf import PdfReader
        import io
        reader = PdfReader(io.BytesIO(pdf_bytes))
        return len(reader.pages)
    except Exception as e:
        raise CompileError(f"Failed to count pages: {e}")


def latex_to_docx(latex: str, output_path: Path) -> None:
    """Convert LaTeX string to DOCX using Pandoc."""
    pandoc_exe = str(PANDOC_PATH)
    if not Path(pandoc_exe).exists():
        pandoc_exe = "pandoc"
    
    with tempfile.TemporaryDirectory(prefix="resume_docx_") as tmpdir:
        tex_file = Path(tmpdir) / "resume.tex"
        tex_file.write_text(latex, encoding="utf-8")
        
        cmd = [
            pandoc_exe,
            str(tex_file),
            "-o", str(output_path),
            "--from", "latex",
            "--to", "docx",
        ]
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=30,
            )
        except subprocess.TimeoutExpired:
            raise CompileError("Pandoc conversion timed out")
        except FileNotFoundError:
            raise CompileError("Pandoc not found. Please check PANDOC_PATH.")
        
        if result.returncode != 0:
            raise CompileError(f"Pandoc conversion failed: {result.stderr}")
