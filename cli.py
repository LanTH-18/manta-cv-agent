"""Terminal entry point.

    python cli.py profiles
    python cli.py create-profile --name "Jane Doe"
    python cli.py --profile jane-doe --urls "https://example.com/job"
"""
import asyncio
from pathlib import Path

import typer
from dotenv import load_dotenv

from pipeline import run_for_profile
from tools.jd_loader import load_jd_file
from tools.pdf_exporter import export_pdf
from tools.privacy import privacy_report, require_host_storage
from tools.profiles import create_profile, list_profiles, resolve_profile

app = typer.Typer(help="Create fact-grounded, tailored CVs from a person profile and a JD.")


def _boot() -> None:
    load_dotenv()
    require_host_storage()


def _read_cv_file(path: Path) -> str:
    loaded = load_jd_file(path.name, path.read_bytes())
    if loaded.get("error"):
        raise typer.BadParameter(f"Could not read CV file: {loaded['error']}")
    return loaded["markdown"]


@app.command("privacy-check")
def privacy_check_cmd():
    """Show where personal data is stored and whether Docker host mounts are in place."""
    _boot()
    typer.echo(privacy_report())


@app.command("profiles")
def profiles_cmd():
    """List local person profiles."""
    _boot()
    rows = list_profiles()
    if not rows:
        typer.echo('No profiles yet. Create one with: python cli.py create-profile --name "Your Name"')
        return
    for profile in rows:
        typer.echo(f"{profile.id}\t{profile.name}\t{profile.cv_path}")


@app.command("create-profile")
def create_profile_cmd(
    name: str = typer.Option(..., "--name", help="Person's display name"),
    cv: Path | None = typer.Option(None, "--cv", exists=True, readable=True, help="Optional master CV (.md, .txt, .pdf, .docx)"),
    profile_id: str | None = typer.Option(None, "--id", help="Optional folder id; default is a slug of --name"),
):
    """Create profiles/<id>/ for one person."""
    _boot()
    try:
        profile = create_profile(name, cv_text=_read_cv_file(cv) if cv else None, profile_id=profile_id)
    except (ValueError, FileExistsError) as exc:
        raise typer.BadParameter(str(exc)) from exc
    typer.echo(f"Created profile '{profile.id}' at {profile.root}")
    typer.echo(f"Edit {profile.cv_path} with that person's facts before tailoring.")


@app.callback(invoke_without_command=True)
def main(
    ctx: typer.Context,
    urls: list[str] | None = typer.Option(None, "--urls", help="One or more JD URLs"),
    profile: str | None = typer.Option(None, "--profile", help="Profile id or person name"),
    cv: Path | None = typer.Option(None, "--cv", exists=True, readable=True, help="Override: path to a master CV file"),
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
        person = resolve_profile(profile)
    except (RuntimeError, FileNotFoundError, ValueError) as exc:
        raise typer.BadParameter(str(exc)) from exc

    results = asyncio.run(
        run_for_profile(
            person,
            urls=urls,
            output_dir=output_dir,
            cv=cv.read_text(encoding="utf-8") if cv else None,
        )
    )

    typer.echo(f"Profile: {person.name} ({person.id})")
    for item in results:
        paths = item["paths"]
        if item.get("cached"):
            typer.echo(
                f"Already on file (not regenerated): {paths['folder']}\n"
                f"Draft: {paths['md']}\nGap report: {paths['report']}"
            )
        else:
            typer.echo(f"Draft: {paths['md']}\nGap report: {paths['report']}")
        if typer.confirm("Approve and export this CV as PDF?", default=False):
            export_pdf(item["markdown"], paths["pdf"])
            typer.echo(f"PDF: {paths['pdf']}")
        else:
            typer.echo("PDF export skipped.")


if __name__ == "__main__":
    app()
