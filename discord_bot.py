"""Discord interface for Manta CV Agent. Run with: python discord_bot.py

/cvforge — your host master_cv.md + JD
/cvcook  — uploaded CV + JD (another person or alternate source CV)
Both -> pipeline.run_tailor -> Approve PDF | Request changes -> pipeline.revise_tailor.
"""
import os
import re
from pathlib import Path

import discord
from discord import app_commands
from dotenv import load_dotenv

from pipeline import default_output_dir, read_default_cv, revise_tailor, run_tailor
from tools.output_layout import default_resume_pdf_basename, resume_basename_from_cv_filename, upload_output_dir
from tools.jd_loader import load_jd_file
from tools.pdf_exporter import MAX_PAGES
from tools.privacy import require_host_storage

_DISCORD_MSG_LIMIT = 2000

load_dotenv()
require_host_storage()
intents = discord.Intents.default()
client = discord.Client(intents=intents)
tree = app_commands.CommandTree(client)
pending: dict[str, dict] = {}  # drafts waiting for Approve / Request changes / Reject


def _allowed(interaction: discord.Interaction) -> bool:
    channel = os.getenv("DISCORD_CHANNEL_ID", "").strip()
    return not channel or str(interaction.channel_id) == channel


async def _deny_channel(interaction: discord.Interaction) -> bool:
    if _allowed(interaction):
        return False
    await interaction.response.send_message("CVForge is not enabled in this channel.", ephemeral=True)
    return True


def _draft_files(paths: dict) -> list[discord.File]:
    files = [discord.File(paths["md"])]
    for name in ("report", "guide", "pdf"):
        if paths[name].is_file():
            files.append(discord.File(paths[name]))
    return files


def _verify_line(item: dict) -> str:
    critique = item.get("critique") or {}
    if not critique:
        return ""
    pages = critique.get("page_count") or "?"
    revs = item.get("revisions") or 0
    if critique.get("passed"):
        return f"Verified: {pages}/{MAX_PAGES} pages · {revs} self-revision(s)\n"
    fixes = critique.get("fix_instructions") or []
    first = fixes[0][:220] if fixes else "Review the draft against the source."
    return f"Review needed: {pages}/{MAX_PAGES} pages · {first}\n"


def _draft_message(mention: str, item: dict) -> str:
    paths = item["paths"]
    cached = bool(item.get("cached"))
    pdf_ready = paths["pdf"].is_file()
    who = f"{item['company']} · {item['role']}"
    verify_note = _verify_line(item)
    label = "Saved draft" if cached else "Tailored CV"
    matches = item["gap_report"]["matches"]
    remaining = sum(row["status"] != "matched" for row in matches)
    header = (
        f"{mention} **{label} — {who[:180]}**\n{verify_note}"
        f"{remaining}/{len(matches)} requirements need more evidence. See `gap_closing.md`.\n"
        "```markdown\n"
    )
    footer = "```\n" + ("PDF attached." if pdf_ready else "PDF withheld until verification passes.")
    footer += " **Request changes** to revise."
    body = item["markdown"]
    max_body = _DISCORD_MSG_LIMIT - len(header) - len(footer) - 40
    if len(body) > max_body:
        body = body[: max(0, max_body)] + "\n\n… _(continued in attached cv.md)_"
    return header + body + "\n" + footer


def _store_pending(key: str, mention: str, item: dict) -> None:
    paths = item["paths"]
    jd = (item.get("gap_report") or {}).get("jd") or {
        "company": item["company"],
        "role": item["role"],
        "url": "",
    }
    pending[key] = {
        "markdown": item["markdown"],
        "pdf": paths["pdf"],
        "md": paths["md"],
        "folder": paths["folder"],
        "out_root": item.get("out_root") or paths["folder"].parent,
        "jd": jd,
        "cv_source": item.get("cv_source") or "",
        "guidelines": item.get("guidelines") or "",
        "plan": item.get("plan"),
        "mention": mention,
        "resume_pdf_basename": item["resume_pdf_basename"],
    }


class RevisionModal(discord.ui.Modal, title="Request CV changes"):
    feedback = discord.ui.TextInput(
        label="What should be changed?",
        style=discord.TextStyle.paragraph,
        placeholder="e.g. Emphasize Kubernetes & AWS experience; tighten older roles to fit 1 page.",
        required=True,
        max_length=1000,
    )

    def __init__(self, key: str):
        super().__init__()
        self.key = key

    async def on_submit(self, interaction: discord.Interaction):
        item = pending.get(self.key)
        if not item:
            await interaction.response.send_message(
                "This draft has expired. Submit the JD link or file again.", ephemeral=True
            )
            return
        if not item.get("cv_source"):
            await interaction.response.send_message(
                "Source CV context is unavailable for this draft. Run `/cvforge` or `/cvcook` again.",
                ephemeral=True,
            )
            return

        await interaction.response.defer(thinking=True)
        try:
            revised = await revise_tailor(
                jd=item["jd"],
                cv=item["cv_source"],
                previous_markdown=item["markdown"],
                user_feedback=str(self.feedback.value),
                output_dir=item["out_root"],
                guidelines=item["guidelines"],
                plan=item.get("plan"),
                resume_pdf_basename=item.get("resume_pdf_basename"),
            )
            new_key = f"{interaction.id}:{revised['paths']['folder']}"
            pending.pop(self.key, None)
            _store_pending(new_key, item["mention"], revised)
            await interaction.followup.send(
                _draft_message(item["mention"], revised),
                files=_draft_files(revised["paths"]),
                view=ApprovalView(new_key),
            )
        except Exception as exc:
            await interaction.followup.send(
                f"Could not revise this draft ({type(exc).__name__}). Check the input and try again.",
                ephemeral=True,
            )


class ApprovalView(discord.ui.View):
    def __init__(self, key: str):
        super().__init__(timeout=86400)
        self.key = key
        self.approve.disabled = not pending[key]["pdf"].is_file()

    async def on_timeout(self):
        pending.pop(self.key, None)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        item = pending.get(self.key)
        if item and item["mention"] == interaction.user.mention:
            return True
        await interaction.response.send_message("This draft has expired or belongs to another user.", ephemeral=True)
        return False

    @discord.ui.button(label="Approve PDF", style=discord.ButtonStyle.success)
    async def approve(self, interaction: discord.Interaction, button: discord.ui.Button):
        item = pending.pop(self.key, None)
        if not item:
            await interaction.response.send_message(
                "This draft has expired. Submit the JD link or file again.", ephemeral=True
            )
            return
        try:
            if not item["pdf"].is_file() or item["md"].read_text(encoding="utf-8") != item["markdown"]:
                await interaction.response.send_message("This draft changed. Review the latest version.", ephemeral=True)
                return
            await interaction.response.send_message(
                f"{item['mention']} Approved PDF",
                files=[discord.File(item["pdf"]), discord.File(item["md"])],
            )
        except Exception as exc:
            pending[self.key] = item
            await interaction.response.send_message(f"PDF export failed: {exc}", ephemeral=True)

    @discord.ui.button(label="Request changes", style=discord.ButtonStyle.primary)
    async def request_changes(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.key not in pending:
            await interaction.response.send_message(
                "This draft has expired. Submit the JD link or file again.", ephemeral=True
            )
            return
        await interaction.response.send_modal(RevisionModal(self.key))

    @discord.ui.button(label="Reject", style=discord.ButtonStyle.secondary)
    async def reject(self, interaction: discord.Interaction, button: discord.ui.Button):
        pending.pop(self.key, None)
        await interaction.response.send_message(
            "Review closed. Saved files were not deleted.",
            ephemeral=True,
        )


def _jd_urls(urls: str | None) -> list[str]:
    return re.findall(r"https?://\S+", urls or "")


async def _jd_file_payload(jd_file: discord.Attachment | None) -> list[dict]:
    if not jd_file:
        return []
    return [{"name": jd_file.filename or "jd.txt", "bytes": await jd_file.read()}]


async def _read_uploaded_cv(cv_file: discord.Attachment) -> tuple[str | None, str | None]:
    """Return (markdown, error_message)."""
    loaded = load_jd_file(cv_file.filename or "cv.txt", await cv_file.read())
    if loaded.get("error"):
        return None, loaded["error"]
    return loaded["markdown"], None


async def _run_and_reply(
    interaction: discord.Interaction,
    *,
    cv_text: str,
    out_root: Path,
    guidelines: str | None,
    url_list: list[str],
    jd_file: discord.Attachment | None,
    resume_pdf_basename: str,
) -> None:
    if not interaction.response.is_done():
        await interaction.response.defer(thinking=True)
    try:
        mention = interaction.user.mention
        results = await run_tailor(
            cv_text,
            urls=url_list,
            jd_files=await _jd_file_payload(jd_file),
            output_dir=out_root,
            guidelines=guidelines,
            resume_pdf_basename=resume_pdf_basename,
        )
        for item in results:
            paths = item["paths"]
            key = f"{interaction.id}:{paths['folder']}"
            _store_pending(key, mention, item)
            await interaction.followup.send(
                _draft_message(mention, item),
                files=_draft_files(paths),
                view=ApprovalView(key),
            )
    except Exception as exc:
        await interaction.followup.send(
            f"Could not complete this request ({type(exc).__name__}). Try attaching a complete JD file.",
            ephemeral=True,
        )


@tree.command(name="cvforge", description="Tailor your master CV to a job (uses host master_cv.md).")
@app_commands.describe(
    urls="One or more JD URLs, separated by spaces",
    jd_file="JD as PDF, DOCX, TXT, or Markdown (use with or instead of urls)",
)
async def cvforge(
    interaction: discord.Interaction,
    urls: str | None = None,
    jd_file: discord.Attachment | None = None,
):
    if await _deny_channel(interaction):
        return
    url_list = _jd_urls(urls)
    if not url_list and not jd_file:
        await interaction.response.send_message(
            "Provide at least one **JD URL** or attach a **JD file** (.pdf, .docx, .md, .txt).",
            ephemeral=True,
        )
        return
    try:
        cv_text = read_default_cv()
        out_root = default_output_dir()
        guidelines = None
    except FileNotFoundError as exc:
        await interaction.response.send_message(str(exc), ephemeral=True)
        return

    await _run_and_reply(
        interaction,
        cv_text=cv_text,
        out_root=out_root,
        guidelines=guidelines,
        url_list=url_list,
        jd_file=jd_file,
        resume_pdf_basename=default_resume_pdf_basename(),
    )


@tree.command(
    name="cvcook",
    description="Tailor an uploaded CV to a job (new source CV + JD; not your master_cv.md).",
)
@app_commands.describe(
    cv_file="Source CV (.md, .txt, .pdf, .docx) — facts must come from this file only",
    urls="One or more JD URLs, separated by spaces",
    jd_file="JD as PDF, DOCX, TXT, or Markdown (use with or instead of urls)",
)
async def cvcook(
    interaction: discord.Interaction,
    cv_file: discord.Attachment,
    urls: str | None = None,
    jd_file: discord.Attachment | None = None,
):
    if await _deny_channel(interaction):
        return
    url_list = _jd_urls(urls)
    if not url_list and not jd_file:
        await interaction.response.send_message(
            "Provide at least one **JD URL** or attach a **JD file**, plus **cv_file**.",
            ephemeral=True,
        )
        return
    await interaction.response.defer(thinking=True)
    cv_text, cv_err = await _read_uploaded_cv(cv_file)
    if cv_err:
        await interaction.followup.send(f"Could not read CV file: {cv_err}", ephemeral=True)
        return
    assert cv_text is not None
    out_root = upload_output_dir(default_output_dir(), cv_file.filename or "upload", cv_text)
    guidelines = ""
    pdf_base = resume_basename_from_cv_filename(cv_file.filename or "upload")
    await _run_and_reply(
        interaction,
        cv_text=cv_text,
        out_root=out_root,
        guidelines=guidelines,
        url_list=url_list,
        jd_file=jd_file,
        resume_pdf_basename=pdf_base,
    )


@client.event
async def on_ready():
    await tree.sync()
    print(f"CVForge connected as {client.user}")


if __name__ == "__main__":
    token = os.getenv("DISCORD_BOT_TOKEN")
    if not token:
        raise SystemExit("Set DISCORD_BOT_TOKEN in .env")
    client.run(token)
