"""Discord interface for CVForge. Run with: python discord_bot.py

Flow: /cvforge → (optional cache hit) → LangGraph → post draft → Approve writes PDF.
"""
import os
import re
from pathlib import Path

import discord
from discord import app_commands
from dotenv import load_dotenv

from agent import build_graph
from tools.output_layout import cached_outputs_for_urls, output_paths, write_draft_outputs
from tools.pdf_exporter import export_pdf

_DISCORD_MSG_LIMIT = 2000  # Discord hard cap; longer CVs are truncated in the chat body

load_dotenv()
intents = discord.Intents.default()
client = discord.Client(intents=intents)
tree = app_commands.CommandTree(client)
# In-memory drafts waiting for Approve/Reject. Lost if the bot restarts.
pending: dict[str, dict] = {}


def _allowed(interaction: discord.Interaction) -> bool:
    """If DISCORD_CHANNEL_ID is set, ignore commands from other channels."""
    channel = os.getenv("DISCORD_CHANNEL_ID", "").strip()
    return not channel or str(interaction.channel_id) == channel


class ApprovalView(discord.ui.View):
    """Approve / Reject buttons shown under a new (or cached-but-no-PDF) draft."""

    def __init__(self, key: str):
        super().__init__(timeout=86400)  # buttons expire after 24 hours
        self.key = key

    @discord.ui.button(label="Approve and export PDF", style=discord.ButtonStyle.success)
    async def approve(self, interaction: discord.Interaction, button: discord.ui.Button):
        item = pending.pop(self.key, None)
        if not item:
            await interaction.response.send_message("This draft has expired. Submit the JD link or file again.", ephemeral=True)
            return
        try:
            export_pdf(item["markdown"], item["pdf"])
            await interaction.response.send_message(
                f"{item['mention']} PDF exported to `{item['folder']}`",
                files=[discord.File(item["pdf"]), discord.File(item["md"])],
            )
        except Exception as exc:
            pending[self.key] = item  # keep the draft so Approve can be retried
            await interaction.response.send_message(f"PDF export failed: {exc}", ephemeral=True)

    @discord.ui.button(label="Request changes / reject", style=discord.ButtonStyle.secondary)
    async def reject(self, interaction: discord.Interaction, button: discord.ui.Button):
        pending.pop(self.key, None)
        await interaction.response.send_message("Draft rejected. Submit the JD link or file again with your requested changes.", ephemeral=True)


@tree.command(name="cvforge", description="Draft a tailored CV from a JD link and/or an uploaded file")
@app_commands.describe(
    urls="Optional: one or more JD URLs, separated by spaces",
    jd_file="Optional: JD as PDF, DOCX, TXT, or Markdown",
)
async def cvforge(
    interaction: discord.Interaction,
    urls: str | None = None,
    jd_file: discord.Attachment | None = None,
):
    if not _allowed(interaction):
        await interaction.response.send_message("CVForge is not enabled in this channel.", ephemeral=True)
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
    cv_path = Path(os.getenv("MASTER_CV_PATH", "master_cv.md"))
    if not cv_path.is_file():
        await interaction.response.send_message(f"Master CV not found: `{cv_path}`", ephemeral=True)
        return
    # Discord requires a reply within a few seconds; defer while scrape/LLM runs.
    await interaction.response.defer(thinking=True)
    try:
        out_root = Path(os.getenv("OUTPUT_DIR", "outputs"))
        out_root.mkdir(parents=True, exist_ok=True)
        mention = interaction.user.mention

        # Fast path: every URL already has a saved folder (matched via gaps.json jd.url).
        # File uploads skip this path because there is no stable URL until parse.
        cached = None
        if url_list and not jd_files:
            cached = cached_outputs_for_urls(out_root, url_list)

        if cached is not None:
            outputs = cached
        else:
            payload: dict = {
                "urls": url_list,
                "cv": cv_path.read_text(encoding="utf-8"),
                "output_dir": str(out_root),
            }
            if jd_files:
                payload["jd_files"] = jd_files
            result = await build_graph().ainvoke(payload)
            outputs = result["outputs"]

        for item in outputs:
            from_cache = bool(item.get("cached"))
            if from_cache:
                paths = output_paths(out_root, item["company"], item["role"])
            else:
                paths = write_draft_outputs(out_root, item)
            key = f"{interaction.id}:{paths['folder'].name}"
            pending[key] = {
                "markdown": item["markdown"],
                "pdf": paths["pdf"],
                "md": paths["md"],
                "report": paths["report"],
                "folder": paths["folder"],
                "mention": mention,
            }
            if from_cache:
                header = (
                    f"{mention} **Already on file — {item['company']} · {item['role']}**\n"
                    f"Reusing your saved CV in `{paths['folder']}` (not regenerated).\n\n```markdown\n"
                )
            else:
                header = (
                    f"{mention} **Tailored CV — {item['company']} · {item['role']}**\n"
                    f"Saved under `{paths['folder']}`\n\n```markdown\n"
                )
            pdf_ready = paths["pdf"].is_file()
            if from_cache and pdf_ready:
                footer = (
                    "```\nGap report and PDF attached. "
                    "To force a new draft, remove that folder under `outputs/` and run `/cvforge` again."
                )
            elif from_cache:
                footer = "```\nGap report attached. **Approve** to export PDF, or remove the folder to regenerate."
            else:
                footer = "```\nGap report attached. **Approve** to export PDF here, or **Reject** to discard."
            body = item["markdown"]
            max_body = _DISCORD_MSG_LIMIT - len(header) - len(footer) - 40
            if len(body) > max_body:
                body = body[: max(0, max_body)] + "\n\n… _(continued in attached cv.md)_"
            files = [discord.File(paths["md"])]
            if paths["report"].is_file():
                files.append(discord.File(paths["report"]))
            if pdf_ready:
                files.append(discord.File(paths["pdf"]))
            # Cached + PDF already exists: attachments only, no Approve button.
            view = None if (from_cache and pdf_ready) else ApprovalView(key)
            await interaction.followup.send(header + body + footer, files=files, view=view)
    except Exception as exc:
        await interaction.followup.send(f"CVForge could not complete this request: `{type(exc).__name__}: {exc}`")


@client.event
async def on_ready():
    await tree.sync()  # register /cvforge with Discord
    print(f"CVForge connected as {client.user}")


if __name__ == "__main__":
    token = os.getenv("DISCORD_BOT_TOKEN")
    if not token:
        raise SystemExit("Set DISCORD_BOT_TOKEN in .env")
    client.run(token)
