"""Terminal entry point.

    python cli.py --urls "https://example.com/job"
    python cli.py --cv path/to/other-person.md --urls "https://example.com/job"
"""
import asyncio
from pathlib import Path

import typer
from dotenv import load_dotenv

from pipeline import default_cv_path, default_output_dir, read_default_cv, revise_tailor, run_tailor
from tools.output_layout import default_resume_pdf_basename, resume_basename_from_cv_filename, upload_output_dir
from tools.jd_loader import load_jd_file
from tools.pdf_exporter import MAX_PAGES
from tools.privacy import privacy_report, require_host_storage

app = typer.Typer(help="Create fact-grounded, tailored CVs from a master CV and a JD.")


def _boot() -> None:
    load_dotenv()
    require_host_storage()


def _read_cv_file(path: Path) -> str:
    loaded = load_jd_file(path.name, path.read_bytes())
    if loaded.get("error"):
        raise typer.BadParameter(f"Could not read CV file: {loaded['error']}")
    return loaded["markdown"]


def _print_item(item: dict) -> None:
    paths = item["paths"]
    if item.get("cached"):
        typer.echo(
            f"Already on file (not regenerated): {paths['folder']}\n"
            f"Draft: {paths['md']}\nGap report: {paths['report']}"
        )
    else:
        typer.echo(f"Draft: {paths['md']}\nGap report: {paths['report']}")
        if paths["trace"].is_file():
            typer.echo(f"Trace: {paths['trace']}")
    typer.echo(f"Gap-closing plan: {paths['guide']}")
    critique = item.get("critique") or {}
    if critique:
        pages = critique.get("page_count") or "?"
        revs = item.get("revisions") or 0
        status = "PASSED" if critique.get("passed") else "NEEDS REVIEW"
        typer.echo(f"Verify: {status} ({pages}/{MAX_PAGES} pages, {revs} self-revision(s))")
        for fix in critique.get("fix_instructions", []):
            typer.echo(f"  - {fix}")


@app.command("privacy-check")
def privacy_check_cmd():
    """Show where personal data is stored and whether Docker host mounts are in place."""
    _boot()
    typer.echo(privacy_report())


@app.callback(invoke_without_command=True)
def main(
    ctx: typer.Context,
    urls: list[str] | None = typer.Option(None, "--urls", help="One or more JD URLs"),
    cv: Path | None = typer.Option(
        None,
        "--cv",
        exists=True,
        readable=True,
        help="Another person's CV. Required when tailoring anyone other than you. Default: master_cv.md",
    ),
    output_dir: Path | None = typer.Option(None, "--output-dir"),
):
    if ctx.invoked_subcommand is not None:
        return
    if not urls:
        typer.echo(ctx.get_help())
        raise typer.Exit(0)

    _boot()
    from tools.llm import require_llm_config

    try:
        require_llm_config()
        if cv is not None:
            cv_text = _read_cv_file(cv)
            # Keep other people's drafts out of your default outputs/ folders.
            out_root = upload_output_dir(output_dir or default_output_dir(), cv.name, cv_text)
            guidelines = ""  # your cv_guidelines.md is for your CV only
            pdf_base = resume_basename_from_cv_filename(cv.name)
        else:
            cv_text = read_default_cv()
            out_root = output_dir or default_output_dir()
            guidelines = None
            pdf_base = default_resume_pdf_basename()
    except (RuntimeError, FileNotFoundError, ValueError) as exc:
        raise typer.BadParameter(str(exc)) from exc

    results = asyncio.run(
        run_tailor(
            cv_text,
            urls=urls,
            output_dir=out_root,
            guidelines=guidelines,
            resume_pdf_basename=pdf_base,
        )
    )

    source = str(cv) if cv is not None else str(default_cv_path())
    typer.echo(f"CV source: {source}")
    for item in results:
        while True:
            _print_item(item)
            paths = item["paths"]
            if paths["pdf"].is_file():
                typer.echo(f"PDF: {paths['pdf']}")
                if typer.confirm("Approve this PDF?", default=False):
                    break
            if typer.confirm("Request changes and revise this draft?", default=False):
                note = typer.prompt("Changes to apply")
                jd = (item.get("gap_report") or {}).get("jd") or {
                    "company": item["company"],
                    "role": item["role"],
                    "url": "",
                }
                item = asyncio.run(
                    revise_tailor(
                        jd=jd,
                        cv=item["cv_source"],
                        previous_markdown=item["markdown"],
                        user_feedback=note,
                        output_dir=item["out_root"],
                        guidelines=item["guidelines"],
                        plan=item.get("plan"),
                        resume_pdf_basename=item.get("resume_pdf_basename"),
                    )
                )
                continue
            typer.echo("Draft retained.")
            break


if __name__ == "__main__":
    app()
