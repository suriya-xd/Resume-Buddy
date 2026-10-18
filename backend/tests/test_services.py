"""
Unit tests for Resume Optimizer backend services using standard unittest.
"""
import unittest
from app.services.latex_split import (
    validate_and_split, stitch, check_macro_whitelist,
    check_preamble_integrity, LatexValidationError
)
from app.services.guardrails import (
    run_guardrails, _extract_numbers, _extract_dates, _extract_tools_skills
)
from app.services.ats import compute_ats_score, check_ats_format_warnings
from app.services.export import sanitize_session_name, get_pdf_filename, get_docx_filename


VALID_LATEX = r"""\documentclass[letterpaper,11pt]{article}
\usepackage{latexsym}
\usepackage[empty]{fullpage}
\usepackage{titlesec}
\usepackage{marvosym}
\usepackage[usenames,dvipsnames]{color}
\usepackage{verbatim}
\usepackage{enumitem}
\usepackage[hidelinks]{hyperref}
\usepackage{fancyhdr}
\usepackage[english]{babel}
\usepackage{tabularx}

\begin{document}
\section{Experience}
Software Engineer at Acme Corp, Jan 2022 - Present
Built scalable backend APIs in Python and FastAPI.
Reduced latency by 45% for 100K users.
\section{Skills}
Python, TypeScript, SQL, Docker, AWS
\end{document}
"""

class TestResumeServices(unittest.TestCase):

    def test_latex_split_valid(self):
        preamble, body = validate_and_split(VALID_LATEX)
        self.assertIn(r"\documentclass", preamble)
        self.assertIn(r"\begin{document}", preamble)
        self.assertIn(r"\section{Experience}", body)
        self.assertNotIn(r"\end{document}", body)

        # Test stitch
        recombined = stitch(preamble, body)
        self.assertIn(r"\documentclass", recombined)
        self.assertIn(r"\end{document}", recombined)

    def test_latex_split_forbidden_include(self):
        bad_latex = VALID_LATEX.replace(r"\section{Experience}", r"\input{other.tex}")
        with self.assertRaises(LatexValidationError):
            validate_and_split(bad_latex)

        bad_latex2 = VALID_LATEX.replace(r"\section{Experience}", r"\includegraphics{pic.png}")
        with self.assertRaises(LatexValidationError):
            validate_and_split(bad_latex2)

    def test_latex_split_missing_document(self):
        bad_latex = VALID_LATEX.replace(r"\begin{document}", "")
        with self.assertRaises(LatexValidationError):
            validate_and_split(bad_latex)

    def test_macro_whitelist(self):
        source_body = r"\textbf{Hello} \section{Test}"
        safe_output = r"\textbf{Hello World} \textit{Italic} \section{Test}"
        self.assertEqual(check_macro_whitelist(source_body, safe_output), [])

        unsafe_output = r"\textbf{Hello} \customMacro{Dangerous}"
        self.assertIn("customMacro", check_macro_whitelist(source_body, unsafe_output))

    def test_sanitize_filename(self):
        self.assertEqual(
            sanitize_session_name("Senior Software Engineer / Backend (Go:Rust)"),
            "Senior_Software_Engineer_Backend_GoRust"
        )
        self.assertEqual(sanitize_session_name("  Test? *Session*  "), "Test_Session")
        self.assertEqual(get_pdf_filename("Suriya", "Google SWE"), "Suriya_Resume_Google_SWE.pdf")
        self.assertEqual(get_docx_filename("Suriya", "Google SWE"), "Suriya_Resume_Google_SWE.docx")

    def test_ats_scoring(self):
        resume_text = "Experienced Senior Software Engineer with strong Python, FastAPI, Docker, and Kubernetes expertise."
        jd_analysis = {
            "must_have_skills": ["Python", "FastAPI", "Docker"],
            "nice_to_have_skills": ["Kubernetes", "AWS"],
            "keywords": ["Engineer", "Scalability"],
            "synonyms": {"FastAPI": ["Fast API"]}
        }
        score, matched, missing = compute_ats_score(resume_text, jd_analysis)
        self.assertGreater(score, 50.0)
        self.assertIn("Python", matched)
        self.assertIn("FastAPI", matched)
        self.assertIn("AWS", missing)

    def test_ats_format_warnings(self):
        table_latex = r"\begin{document}\begin{tabular}{cc} A & B \end{tabular}\end{document}"
        warnings = check_ats_format_warnings(table_latex)
        self.assertTrue(any("table" in w.lower() for w in warnings))

    def test_guardrails_detect_unauthorized_changes(self):
        preamble, body = validate_and_split(VALID_LATEX)
        output_body = body.replace("45%", "90%").replace("Python", "Go, Rust, Swift")

        changes = [
            {"before": "Reduced latency by 45%", "after": "Reduced latency by 90%", "reason": "boost", "keyword": "perf"}
        ]
        res = run_guardrails(preamble, body, preamble, output_body, changes)
        flag_types = [f["type"] for f in res.flags]
        flag_values = [f["value"] for f in res.flags]

        # Guardrails should catch the new number 90%
        self.assertIn("new_number", flag_types)
        self.assertTrue(any("90%" in v for v in flag_values))


if __name__ == "__main__":
    unittest.main()
