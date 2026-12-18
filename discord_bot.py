"""Discord interface for CVForge. Run with: python discord_bot.py

Flow: pick a profile → /cvforge → pipeline.run_for_profile → Approve writes PDF.
"""
import os
import re

import discord
from discord import app_commands
from dotenv import load_dotenv

from pipeline import run_for_profile
from tools.jd_loader import load_jd_file
from tools.pdf_exporter import export_pdf
from tools.privacy import require_host_storage
from tools.profiles import create_profile, ensure_profiles, list_profiles, resolve_profile

_DISCORD_MSG_LIMIT = 2000

load_dotenv()
require_host_storage()
ensure_profiles()
intents = discord.Intents.default()
client = discord.Client(intents=intents)
tree = app_commands.CommandTree(client)
pending: dict[str, dict] = {}  # drafts waiting for Approve/Reject; lost on restart


def _allowed(interaction: discord.Interaction) -> bool:
    channel = os.getenv("DISCORD_CHANNEL_ID", "").strip()
    return not channel or str(interaction.channel_id) == channel


async def _deny_channel(interaction: discord.Interaction) -> bool:
    if _allowed(interaction):
        return False
    await interaction.response.send_message("CVForge is not enabled in this channel.", ephemeral=True)
    return True


async def _profile_autocomplete(
    interaction: discord.Interaction, current: str
) -> list[app_commands.Choice[str]]:
    needle = (current or "").lower()
    choices = []
    for profile in list_profiles():
        label = f"{profile.name} ({profile.id})"
        if needle and needle not in label.lower() and needle not in profile.id:
            continue
        choices.append(app_commands.Choice(name=label[:100], value=profile.id))
        if len(choices) >= 25:
            break
    return choices


def _draft_files(paths: dict) -> list[discord.File]:
    files = [discord.File(paths["md"])]
    if paths["report"].is_file():
        files.append(discord.File(paths["report"]))
    if paths["pdf"].is_file():
        files.append(discord.File(paths["pdf"]))
    return files


def _draft_message(mention: str, person_name: str, item: dict) -> tuple[str, bool]:
    paths = item["paths"]
    cached = bool(item.get("cached"))
    pdf_ready = paths["pdf"].is_file()
    who = f"{person_name} · {item['company']} · {item['role']}"
    if cached:
        header = (
            f"{mention} **Already on file — {who}**\n"
            f"Reusing the saved CV in `{paths['folder']}` (not regenerated).\n\n```markdown\n"
        )
        footer = (
            "```\nGap report and PDF attached. "
            "To force a new draft, remove that folder under `outputs/` and run `/cvforge` again."
            if pdf_ready
            else "```\nGap report attached. **Approve** to export PDF, or remove the folder to regenerate."
        )
    else:
        header = (
            f"{mention} **Tailored CV — {who}**\n"
            f"Saved under `{paths['folder']}`\n\n```markdown\n"
        )
        footer = "```\nGap report attached. **Approve** to export PDF here, or **Reject** to discard."
    body = item["markdown"]
    max_body = _DISCORD_MSG_LIMIT - len(header) - len(footer) - 40
    if len(body) > max_body:
        body = body[: max(0, max_body)] + "\n\n… _(continued in attached cv.md)_"
    show_buttons = not (cached and pdf_ready)
    return header + body + footer, show_buttons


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

    @discord.ui.button(label="Request changes / reject", style=discord.ButtonStyle.secondary)
    async def reject(self, interaction: discord.Interaction, button: discord.ui.Button):
        pending.pop(self.key, None)
        await interaction.response.send_message(
            "Draft rejected. Submit the JD link or file again with your requested changes.",
            ephemeral=True,
        )


@tree.command(name="profiles", description="List person profiles available for CV tailoring")
async def profiles_cmd(interaction: discord.Interaction):
    if await _deny_channel(interaction):
        return
    rows = list_profiles()
    if not rows:
        await interaction.response.send_message(
            "No profiles yet. Use `/profile-create` with a person's name.",
            ephemeral=True,
        )
        return
    lines = [f"• **{p.name}** (`{p.id}`)" for p in rows]
    await interaction.response.send_message("Profiles:\n" + "\n".join(lines), ephemeral=True)


@tree.command(name="profile-create", description="Create a profile for one person")
@app_commands.describe(
    name="Person's display name",
    cv_file="Optional: that person's CV (.md, .txt, .pdf, .docx)",
)
async def profile_create(
    interaction: discord.Interaction,
    name: str,
    cv_file: discord.Attachment | None = None,
):
    if await _deny_channel(interaction):
        return
    cv_text = None
    if cv_file:
        loaded = load_jd_file(cv_file.filename or "cv.txt", await cv_file.read())
        if loaded.get("error"):
            await interaction.response.send_message(f"Could not read CV file: {loaded['error']}", ephemeral=True)
            return
        cv_text = loaded["markdown"]
    try:
        profile = create_profile(name, cv_text=cv_text)
    except (ValueError, FileExistsError) as exc:
        await interaction.response.send_message(str(exc), ephemeral=True)
        return
    await interaction.response.send_message(
        f"Created profile **{profile.name}** (`{profile.id}`).\n"
        f"Facts file: `{profile.cv_path}`\n"
        "Fill in that person's real experience, then run `/cvforge` with this profile.",
        ephemeral=True,
    )


@tree.command(name="cvforge", description="Draft a tailored CV for a profile from a JD link and/or file")
@app_commands.describe(
    profile="Person profile to tailor (optional if only one profile exists)",
    urls="Optional: one or more JD URLs, separated by spaces",
    jd_file="Optional: JD as PDF, DOCX, TXT, or Markdown",
)
@app_commands.autocomplete(profile=_profile_autocomplete)
async def cvforge(
    interaction: discord.Interaction,
    profile: str | None = None,
    urls: str | None = None,
    jd_file: discord.Attachment | None = None,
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
        person = resolve_profile(profile)
    except (FileNotFoundError, ValueError) as exc:
        await interaction.response.send_message(str(exc), ephemeral=True)
        return

    await interaction.response.defer(thinking=True)
    try:
        mention = interaction.user.mention
        results = await run_for_profile(person, urls=url_list, jd_files=jd_files)
        for item in results:
            paths = item["paths"]
            key = f"{interaction.id}:{person.id}:{paths['folder'].name}"
            pending[key] = {
                "markdown": item["markdown"],
                "pdf": paths["pdf"],
                "md": paths["md"],
                "folder": paths["folder"],
                "mention": mention,
            }
            text, show_buttons = _draft_message(mention, person.name, item)
            await interaction.followup.send(
                text,
                files=_draft_files(paths),
                view=ApprovalView(key) if show_buttons else None,
            )
    except Exception as exc:
        await interaction.followup.send(f"CVForge could not complete this request: `{type(exc).__name__}: {exc}`")


@client.event
async def on_ready():
    ensure_profiles()
    await tree.sync()
    print(f"CVForge connected as {client.user}")


if __name__ == "__main__":
    token = os.getenv("DISCORD_BOT_TOKEN")
    if not token:
        raise SystemExit("Set DISCORD_BOT_TOKEN in .env")
    client.run(token)
