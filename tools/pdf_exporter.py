from pathlib import Path
import markdown
from weasyprint import HTML


def export_pdf(markdown_text: str, destination: str | Path, template: str | Path) -> None:
    body = markdown.markdown(markdown_text, extensions=["tables"])
    template_text = Path(template).read_text(encoding="utf-8")
    html = template_text.replace("{{ content }}", body)
    HTML(string=html, base_url=str(Path(template).resolve().parent)).write_pdf(str(destination))
