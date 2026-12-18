"""Person profiles: each folder under profiles/ holds one candidate's CV facts.

Layout (gitignored, local only):
    profiles/<id>/profile.json
    profiles/<id>/master_cv.md
    profiles/<id>/cv_guidelines.md
    profiles/<id>/sources/          # optional raw resumes
"""
from __future__ import annotations

import json
import os
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

PROFILES_DIR = Path("profiles")
_SLUG = re.compile(r"[^a-z0-9]+")


@dataclass(frozen=True)
class Profile:
    id: str
    name: str
    root: Path

    @property
    def cv_path(self) -> Path:
        return self.root / "master_cv.md"

    @property
    def guidelines_path(self) -> Path:
        return self.root / "cv_guidelines.md"

    @property
    def sources_dir(self) -> Path:
        return self.root / "sources"

    def output_dir(self, base: Path | None = None) -> Path:
        """Drafts for this person live under outputs/<profile-id>/."""
        root = base or Path(os.getenv("OUTPUT_DIR", "outputs"))
        return root / self.id

    def read_cv(self) -> str:
        if not self.cv_path.is_file():
            raise FileNotFoundError(f"Profile '{self.id}' has no master_cv.md")
        return self.cv_path.read_text(encoding="utf-8")

    def read_guidelines(self) -> str:
        if self.guidelines_path.is_file():
            return self.guidelines_path.read_text(encoding="utf-8").strip()
        return ""


def slugify(name: str) -> str:
    slug = _SLUG.sub("-", (name or "").lower()).strip("-")
    return slug or "profile"


def _read_meta(folder: Path) -> Profile | None:
    if not folder.is_dir():
        return None
    meta_path = folder / "profile.json"
    name = folder.name
    pid = folder.name
    if meta_path.is_file():
        try:
            data = json.loads(meta_path.read_text(encoding="utf-8"))
            pid = str(data.get("id") or folder.name)
            name = str(data.get("name") or pid)
        except json.JSONDecodeError:
            pass
    if not (folder / "master_cv.md").is_file():
        return None
    return Profile(id=pid, name=name, root=folder)


def list_profiles() -> list[Profile]:
    ensure_profiles()
    if not PROFILES_DIR.is_dir():
        return []
    found: list[Profile] = []
    for folder in sorted(PROFILES_DIR.iterdir()):
        profile = _read_meta(folder)
        if profile:
            found.append(profile)
    return found


def get_profile(query: str) -> Profile:
    """Match by folder id or display name (case-insensitive)."""
    needle = (query or "").strip().lower()
    if not needle:
        raise ValueError("Profile name is empty")
    profiles = list_profiles()
    for profile in profiles:
        if profile.id.lower() == needle or profile.name.lower() == needle:
            return profile
    slug = slugify(query)
    for profile in profiles:
        if profile.id == slug:
            return profile
    known = ", ".join(p.id for p in profiles) or "(none yet)"
    raise FileNotFoundError(f"No profile matching '{query}'. Known: {known}")


def resolve_profile(query: str | None = None) -> Profile:
    """Pick an explicit profile, else DEFAULT_PROFILE, else the only profile."""
    ensure_profiles()
    if query and query.strip():
        return get_profile(query)
    default = (os.getenv("DEFAULT_PROFILE") or "").strip()
    if default:
        return get_profile(default)
    profiles = list_profiles()
    if len(profiles) == 1:
        return profiles[0]
    if not profiles:
        raise FileNotFoundError(
            "No profiles yet. Create one with: python cli.py create-profile --name \"Your Name\""
        )
    known = ", ".join(p.id for p in profiles)
    raise ValueError(f"Several profiles exist. Pass --profile or Discord profile=. Known: {known}")


def create_profile(
    name: str,
    cv_text: str | None = None,
    guidelines_text: str | None = None,
    profile_id: str | None = None,
) -> Profile:
    """Create profiles/<id>/ from templates, optional CV text, and optional guidelines."""
    display = (name or "").strip()
    if not display:
        raise ValueError("Profile name is required")
    pid = slugify(profile_id or display)
    PROFILES_DIR.mkdir(parents=True, exist_ok=True)
    root = PROFILES_DIR / pid
    if root.exists():
        raise FileExistsError(f"Profile already exists: {pid}")

    root.mkdir(parents=True, exist_ok=False)
    (root / "sources").mkdir()

    example_cv = Path("master_cv.example.md")
    example_guidelines = Path("cv_guidelines.example.md")
    cv_body = (cv_text or "").strip()
    if not cv_body:
        cv_body = example_cv.read_text(encoding="utf-8") if example_cv.is_file() else f"# {display}\n"
        if cv_body.lstrip().startswith("#"):
            # Put the person's name on the template heading.
            lines = cv_body.splitlines()
            lines[0] = f"# {display}"
            cv_body = "\n".join(lines) + ("\n" if cv_body.endswith("\n") else "")
    (root / "master_cv.md").write_text(cv_body if cv_body.endswith("\n") else cv_body + "\n", encoding="utf-8")

    guide = (guidelines_text or "").strip()
    if not guide and example_guidelines.is_file():
        guide = example_guidelines.read_text(encoding="utf-8")
    if guide:
        (root / "cv_guidelines.md").write_text(guide if guide.endswith("\n") else guide + "\n", encoding="utf-8")

    meta = {"id": pid, "name": display}
    (root / "profile.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return Profile(id=pid, name=display, root=root)


def _name_from_cv(cv_text: str, fallback: str) -> str:
    for line in cv_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            return stripped.lstrip("#").strip() or fallback
    return fallback


def migrate_legacy_master_cv() -> Profile | None:
    """If profiles/ is empty, copy root master_cv.md into a first profile."""
    if list_profiles_raw():
        return None
    legacy_cv = Path(os.getenv("MASTER_CV_PATH", "master_cv.md"))
    if not legacy_cv.is_file():
        return None
    text = legacy_cv.read_text(encoding="utf-8")
    name = _name_from_cv(text, "default")
    guidelines = ""
    legacy_guide = Path("cv_guidelines.md")
    if legacy_guide.is_file():
        guidelines = legacy_guide.read_text(encoding="utf-8")
    profile = create_profile(name, cv_text=text, guidelines_text=guidelines or None)
    migrate_legacy_outputs(profile.id)
    return profile


def list_profiles_raw() -> list[Path]:
    if not PROFILES_DIR.is_dir():
        return []
    return [p for p in PROFILES_DIR.iterdir() if p.is_dir() and (p / "master_cv.md").is_file()]


def migrate_legacy_outputs(profile_id: str) -> None:
    """Move old outputs/<job>/ folders into outputs/<profile-id>/<job>/."""
    base = Path(os.getenv("OUTPUT_DIR", "outputs"))
    if not base.is_dir():
        return
    dest_root = base / profile_id
    for folder in list(base.iterdir()):
        if not folder.is_dir() or folder.name == profile_id:
            continue
        if not (folder / "cv.md").is_file():
            continue
        dest_root.mkdir(parents=True, exist_ok=True)
        target = dest_root / folder.name
        if target.exists():
            continue
        shutil.move(str(folder), str(target))


def ensure_profiles() -> None:
    """Create profiles/ and migrate a legacy single-CV setup if needed."""
    PROFILES_DIR.mkdir(parents=True, exist_ok=True)
    migrate_legacy_master_cv()
