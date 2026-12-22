"""Discord interface for CVForge. Run with: python discord_bot.py

Flow: /cvforge -> pipeline.run_tailor (plan -> tailor <-> verify)
      -> Approve writes PDF | Request changes opens a modal -> pipeline.revise_tailor.
Default CV is master_cv.md. To tailor someone else, attach their CV and a JD.
"""
import os
import re
from pathlib import Path

import discord
from discord import app_commands
from dotenv import load_dotenv

from pipeline import default_output_dir, read_default_cv, revise_tailor, run_tailor
from tools.jd_loader import load_jd_file
from tools.pdf_exporter import MAX_PAGES, export_pdf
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
    if paths["report"].is_file():
        files.append(discord.File(paths["report"]))
    if paths["pdf"].is_file():
        files.append(discord.File(paths["pdf"]))
    return files


def _verify_line(item: dict) -> str:
    critique = item.get("critique") or {}
    if not critique:
        return ""
    pages = critique.get("page_count") or "?"
    revs = item.get("revisions") or 0
    if critique.get("passed"):
        return f"Verified: {pages}/{MAX_PAGES} pages · {revs} self-revision(s)\n"
    issues = len(critique.get("fix_instructions") or [])
    return f"Review needed: {pages}/{MAX_PAGES} pages · {issues} open check(s) after {revs} revision(s)\n"


def _draft_message(mention: str, item: dict) -> tuple[str, bool]:
    paths = item["paths"]
    cached = bool(item.get("cached"))
    pdf_ready = paths["pdf"].is_file()
    who = f"{item['company']} · {item['role']}"
    verify_note = _verify_line(item)
    if cached:
        header = (
            f"{mention} **Already on file — {who}**\n"
            f"Reusing the saved CV in `{paths['folder']}` (not regenerated).\n"
            f"{verify_note}\n```markdown\n"
        )
        footer = (
            "```\nGap report and PDF attached. "
            "Use **Request changes** to revise, or remove the folder to regenerate."
            if pdf_ready
            else "```\nGap report attached. **Approve** to export PDF, or **Request changes** to revise."
        )
    else:
        header = (
            f"{mention} **Tailored CV — {who}**\n"
            f"Saved under `{paths['folder']}`\n"
            f"{verify_note}\n```markdown\n"
        )
        footer = (
            "```\nGap report attached. **Approve** to export PDF, "
            "**Request changes** to revise with feedback, or **Reject** to discard."
        )
    body = item["markdown"]
    max_body = _DISCORD_MSG_LIMIT - len(header) - len(footer) - 40
    if len(body) > max_body:
        body = body[: max(0, max_body)] + "\n\n… _(continued in attached cv.md)_"
    show_buttons = True
    return header + body + footer, show_buttons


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
                "Source CV context is unavailable for this draft. Run `/cvforge` again.",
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
            )
            new_key = f"{interaction.id}:{revised['paths']['folder']}"
            pending.pop(self.key, None)
            _store_pending(new_key, item["mention"], revised)
            text, show_buttons = _draft_message(item["mention"], revised)
            await interaction.followup.send(
                text,
                files=_draft_files(revised["paths"]),
                view=ApprovalView(new_key) if show_buttons else None,
            )
        except Exception as exc:
            await interaction.followup.send(
                f"CVForge could not revise this draft: `{type(exc).__name__}: {exc}`"
            )


class ApprovalView(discord.ui.View):
    def __init__(self, key: str):
        super().__init__(timeout=86400)
        self.key = key

    @discord.ui.button(label="Approve and export PDF", style=discord.ButtonStyle.success)
    async def approve(self, interaction: discord.Interaction, button: discord.ui.Button):
        item = pending.pop(self.key, None)
        if not item:
            await interaction.response.send_message(
                "This draft has expired. Submit the JD link or file again.", ephemeral=True
            )
            return
        try:
            export_pdf(item["markdown"], item["pdf"])
            await interaction.response.send_message(
                f"{item['mention']} PDF exported to `{item['folder']}`",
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
            "Draft discarded. Submit the JD link or file again whenever you want a fresh run.",
            ephemeral=True,
        )


@tree.command(name="cvforge", description="Draft a tailored CV from a JD. Attach a CV only for someone else.")
@app_commands.describe(
    urls="Optional: one or more JD URLs, separated by spaces",
    jd_file="Optional: JD as PDF, DOCX, TXT, or Markdown",
    cv_file="Required for another person: their CV (.md, .txt, .pdf, .docx). Omit to use your master_cv.md",
)
async def cvforge(
    interaction: discord.Interaction,
    urls: str | None = None,
    jd_file: discord.Attachment | None = None,
    cv_file: discord.Attachment | None = None,
):
    if await _deny_channel(interaction):
        return
    url_list = re.findall(r"https?://\S+", urls or "")
    jd_files: list[dict] = []
    if jd_file:
        jd_files.append({"name": jd_file.filename or "jd.txt", "bytes": await jd_file.read()})
    if not url_list and not jd_files:
        await interaction.response.send_message(
            "Provide at least one **JD URL** or attach a **JD file** (.pdf, .docx, .md, .txt).",
            ephemeral=True,
        )
        return

    try:
        if cv_file:
            loaded = load_jd_file(cv_file.filename or "cv.txt", await cv_file.read())
            if loaded.get("error"):
                await interaction.response.send_message(
                    f"Could not read CV file: {loaded['error']}", ephemeral=True
                )
                return
            cv_text = loaded["markdown"]
            stem = Path(cv_file.filename or "other-cv").stem or "other-cv"
            out_root = default_output_dir() / stem
            guidelines = ""
        else:
            cv_text = read_default_cv()
            out_root = default_output_dir()
            guidelines = None
    except FileNotFoundError as exc:
        await interaction.response.send_message(str(exc), ephemeral=True)
        return

    await interaction.response.defer(thinking=True)
    try:
        mention = interaction.user.mention
        results = await run_tailor(
            cv_text,
            urls=url_list,
            jd_files=jd_files,
            output_dir=out_root,
            guidelines=guidelines,
        )
        for item in results:
            paths = item["paths"]
            key = f"{interaction.id}:{paths['folder']}"
            _store_pending(key, mention, item)
            text, show_buttons = _draft_message(mention, item)
            await interaction.followup.send(
                text,
                files=_draft_files(paths),
                view=ApprovalView(key) if show_buttons else None,
            )
    except Exception as exc:
        await interaction.followup.send(f"CVForge could not complete this request: `{type(exc).__name__}: {exc}`")


@client.event
async def on_ready():
    await tree.sync()
    print(f"CVForge connected as {client.user}")


if __name__ == "__main__":
    token = os.getenv("DISCORD_BOT_TOKEN")
    if not token:
        raise SystemExit("Set DISCORD_BOT_TOKEN in .env")
    client.run(token)
