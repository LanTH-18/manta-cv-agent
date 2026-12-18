"""Terminal entry point. Example:

    python cli.py --urls "https://example.com/job"
"""
import asyncio
from pathlib import Path

import typer
from dotenv import load_dotenv

from agent import build_graph
from tools.output_layout import output_paths, write_draft_outputs
from tools.pdf_exporter import export_pdf

app = typer.Typer(help="Create fact-grounded, tailored CVs from job description URLs.")


@app.command()
def main(
    urls: list[str] = typer.Option(..., "--urls", help="One or more JD URLs"),
    cv: Path = typer.Option(Path("master_cv.md"), "--cv", exists=True, readable=True),
    output_dir: Path = typer.Option(Path("outputs"), "--output-dir"),
):
    load_dotenv()  # reads .env from the project root
    from tools.llm import require_llm_config

    try:
        require_llm_config()
    except RuntimeError as exc:
        raise typer.BadParameter(str(exc)) from exc

    # Same graph Discord uses. output_dir lets tailor reuse an existing folder.
    result = asyncio.run(
        build_graph().ainvoke(
            {
                "urls": urls,
                "cv": cv.read_text(encoding="utf-8"),
                "output_dir": str(output_dir),
            }
        )
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    for item in result["outputs"]:
        if item.get("cached"):
            # Do not overwrite cv.md / gaps.json for a job we already drafted.
            paths = output_paths(output_dir, item["company"], item["role"])
            typer.echo(
                f"Already on file (not regenerated): {paths['folder']}\n"
                f"Draft: {paths['md']}\nGap report: {paths['report']}"
            )
        else:
            paths = write_draft_outputs(output_dir, item)
            typer.echo(f"Draft: {paths['md']}\nGap report: {paths['report']}")
        if typer.confirm("Approve and export this CV as PDF?", default=False):
            export_pdf(item["markdown"], paths["pdf"])
            typer.echo(f"PDF: {paths['pdf']}")
        else:
            typer.echo("PDF export skipped.")


if __name__ == "__main__":
    app()
