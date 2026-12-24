"""The merge verdict, decided from the files the skill tells agents to write."""

import re
import subprocess
import sys
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills/ds-code-review"
sys.path.insert(0, str(SKILL / "scripts"))
import review


class Decide(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for name in ("entries", "verdicts", "evidence/F01"):
            (self.root / name).mkdir(parents=True)
        (self.root / "evidence/F01/run.log").write_text("base accepts, head drops\n")

    def entry(self, name="F01", severity="must-fix", kind="finding", skipped=None):
        lines = ["# Missed receipt: local completion", f"- kind: {kind}", "- cause: a.py:1"]
        lines += [f"- severity: {severity}"] if severity else []
        lines += ["## Scenarios", "- a.py:1: local completion → no receipt"]
        lines += [f"- verify: skipped ({skipped})"] if skipped else []
        (self.root / "entries" / f"{name}.md").write_text("\n".join(lines) + "\n")

    def verdict(self, name="F01", sections=("Finding", "Method", "Evidence"), **header):
        fields = {"verdict": "CONFIRMED", "severity": "must-fix", "pre-existing": "no",
                  "level": "ran", "evidence": "evidence/F01/run.log"}
        fields.update({k.replace("_", "-"): v for k, v in header.items()})
        text = "".join(f"{k}: {v}\n" for k, v in fields.items() if v is not None)
        text += "".join(f"## {title}\nsome text\n" for title in sections)
        (self.root / "verdicts" / f"{name}.md").write_text(text)

    def decide(self, **options):
        return review.decide(str(self.root), **options)

    def test_documented_template_counts_as_confirmed(self):
        """A verdict filled in from verify.md's own template must be accepted."""
        block = re.search(r"```markdown\n(verdict: .*?)```", (SKILL / "references/verify.md").read_text(), re.S)[1]
        filled = []
        for line in block.splitlines():
            name, sep, value = line.partition(": ")
            if sep and "|" in value:
                line = f"{name}: {value.split('|')[0].strip()}"
            elif name == "evidence":
                line = "evidence: evidence/F01/run.log"
            filled.append(line)
        self.entry()
        (self.root / "verdicts/F01.md").write_text("\n".join(filled).replace("pre-existing: yes", "pre-existing: no"))
        report = self.decide()
        self.assertEqual((report["result"], report["blockers"], report["gaps"]), ("Not ready", ["F01"], {}))

    def test_order_of_rules(self):
        self.entry("F01")
        self.verdict("F01")
        self.entry("F02")
        self.verdict("F02", verdict="UNVERIFIABLE")
        self.entry("F03", severity="should-fix")
        self.verdict("F03", severity="should-fix")
        report = self.decide()
        self.assertEqual((report["result"], report["blockers"], report["should"], report["unknown"]),
                         ("Not ready", ["F01"], ["F03"], ["F02"]))
        self.assertEqual(self.decide(ids=["F02", "F03"])["result"], "Needs verification")
        self.assertEqual(self.decide(ids=["F03"])["result"], "Ready after should-fix items")
        self.assertEqual(self.decide(ids=["F03"], blocking=["B1"])["result"], "Needs verification")
        self.assertEqual(self.decide(ids=[])["result"], "Ready to merge")

    def test_items_that_do_not_block(self):
        self.entry()
        for header in ({"pre_existing": "yes"}, {"verdict": "REFUTED"}, {"severity": "nit"}):
            with self.subTest(header):
                self.verdict(**header)
                report = self.decide()
                self.assertEqual((report["result"], report["blockers"], report["unknown"]), ("Ready to merge", [], []))
        self.verdict(level="traced", evidence=None)
        self.assertEqual(self.decide()["blockers"], ["F01"])
        self.verdict(evidence="`evidence/F01/run.log`")
        self.assertEqual(self.decide()["blockers"], ["F01"])

    def test_unverifiable_blocks_by_what_is_at_stake(self):
        for severity, result in (("must-fix", "Needs verification"), (None, "Needs verification"),
                                 ("should-fix", "Ready to merge"), ("nit", "Ready to merge")):
            with self.subTest(severity):
                self.entry(severity=severity)
                self.verdict(verdict="UNVERIFIABLE")
                report = self.decide()
                self.assertEqual((report["result"], report["unknown"]), (result, ["F01"]))

    def test_incomplete_verdict_is_unknown(self):
        self.entry()
        self.assertEqual(self.decide()["gaps"], {"F01": ["missing verdict"]})
        (self.root / "blank").touch()
        outside = tempfile.NamedTemporaryFile(dir=self.root.parent)
        self.addCleanup(outside.close)
        outside.write(b"text")
        outside.flush()
        cases = [({"level": "claimed"}, "level"), ({"evidence": "blank"}, "evidence"),
                 ({"evidence": None}, "evidence"), ({"evidence": "absent"}, "evidence"),
                 ({"level": "reproduced", "evidence": "absent"}, "evidence"),
                 ({"evidence": "../" + Path(outside.name).name}, "evidence"),
                 ({"evidence": str(self.root / "evidence/F01/run.log")}, "evidence"),
                 ({"pre_existing": "maybe"}, "pre-existing"), ({"severity": "huge"}, "severity"),
                 ({"verdict": "LIKELY"}, "verdict"), ({"sections": ("Finding", "Method")}, "Evidence"),
                 ({"verdict": "REFUTED", "sections": ("Finding", "Evidence")}, "Method")]
        for changes, lacks in cases:
            with self.subTest(changes):
                self.verdict(**changes)
                report = self.decide()
                self.assertEqual((report["result"], report["gaps"]), ("Needs verification", {"F01": [lacks]}))

    def test_only_nits_and_suspicions_may_be_skipped(self):
        self.entry("F01", severity="nit", skipped="nit")
        self.entry("F02", severity=None, kind="suspicion", skipped="suspicion")
        self.assertEqual(self.decide()["result"], "Ready to merge")
        self.assertEqual(self.decide()["unknown"], [])
        self.entry("F03", severity="must-fix", skipped="nit")
        report = self.decide()
        self.assertEqual((report["result"], report["unknown"]), ("Needs verification", ["F03"]))

    def test_dropped_entries_do_not_count(self):
        """An entry a review rule covers is moved to dropped/; its verdict file may stay behind."""
        self.entry()
        self.verdict(rule='"do not report this" (AGENTS.md)')
        (self.root / "dropped").mkdir()
        (self.root / "entries/F01.md").rename(self.root / "dropped/F01.md")
        report = self.decide()
        self.assertEqual((report["result"], report["entries"], report["gaps"]), ("Ready to merge", [], {}))

    def test_bad_ids(self):
        self.entry()
        for invalid in (["F01", "F01"], "F01", ["F99"]):
            with self.subTest(invalid), self.assertRaises(ValueError):
                self.decide(ids=invalid)

    def test_command_line(self):
        self.entry()
        self.verdict()
        request = self.root / "request.json"
        request.write_text(json.dumps({"state": str(self.root)}))
        run = subprocess.run([sys.executable, review.__file__, "decide", request, self.root / "out"],
                             check=True, capture_output=True, text=True)
        self.assertIn("Not ready", run.stdout)
        self.assertEqual(json.loads((self.root / "out/result.json").read_text())["blockers"], ["F01"])


if __name__ == "__main__":
    unittest.main()
