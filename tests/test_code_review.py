import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "skills/ds-code-review/scripts")
)
import review


def repository(root):
    """Start a repository on `main` and return a git function bound to it."""

    def git(*args):
        settings = ("user.name=test", "user.email=test@example.org", "commit.gpgsign=false")
        flags = [part for setting in settings for part in ("-c", setting)]
        subprocess.run(["git", "-C", root, *flags, *args], check=True)

    git("init", "-q", "-b", "main")
    return git


class Review(unittest.TestCase):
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

    def test_which_gaps_block(self):
        self.assertEqual(review.coverage({}, {})["blocking"], ["inventory"])
        expected = {"B1": {"version": "v", "callers": ["C"], "deps": [], "requirements": ["A"],
                           "tests": ["T"], "boundaries": ["R"]}}
        done = {"version": "v", "callers": {"C": "trace"}, "requirements": {"A": "trace"},
                "tests": {"T": "trace"}, "boundaries": {"R": "trace"},
                "lenses": {k: {"status": "checked", "evidence": "trace"} for k in review.LENSES}}
        self.assertEqual(review.coverage(expected, {"B1": done})["blocking"], [])
        for part, blocks in [("callers", True), ("requirements", True), ("tests", False), ("boundaries", False)]:
            with self.subTest(part):
                report = review.coverage(expected, {"B1": dict(done, **{part: {}})})
                self.assertTrue(report["gaps"])
                self.assertEqual(report["blocking"], ["B1"] if blocks else [])
        for lens in review.LENSES:
            with self.subTest(lens):
                lenses = {k: v for k, v in done["lenses"].items() if k != lens}
                report = review.coverage(expected, {"B1": dict(done, lenses=lenses)})
                self.assertEqual(report["gaps"], {"B1": [lens]})
                self.assertEqual(report["blocking"], ["B1"] if lens in ("goal", "regression") else [])
        self.assertEqual(review.coverage(expected, {"B1": dict(done, version="old")})["blocking"], ["B1"])

    def test_moving_refs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            git = repository(root)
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
            command[-1] = out = root / "empty"
            out.mkdir()
            self.assertNotEqual(execute(), 0)
            self.assertEqual(list(out.iterdir()), [])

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

    def test_collected_shards(self):
        """The shards describe the change alone; drift describes the base alone."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()
            git = repository(root)
            (root / "shared").write_text("one\n")
            (root / "old name").write_text("same content\n" * 5)
            git("add", ".")
            git("commit", "-qm", "fork point")
            git("checkout", "-qb", "topic")
            (root / "shared").write_text("topic\n")
            git("mv", "old name", "new name")
            git("commit", "-qam", "topic change")
            git("checkout", "-q", "main")
            (root / "base only").write_text("base\n")
            git("add", ".")
            git("commit", "-qm", "base change")
            for color in ("false", "always"):
                with self.subTest(color=color):
                    git("config", "color.ui", color)
                    out = Path(tmp) / color
                    out.mkdir()
                    refs = review.collect(str(root), "topic", "main", out)
                    self.assertEqual(refs["base"], "main")
                    self.assertEqual(len({refs["head"], refs["sha"], refs["merge"]}), 3)
                    patch = (out / "diff").read_text()
                    self.assertIn("+topic", patch)
                    self.assertNotIn("base only", patch)
                    names = (out / "files").read_bytes().split(b"\0")
                    self.assertEqual(names, [b"R100", b"old name", b"new name", b"M", b"shared", b""])
                    self.assertEqual((out / "commits").read_text().split(" ", 1)[1], "topic change\n")
                    drift = (out / "drift").read_text()
                    self.assertIn("base change", drift)
                    self.assertIn("A\tbase only", drift)
                    self.assertNotIn("topic change", drift)
                    lines = patch.splitlines()
                    spans = [row.split(" ", 1) for row in (out / "ranges").read_text().splitlines()]
                    self.assertEqual(len(spans), 2)
                    for span, header in spans:
                        self.assertEqual(lines[int(span.split("-")[0]) - 1], header)
                    self.assertEqual(int(spans[-1][0].split("-")[1]), len(lines))

    def test_unknown_ref(self):
        with tempfile.TemporaryDirectory() as tmp:
            repository(tmp)("commit", "-qm", "start", "--allow-empty")
            with self.assertRaises(subprocess.CalledProcessError):
                review.collect(tmp, "absent", "main", Path(tmp))

    def test_only_drift_may_not_apply(self):
        expected = {"B1": {"version": "v", "callers": [], "deps": []}}
        skipped = {"status": "not-applicable", "reason": "no base commits"}
        for lens in review.LENSES:
            with self.subTest(lens):
                lenses = {k: {"status": "checked", "evidence": "trace"} for k in review.LENSES}
                lenses[lens] = skipped
                actual = {"B1": {"version": "v", "lenses": lenses}}
                gaps = review.coverage(expected, actual)["gaps"]
                self.assertEqual(gaps, {} if lens == "drift" else {"B1": [lens]})
        lenses = dict(lenses, sweep={"status": "checked", "evidence": "trace"},
                      drift={"status": "not-applicable", "reason": " "})
        self.assertEqual(review.coverage(expected, {"B1": {"version": "v", "lenses": lenses}})["gaps"],
                         {"B1": ["drift"]})


if __name__ == "__main__":
    unittest.main()
