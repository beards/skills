import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "skills/ds-code-review/scripts")
)
import review

class Review(unittest.TestCase):
    def test_decision(self):
        blocker = {"id": "F01", "verdict": "CONFIRMED", "severity": "must-fix"}
        unknown = {"id": "F02", "verdict": "UNVERIFIABLE", "severity": "must-fix"}
        open_should = {"id": "F04", "verdict": "UNVERIFIABLE", "severity": "should-fix"}
        minor = {"id": "F03", "verdict": "CONFIRMED", "severity": "should-fix"}
        decision = review.merge_verdict([blocker, blocker, unknown])
        self.assertEqual(decision["result"], "Not ready")
        self.assertEqual(decision["blockers"], ["F01"])
        self.assertEqual(decision["unknown"], ["F02"])
        verdict = lambda *rows, **kw: review.merge_verdict(rows, **kw)["result"]
        self.assertEqual(verdict(minor, unknown), "Needs verification")
        self.assertEqual(verdict(minor, open_should), "Ready after should-fix items")
        self.assertEqual(verdict(dict(unknown, severity=None)), "Needs verification")
        self.assertEqual(verdict(minor), "Ready after should-fix items")
        self.assertEqual(verdict(blocking=["runtime"]), "Needs verification")
        self.assertEqual(verdict(dict(blocker, preexisting=True)), "Ready to merge")

    def test_caller_sets_and_provider(self):
        expected = {
            "app": {"version": "c", "callers": ["A", "B", "C"], "deps": ["lib.default"]}
        }
        row = {
            "version": "c",
            "callers": dict.fromkeys("AAB", "trace"),
            "lenses": {
                k: {"status": "checked", "evidence": "test.log"} for k in review.LENSES
            },
        }

        def gaps(*changed):
            return review.coverage(expected, {"app": row}, changed)["gaps"]

        self.assertEqual(gaps(), {"app": ["caller:C"]})
        row["callers"]["C"] = "trace"
        self.assertFalse(gaps())
        self.assertEqual(gaps("lib.default"), {"app": ["refresh"]})
        row["lenses"]["edge"]["evidence"] = ""
        self.assertEqual(gaps(), {"app": ["edge"]})
        self.assertTrue(review.coverage({}, {})["gaps"])

    @patch("review.subprocess.check_output")
    def test_pages(self, gh):
        threads = b'[{"data":{"repository":{"pullRequest":{"reviewThreads":{"nodes":[],"pageInfo":{"hasNextPage":false}}}}}}]'
        gh.side_effect = [b'{"title":"demo"}', b"[[1],[2]]", b"[[]]", b"[[]]", threads]
        data = review.github("a/lib", 1)
        self.assertEqual(data["pulls/1/comments"], [1, 2])
        self.assertEqual(data["threads"], [])
        gh.side_effect = [b"{}", subprocess.CalledProcessError(1, "gh")]
        with self.assertRaises(subprocess.CalledProcessError):
            review.github("a/lib", 1)

    def test_moving_refs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def git(*args):
                subprocess.run(
                    [
                        "git",
                        "-C",
                        tmp,
                        "-c",
                        "user.name=test",
                        "-c",
                        "user.email=test@example.org",
                        "-c",
                        "commit.gpgsign=false",
                        *args,
                    ],
                    check=True,
                )

            git("init", "-q", "-b", "main")
            git("commit", "-qm", "start", "--allow-empty")
            git("checkout", "-qb", "topic")
            previous = None
            for step in ("main", "verify", "report"):
                (root / "feature").write_text(step + "\n")
                git("add", "feature")
                git("commit", "-qm", step)
                folder = root / step
                folder.mkdir()
                member = review.collect(tmp, "topic", "main", folder)
                self.assertNotEqual(member["head"], previous)
                self.assertIn("+" + step, (folder / "diff").read_text())
                if step != "main":
                    self.assertNotIn("+main", (folder / "diff").read_text())
                expected = {
                    step: {"version": member["head"], "callers": [], "deps": []}
                }
                stale = {step: {"version": previous}}
                gaps = review.coverage(expected, stale)["gaps"]
                self.assertEqual(gaps, {step: ["refresh"]})
                self.assertEqual(review.coverage(expected, stale)["blocking"], [step])
                previous = member["head"]
            self.assertIn("+main", (root / "main/diff").read_text())

    def test_atomic_retry(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            request = root / "input"
            out = root / "step"
            request.write_text("{}")
            command = [sys.executable, review.__file__, "coverage", request, out]

            def execute():
                return subprocess.run(
                    command, check=False, capture_output=True
                ).returncode

            self.assertNotEqual(execute(), 0)
            self.assertFalse(out.exists())
            request.write_text('{"expected":{},"results":{}}')
            self.assertEqual(execute(), 0)
            saved = (out / "result.json").read_bytes()
            self.assertNotEqual(execute(), 0)
            self.assertEqual(saved, (out / "result.json").read_bytes())

    def test_guard_and_blocked_environment(self):
        expected = {
            "checkout": {"version": "v1", "callers": [], "deps": ["auth.guard"]}
        }
        lenses = {
            name: {"status": "checked", "evidence": "trace"} for name in review.LENSES
        }
        actual = {"checkout": {"version": "v1", "lenses": lenses}}
        lenses["drift"] = {
            "status": "not-applicable",
            "reason": "base equals merge-base",
        }
        self.assertFalse(review.coverage(expected, actual)["gaps"])
        self.assertEqual(
            review.coverage(expected, actual, ["auth.guard"])["gaps"],
            {"checkout": ["refresh"]},
        )
        lenses["edge"] = {"status": "blocked", "reason": "runner unavailable"}
        gaps = review.coverage(expected, actual)["gaps"]
        self.assertEqual(gaps, {"checkout": ["edge"]})
        self.assertEqual(review.coverage(expected, actual)["blocking"], [])

    @patch("review.subprocess.check_output")
    def test_incomplete_threads(self, gh):
        partial = b'[{"data":{"repository":{"pullRequest":{"reviewThreads":{"nodes":[],"pageInfo":{"hasNextPage":true}}}}}}]'
        gh.side_effect = [b'{"title":"sample"}', b"[[]]", b"[[]]", b"[[]]", partial]
        with self.assertRaises(ValueError):
            review.github("a/lib", 1)
