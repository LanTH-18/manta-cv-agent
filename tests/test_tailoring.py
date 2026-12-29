"""Offline tests: real graphs, prompt rendering and PDF layout; no provider or Discord calls."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock, patch

from pypdf import PdfReader

from pipeline import revise_tailor, run_tailor
from schemas import MatchReport, ParsedJD, TailorPlan
from tools.gap_closing import gap_guide, ground_plan, writer_context
from tools.llm import LLMResult
from tools.output_layout import upload_output_dir
from tools.pdf_exporter import count_pages, export_pdf, render_document

CV = "# Example Candidate\n**Target titles:** Director\nBuilt **Python** jobs.\nMaintained scheduled imports."
JD = {"company": "Example", "role": "Engineer", "requirements": ["Python", "Workflow scheduling", "Go"]}
URL = "https://example.org/job"
PLAN = {
    "priority_requirements": ["Workflow scheduling", "Python"],
    "matches": [
        {"requirement": "Python", "status": "matched", "evidence": ["Built Python jobs."]},
        {"requirement": "Workflow scheduling", "status": "partial",
         "evidence": ["Maintained scheduled imports."], "missing": "No scheduling ownership.",
         "question": "Who wrote the schedule?", "next_step": "Build a retry demo."},
        {"requirement": "Go", "status": "gap", "question": "Have you written Go?",
         "next_step": "Publish a tested Go CLI.", "missing": "No Go project."},
    ],
}
DRAFT = "# Example Candidate\n\n## Experience\n\n- Built Python jobs."


class EvidenceTests(TestCase):
    def test_grounding_and_coverage(self):
        jd = ParsedJD(url=URL, **JD)
        plan = TailorPlan.model_validate(PLAN)
        plan.matches[2].status = "matched"
        plan.matches[2].evidence = ["Built a Go compiler."]
        plan.matches.pop(1)
        plan = ground_plan(plan, jd, CV)
        self.assertEqual([m.status for m in plan.matches], ["gap", "matched", "gap"])
        self.assertEqual(plan.matches[2].evidence, [])
        self.assertTrue(plan.matches[0].next_step)
        self.assertNotIn("Go CLI", str(writer_context(plan)))

    def test_no_open_gaps(self):
        jd = ParsedJD(url=URL, requirements=["Python"])
        plan = ground_plan(TailorPlan.model_validate(PLAN), jd, CV)
        guide = gap_guide(MatchReport(jd=jd, matches=plan.matches))
        self.assertIn("No open gaps", guide)
        self.assertNotIn("Next step", guide)

    def test_substrings_do_not_prove_experience(self):
        jd = ParsedJD(url=URL, requirements=["Go"])
        plan = TailorPlan.model_validate({"matches": [
            {"requirement": "Go", "status": "matched", "evidence": ["Go", "20%"]},
        ]})
        result = ground_plan(plan, jd, "Used Google Drive. Increased throughput by 120%.")
        self.assertEqual(result.matches[0].status, "gap")

    def test_same_filename_different_candidates(self):
        self.assertNotEqual(upload_output_dir(Path("out"), "cv.pdf", "A"),
                            upload_output_dir(Path("out"), "cv.pdf", "B"))

    def test_pdf_limit(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "test.pdf"
            two = DRAFT + "\n\n" + "- Maintained the deployment pipeline.\n" * 55
            self.assertEqual(count_pages(two), 2)
            export_pdf(two, path)
            self.assertEqual(len(PdfReader(path).pages), 2)
            with self.assertRaises(ValueError):
                export_pdf(two * 4, path)


class PipelineTests(IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.calls = []
        self.drafts = []
        self.passed = True
        for node in ("parse", "plan", "tailor", "verify"):
            self.enterContext(patch(f"agent.nodes.{node}.chat_json_traced", self.model))
        self.enterContext(patch("agent.nodes.intake.scrape_jd", AsyncMock(
            side_effect=lambda url: {"url": url, "markdown": "Example Python job", "error": None}
        )))
        self.enterContext(patch("pipeline.load_cv_guidelines", side_effect=AssertionError("owner guidelines")))

    def model(self, system, user, *, role, agent):
        self.calls.append(agent)
        self.assertNotIn("{{", system)
        self.assertNotIn("Target titles:** Director", user)
        if agent == "parse":
            self.assertNotIn("Example Candidate", user)
            data = JD
        elif agent == "plan":
            self.assertIn("next_step", system)
            data = PLAN
        elif agent == "tailor":
            self.assertNotIn("Publish a tested Go CLI", user)
            data = {"markdown": self.drafts.pop(0) if self.drafts else DRAFT}
        else:
            self.assertNotIn("Publish a tested Go CLI", user)
            data = {"passed": self.passed, "fix_instructions": [] if self.passed else ["Correct the claim."]}
        return LLMResult(data=data, reasoning="do not persist", model="stub", role=role, duration_ms=1)

    async def generate(self, cv=CV, urls=None, guidelines=""):
        return await run_tailor(cv, urls=urls or [URL], guidelines=guidelines, output_dir=self.root)

    async def test_guide_cache_and_revisions(self):
        item, = await self.generate()
        self.assertEqual(self.calls, ["parse", "plan", "tailor", "verify"])
        paths = item["paths"]
        self.assertIn("Who wrote the schedule?", paths["guide"].read_text())
        self.assertIn("Publish a tested Go CLI", paths["guide"].read_text())
        self.assertNotIn("do not persist", paths["trace"].read_text())
        self.assertNotIn("Go CLI", PdfReader(paths["pdf"]).pages[0].extract_text())
        self.assertEqual(len(json.loads(paths["report"].read_text())["matches"]), 3)
        cached, = await self.generate()
        self.assertTrue(cached["cached"])
        self.assertEqual(len(self.calls), 4)
        self.passed = False
        revised = await revise_tailor(
            cv=CV, jd=cached["gap_report"]["jd"], plan=cached["plan"], previous_markdown=DRAFT,
            user_feedback="Tighten", output_dir=self.root, max_revisions=0,
        )
        self.assertEqual(self.calls[4:], ["tailor", "verify"])
        self.assertFalse(revised["critique"]["passed"])
        self.assertFalse(paths["pdf"].exists())
        self.assertEqual(revised["gap_report"], item["gap_report"])

    async def test_changed_inputs_mixed_batch_and_file(self):
        await self.generate()
        changed, = await self.generate(CV + "\nOther project.")
        self.assertFalse(changed["cached"])
        updated, = await self.generate(CV + "\nOther project.", guidelines="Brief")
        self.assertFalse(updated["cached"])
        batch = await self.generate(CV + "\nOther project.", [URL, URL + "2", URL + "3"], "Brief")
        self.assertEqual([item["cached"] for item in batch], [True, False, False])
        self.assertEqual(len({item["paths"]["folder"] for item in batch}), 3)
        for item in batch:
            self.assertEqual([t["node"] for t in item["trace"]], ["parse", "plan", "tailor", "verify"])
        item, = await run_tailor(CV, jd_files=[{"name": "role.txt", "bytes": b"Example Python job"}],
                                 guidelines="", output_dir=self.root)
        self.assertFalse(item["cached"])

    async def test_layout_retry_skips_critic(self):
        self.drafts = [DRAFT + "\n\n" + "- Old detail.\n" * 180, DRAFT]
        item, = await self.generate()
        self.assertEqual(self.calls, ["parse", "plan", "tailor", "tailor", "verify"])
        self.assertTrue(item["critique"]["passed"])
        self.assertEqual(item["revisions"], 1)

    async def test_discord_delivery_and_single_render(self):
        with patch("tools.privacy.require_host_storage"), patch("dotenv.load_dotenv"):
            import discord_bot as bot

        with patch("agent.nodes.verify.render_document", wraps=render_document) as render:
            item, = await self.generate()
            self.assertEqual(render.call_count, 1)
        self.assertNotIn("pdf_bytes", item)
        self.assertIn("gap_closing.md", bot._draft_message("@test", item))
        files = bot._draft_files(item["paths"])
        try:
            self.assertEqual({f.filename for f in files}, {
                "cv.md", "gaps.json", "gap_closing.md", item["paths"]["pdf"].name,
            })
        finally:
            for attachment in files:
                attachment.close()
        bot._store_pending("example", "@test", item)
        view = bot.ApprovalView("example")
        self.assertFalse(view.approve.disabled)
        await view.on_timeout()
        self.assertNotIn("example", bot.pending)

    async def test_legacy_revision_replans_and_rejects_coaching(self):
        self.drafts = [DRAFT + "\n\n## Gap-closing plan\nPractice a new skill."]
        item = await revise_tailor(
            cv=CV, jd={"url": URL, **JD}, previous_markdown=DRAFT, user_feedback="Fix headings",
            plan={"selected_evidence": []}, output_dir=self.root, max_revisions=0,
        )
        self.assertEqual(self.calls, ["plan", "tailor"])
        self.assertFalse(item["critique"]["passed"])
        self.assertFalse(item["paths"]["pdf"].exists())
        self.assertTrue(item["paths"]["guide"].is_file())
