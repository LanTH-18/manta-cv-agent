import asyncio
import json
import re
from pathlib import Path
import typer
from dotenv import load_dotenv
from agent import build_graph
from tools.pdf_exporter import export_pdf

app = typer.Typer(help="Create fact-grounded, tailored CVs from job description URLs.")


@app.command()
def main(urls: list[str] = typer.Option(..., "--urls", help="One or more JD URLs"),
         cv: Path = typer.Option(Path("master_cv.md"), "--cv", exists=True, readable=True),
         output_dir: Path = typer.Option(Path("outputs"), "--output-dir")):
    load_dotenv()
    if not __import__("os").getenv("OPENAI_API_KEY"):
        raise typer.BadParameter("Set OPENAI_API_KEY in your environment or .env")
    result = asyncio.run(build_graph().ainvoke({"urls": urls, "cv": cv.read_text(encoding="utf-8")}))
    output_dir.mkdir(parents=True, exist_ok=True)
    for item in result["outputs"]:
        safe = re.sub(r"[^a-z0-9]+", "-", f"{item['company']}-{item['role']}".lower()).strip("-") or "cv"
        md_path = output_dir / f"{safe}.md"
        report_path = output_dir / f"{safe}-gaps.json"
        md_path.write_text(item["markdown"], encoding="utf-8")
        report_path.write_text(json.dumps(item["gap_report"], indent=2, ensure_ascii=False), encoding="utf-8")
        typer.echo(f"Draft: {md_path}\nGap report: {report_path}")
        if typer.confirm("Approve and export this CV as PDF?", default=False):
            export_pdf(item["markdown"], output_dir / f"{safe}.pdf", Path(__file__).parent / "templates/cv_template.html")
            typer.echo(f"PDF: {output_dir / f'{safe}.pdf'}")
        else:
            typer.echo("PDF export skipped.")


if __name__ == "__main__":
    app()
