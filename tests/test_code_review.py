import copy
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

OLD = {
    "schema": 2,
    "skill": "v2",
    "goal": "g",
    "sources": {"issue": "1"},
    "comments": "open",
    "members": {
        "a/lib#1": {
            "role": "review",
            "head": "h",
            "base": "main",
            "sha": "b",
            "merge": "m",
        },
        "a/app#2": {
            "role": "review",
            "head": "c",
            "base": "main",
            "sha": "b",
            "merge": "m",
        },
    },
}


class Review(unittest.TestCase):
    def test_refresh(self):
        for field, action in [("head", "delta"), ("sha", "drift"), ("base", "drift")]:
            new = copy.deepcopy(OLD)
            new["members"]["a/lib#1"][field] = "changed"
            self.assertIn("a/lib#1", review.compare(OLD, new)[action])
        self.assertEqual(
            review.compare(OLD, dict(OLD, comments="resolved")), {"match": True}
        )
        self.assertTrue(review.compare(OLD, dict(OLD, goal="new"))["full"])
        self.assertTrue(review.compare({}, OLD)["full"])
        self.assertEqual(review.compare(OLD, OLD), {})

    def test_group(self):
        other = copy.deepcopy(OLD)
        other["members"]["b/app#2"] = other["members"].pop("a/app#2")
        self.assertNotEqual(review.key(OLD), review.key(other))

    def test_decision(self):
        blocker = {
            "id": "F01",
            "match": "prior",
            "carried": True,
            "verdict": "CONFIRMED",
            "severity": "must-fix",
        }
        unknown = {"id": "F02", "verdict": "UNVERIFIABLE", "impact": "must-fix"}
        minor = {"id": "F03", "verdict": "CONFIRMED", "severity": "should-fix"}
        self.assertEqual(
            review.decide([blocker, blocker, unknown], []),
            {
                "result": "Not ready",
                "blockers": ["F01"],
                "unknown": ["F02"],
                "gaps": [],
            },
        )
        self.assertEqual(
            review.decide([minor, unknown], [])["result"], "Needs verification"
        )
        self.assertEqual(
            review.decide([minor], [])["result"], "Ready after should-fix items"
        )
        self.assertEqual(review.decide([], ["runtime"])["result"], "Needs verification")
        self.assertEqual(
            review.decide([dict(blocker, preexisting=True)], [])["result"],
            "Ready to merge",
        )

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
            self.assertEqual(
                review.branch(tmp, "topic"),
                str(root.resolve() / ".git") + ":refs/heads/topic",
            )
            self.assertEqual(
                review.branch(tmp, "topic", "a/lib"), "a/lib:refs/heads/topic"
            )
            old = copy.deepcopy(OLD)
            for step in ("main", "verify", "report"):
                (root / "feature").write_text(step + "\n")
                git("add", "feature")
                git("commit", "-qm", step)
                folder = root / step
                folder.mkdir()
                member = review.collect(tmp, "topic", "main", folder)
                new = copy.deepcopy(old)
                new["members"]["a/lib#1"].update(member)
                self.assertIn("delta", review.compare(old, new))
                self.assertIn("+" + step, (folder / "diff").read_text())
                if step != "main":
                    self.assertNotIn("+main", (folder / "diff").read_text())
                previous = old["members"]["a/lib#1"]["head"]
                expected = {
                    step: {"version": member["head"], "callers": [], "deps": []}
                }
                stale = {step: {"version": previous}}
                gaps = review.coverage(expected, stale)["gaps"]
                self.assertEqual(gaps, {step: ["refresh"]})
                self.assertEqual(
                    review.decide([], list(gaps))["result"], "Needs verification"
                )
                old = new
            self.assertIn("+main", (root / "main/diff").read_text())

    def test_depth(self):
        cases = [
            ("one-line signature", {"risks": ["public contract"]}, "deep"),
            ("large formatting change", {"scope": "local"}, "quick"),
            ("feature", {"scope": "feature"}, "standard"),
            ("unknown impact", {}, "deep"),
            ("new concern", {"scope": "local", "material": True}, "standard"),
        ]
        for case, inputs, expected in cases:
            with self.subTest(case):
                plan = review.depth(**inputs)
                self.assertEqual(plan["mode"], expected)
                self.assertEqual(plan["sweep"], "self-check")
                self.assertIsNone(plan["suggest"])
        explicit = [
            ("quick", {"risks": ["migration"]}, "deep"),
            ("quick", {"scope": "local", "material": True}, "standard"),
            ("quick", {"scope": "local"}, None),
            ("standard", {}, "deep"),
            ("standard", {"scope": "local"}, None),
            ("deep", {"scope": "local"}, None),
        ]
        for requested, inputs, suggest in explicit:
            with self.subTest(requested=requested, **inputs):
                plan = review.depth(requested=requested, **inputs)
                self.assertEqual(plan["mode"], requested)
                self.assertEqual(plan["suggest"], suggest)
        self.assertEqual(
            review.depth(agents=True, scope="feature")["sweep"], "independent"
        )
        with self.assertRaises(ValueError):
            review.depth(requested=["quick", "deep"])

    def test_atomic_retry(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            request = root / "input"
            out = root / "step"
            request.write_text("{}")
            command = [sys.executable, review.__file__, "compare", request, out]

            def execute():
                return subprocess.run(
                    command, check=False, capture_output=True
                ).returncode

            self.assertNotEqual(execute(), 0)
            self.assertFalse(out.exists())
            request.write_text('{"old":{},"new":{}}')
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
        self.assertEqual(review.decide([], list(gaps))["result"], "Needs verification")

    @patch("review.subprocess.check_output")
    def test_incomplete_threads(self, gh):
        partial = b'[{"data":{"repository":{"pullRequest":{"reviewThreads":{"nodes":[],"pageInfo":{"hasNextPage":true}}}}}}]'
        gh.side_effect = [b'{"title":"sample"}', b"[[]]", b"[[]]", b"[[]]", partial]
        with self.assertRaises(ValueError):
            review.github("a/lib", 1)
