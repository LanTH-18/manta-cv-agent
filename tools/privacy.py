"""Keep personal CV data on the host, not inside the image or container disk.

In Docker, profiles/ and outputs/ must be bind-mounted from the host.
A plain `docker run` without those mounts is refused so drafts cannot land
in the container filesystem and vanish (or leak) when the container is removed.
"""
from __future__ import annotations

import os
from pathlib import Path

IN_DOCKER = Path("/.dockerenv").exists()


def _output_dir() -> Path:
    return Path(os.getenv("OUTPUT_DIR", "outputs"))


def host_data_dirs() -> list[Path]:
    return [Path("profiles"), _output_dir()]


def require_host_storage() -> None:
    """Create local folders on the host; in Docker, require them to be mounts."""
    for folder in host_data_dirs():
        folder.mkdir(parents=True, exist_ok=True)

    if not IN_DOCKER:
        return

    missing: list[str] = []
    for folder in host_data_dirs():
        resolved = folder.resolve()
        if not resolved.is_mount():
            missing.append(str(resolved))
    if missing:
        raise SystemExit(
            "Personal data must stay on the host. These paths are not mounted: "
            + ", ".join(missing)
            + ". Start with `docker compose up` so ./profiles and ./outputs "
            "on the host are mounted into the container."
        )


def privacy_report() -> str:
    """Human-readable check for CLI `privacy-check`."""
    lines = [
        f"Running in Docker: {IN_DOCKER}",
        "Personal folders (must stay on the host, never in git or the image):",
    ]
    for folder in host_data_dirs():
        resolved = folder.resolve()
        mounted = resolved.is_mount() if IN_DOCKER else True
        lines.append(f"  {resolved}  exists={resolved.exists()}  host_mount={mounted}")
    lines.append("Secrets: .env on the host only (injected at runtime, not copied into the image).")
    lines.append("Note: the LLM API and Discord still receive CV text while a job is running.")
    return "\n".join(lines)
