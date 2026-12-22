"""Render tailored CV markdown to a PDF, or count pages for agent self-verification."""
from pathlib import Path

MAX_PAGES = 2  # hard cap; verify node and export both enforce this limit

# Layout used to live in templates/cv_template.html. Keep CSS tight so 2 pages fit.
CV_HTML_SHELL = """<!doctype html><html lang="en"><head><meta charset="utf-8"><style>
@page { size: A4; margin: 12mm 14mm; }
body { font: 9.5pt/1.25 Arial, sans-serif; color: #171717; }
h1 { font-size: 18pt; margin: 0 0 2pt; line-height: 1.15; }
h2 { font-size: 10.5pt; border-bottom: 1px solid #bbb; padding-bottom: 1pt; margin: 8pt 0 3pt; }
h3 { font-size: 9.5pt; margin: 5pt 0 1pt; font-weight: bold; }
p { margin: 1pt 0 3pt; }
ul { margin: 1pt 0 3pt; padding-left: 14pt; }
li { margin: 0 0 1pt; }
a { color: inherit; text-decoration: none; }
strong { font-weight: 600; }
</style></head><body>{{ content }}</body></html>"""


def _render_document(markdown_text: str):
    import markdown
    from weasyprint import HTML

    body = markdown.markdown(markdown_text, extensions=["tables"])
    html = CV_HTML_SHELL.replace("{{ content }}", body)
    return HTML(string=html).render()


def count_pages(markdown_text: str) -> int:
    """Dry-run WeasyPrint layout and return the exact A4 page count."""
    if not (markdown_text or "").strip():
        return 0
    return len(_render_document(markdown_text).pages)


def export_pdf(markdown_text: str, destination: str | Path) -> None:
    document = _render_document(markdown_text)
    pages = len(document.pages)
    if pages > MAX_PAGES:
        raise ValueError(
            f"CV is {pages} pages; maximum is {MAX_PAGES}. Shorten the draft and export again."
        )
    document.write_pdf(str(destination))
