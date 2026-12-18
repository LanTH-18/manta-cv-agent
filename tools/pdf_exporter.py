from pathlib import Path
import markdown
from weasyprint import HTML


MAX_PAGES = 2


def export_pdf(markdown_text: str, destination: str | Path, template: str | Path) -> None:
    body = markdown.markdown(markdown_text, extensions=["tables"])
    template_text = Path(template).read_text(encoding="utf-8")
    html = template_text.replace("{{ content }}", body)
    document = HTML(string=html, base_url=str(Path(template).resolve().parent)).render()
    pages = len(document.pages)
    if pages > MAX_PAGES:
        raise ValueError(f"CV is {pages} pages; maximum is {MAX_PAGES}. Shorten the draft and export again.")
    document.write_pdf(str(destination))
