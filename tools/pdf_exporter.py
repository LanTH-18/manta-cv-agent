"""Render tailored CV markdown to a PDF, or count pages for agent self-verification."""
from pathlib import Path

MAX_PAGES = 2  # hard cap; verify node and export both enforce this limit

# Single-column, selectable text. Keep headings with content and whole bullets together.
CV_HTML_SHELL = """<!doctype html><html lang="en"><head><meta charset="utf-8"><style>
@page { size: A4; margin: 14mm 16mm; }
body { margin: 0; font: 10.5pt/1.32 "Liberation Sans", Arial, sans-serif; color: #192431;
       overflow-wrap: anywhere; }
h1, h2, h3 { break-after: avoid; color: #14344f; }
h1 { font-size: 20pt; margin: 0 0 2pt; line-height: 1.15; }
h2 { font-size: 12pt; border-bottom: 0.6pt solid #9badbc; padding-bottom: 2pt; margin: 10pt 0 4pt; }
h3 { font-size: 10.5pt; margin: 7pt 0 2pt; }
p { margin: 1pt 0 3pt; }
ul { margin: 1pt 0 3pt; padding-left: 14pt; }
li { margin: 0 0 2pt; break-inside: avoid; }
a { color: inherit; text-decoration: none; }
strong { font-weight: 600; }
</style></head><body>{{ content }}</body></html>"""


def _reject_resource(url, **kwargs):
    raise ValueError("CVs must be self-contained.")


def render_document(markdown_text: str):
    """Lay out once; count pages and export from the same document."""
    import markdown
    from weasyprint import HTML

    body = markdown.markdown(markdown_text, extensions=["tables"])
    html = CV_HTML_SHELL.replace("{{ content }}", body)
    return HTML(string=html, url_fetcher=_reject_resource).render()


def count_pages(markdown_text: str) -> int:
    """Dry-run WeasyPrint layout and return the exact A4 page count."""
    if not (markdown_text or "").strip():
        return 0
    return len(render_document(markdown_text).pages)


def pdf_bytes(document) -> bytes:
    pages = len(document.pages)
    if not 1 <= pages <= MAX_PAGES:
        raise ValueError(
            f"CV is {pages} pages; maximum is {MAX_PAGES}. Shorten the draft and export again."
        )
    return document.write_pdf()


def export_pdf(markdown_text: str, destination: str | Path) -> None:
    Path(destination).write_bytes(pdf_bytes(render_document(markdown_text)))
