"""Discord interface for CVForge. Run with: python discord_bot.py"""
import asyncio
import json
import os
import re
from pathlib import Path

import discord
from discord import app_commands
from dotenv import load_dotenv

from agent import build_graph
from tools.pdf_exporter import export_pdf

load_dotenv()
intents = discord.Intents.default()
client = discord.Client(intents=intents)
tree = app_commands.CommandTree(client)
pending: dict[str, dict] = {}


def _allowed(interaction: discord.Interaction) -> bool:
    channel = os.getenv("DISCORD_CHANNEL_ID", "").strip()
    return not channel or str(interaction.channel_id) == channel


class ApprovalView(discord.ui.View):
    def __init__(self, key: str):
        super().__init__(timeout=86400)
        self.key = key

    @discord.ui.button(label="Approve and export PDF", style=discord.ButtonStyle.success)
    async def approve(self, interaction: discord.Interaction, button: discord.ui.Button):
        item = pending.pop(self.key, None)
        if not item:
            await interaction.response.send_message("This draft has expired. Submit the JD link or file again.", ephemeral=True)
            return
        try:
            export_pdf(item["markdown"], item["pdf"], Path(__file__).parent / "templates/cv_template.html")
            await interaction.response.send_message("Approved CV and gap report:", files=[discord.File(item["pdf"]), discord.File(item["report"])])
        except Exception as exc:
            pending[self.key] = item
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
    await interaction.response.defer(thinking=True)
    try:
        payload: dict = {"urls": url_list, "cv": cv_path.read_text(encoding="utf-8")}
        if jd_files:
            payload["jd_files"] = jd_files
        result = await build_graph().ainvoke(payload)
        outdir = Path(os.getenv("OUTPUT_DIR", "outputs")); outdir.mkdir(parents=True, exist_ok=True)
        for item in result["outputs"]:
            safe = re.sub(r"[^a-z0-9]+", "-", f"{item['company']}-{item['role']}".lower()).strip("-") or "cv"
            md = outdir / f"{safe}.md"; report = outdir / f"{safe}-gaps.json"; pdf = outdir / f"{safe}.pdf"
            md.write_text(item["markdown"], encoding="utf-8")
            report.write_text(json.dumps(item["gap_report"], ensure_ascii=False, indent=2), encoding="utf-8")
            key = f"{interaction.id}:{safe}"
            pending[key] = {"markdown": item["markdown"], "pdf": pdf, "report": report}
            preview = item["markdown"]
            if len(preview) > 1500: preview = preview[:1500] + "…"
            await interaction.followup.send(f"**Draft: {item['company']} — {item['role']}**\n{preview}\n\nReview the Markdown and gap report, then approve PDF export or reject.", files=[discord.File(md), discord.File(report)], view=ApprovalView(key))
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
