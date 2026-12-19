import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/ds-code-review/scripts"))
import review
import navigate


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = self.root / "trace"
        self.path.write_text("base accepts, head drops\n")
        self.record = dict(id="X", verdict="CONFIRMED", severity="must-fix",
                           preexisting=False, impact="missed receipt", level="traced",
                           evidence="trace", counter="no retry", delta="added filter",
                           scenario="local completion")

    def check(self, **overrides):
        result = review.reconcile(["X"], [dict(self.record, **overrides)], self.root)
        return review.decide(result["entries"], list(result["gaps"]))

    def test_proven_and_existing(self):
        self.assertEqual(self.check()["blockers"], ["X"])
        self.assertEqual(self.check(preexisting=True)["result"], "Ready to merge")
        self.assertEqual(self.check(verdict="REFUTED")["result"], "Ready to merge")

    def test_incomplete_evidence(self):
        (self.root / "blank").touch()
        for changes in [dict(level="claimed"), dict(evidence="blank"),
                        dict(counter=" "), dict(delta=None), dict(evidence="absent"),
                        dict(evidence="../trace"), dict(preexisting="no"),
                        dict(verdict="skipped", kind="suspicion", material=True),
                        dict(verdict="REFUTED", counter="")]:
            with self.subTest(**changes):
                self.assertEqual(self.check(**changes)["result"], "Needs verification")

    def test_unresolved_and_confirmed(self):
        result = review.reconcile(["X", "Y"], [self.record], self.root)
        report = review.decide(result["entries"], result["gaps"])
        self.assertEqual(report["unknown"], ["Y"])
        self.assertEqual(report["blockers"], ["X"])
        with self.assertRaises(ValueError):
            review.reconcile(["X"], [self.record, self.record], self.root)
        with self.assertRaises(ValueError):
            review.reconcile([], [self.record], self.root)

    def test_dependencies(self):
        deps = {"provider": ["flag","app"], "lib": ["provider"], "app": ["lib"], "other": []}
        rows = {k: dict(version="v", deps=v, callers=[]) for k,v in deps.items()}
        lenses = {k: dict(status="checked", evidence="trace") for k in review.LENSES}
        results = {k: dict(version="v", lenses=lenses) for k in deps}
        self.assertEqual(set(review.coverage(rows, results, ["flag"])["gaps"]),
                         {"provider","lib","app"})
        rows["app"].update(requirements=["A"], tests=["T"], boundaries=["B"])
        self.assertEqual(review.coverage(rows, results)["gaps"],
                         {"app":["requirements:A","tests:T","boundaries:B"]})
        results["app"].update(requirements={"A":"trace"}, tests={"T":"trace"},
                              boundaries={"B":"trace"})
        self.assertFalse(review.coverage(rows, results)["gaps"])

    def test_evidence_paths(self):
        rows = {"unit": dict(version="v", deps=[], callers=["C"])}
        lenses = {k: dict(status="checked", evidence="trace") for k in review.LENSES}
        actual = {"unit": dict(version="v", lenses=lenses, callers={"C":"trace"})}
        def gaps():
            return review.coverage(rows, actual, evidence_dir=self.root)["gaps"]
        self.assertEqual(gaps(), {})
        for bad in [False, " ", "missing", "../trace", str(self.path), {"blocked": True}]:
            actual["unit"]["callers"]["C"] = bad
            self.assertEqual(gaps(), {"unit":["caller:C"]})
        actual["unit"]["callers"]["C"] = "trace"
        lenses["sweep"]["evidence"] = "absent"
        self.assertEqual(gaps(), {"unit":["sweep"]})

    def test_paging(self):
        src = ["短", "x"*160, "", "tail"]
        self.path.write_text("\n".join(src))
        out = {}
        token = None
        for _ in range(12):
            rows, token = navigate.page(self.path, cursor=token, limit=64)
            self.assertLessEqual(sum(len(x)+1 for x in rows),64)
            for row in rows:
                key, text = row.split(" ",1)
                number = int(key.split("+")[0])
                out[number] = out.get(number, "") + text
            if not token:
                break
        self.assertIsNone(token)
        self.assertEqual(list(out.values()), src)

    def test_changed_file_and_range(self):
        self.path.write_text("x"*200)
        _, cursor = navigate.page(self.path, limit=64)
        with self.assertRaises(ValueError):
            navigate.page(self.path, cursor=cursor, hunks=True)
        self.path.write_text("y"*200)
        with self.assertRaises(ValueError):
            navigate.page(self.path, cursor=cursor)

    def test_ranges_cover_patch(self):
        patch = self.root / "diff"
        patch.write_bytes(b"")
        review.write_ranges(self.root)
        self.assertEqual((self.root / "ranges").read_bytes(), b"")
        patch.write_bytes(b'diff --git a/old b/new\nrename from old\nrename to new\n'
                          b'diff --git "a/a b" "b/a b"\nGIT binary patch\nliteral 2\n')
        review.write_ranges(self.root)
        self.assertEqual((self.root / "ranges").read_bytes(),
                         b'1-3 diff --git a/old b/new\n4-6 diff --git "a/a b" "b/a b"\n')

    def test_bad_inventory(self):
        for invalid in (["X","X"], "X", ["  "], [None]):
            with self.assertRaises(ValueError):
                review.reconcile(invalid, [], self.root)

    def test_hunks(self):
        self.path.write_text("diff --git a/f b/f\n--- a/f\n+++ b/f\n@@ -1 +1 @@ fn\n-text\n+text2\n")
        self.assertEqual(navigate.page(self.path, hunks=True)[0],
                         ["1 diff --git a/f b/f","4 @@ -1 +1 @@ fn"])
        self.assertEqual(navigate.page(self.path, start=5, end=5)[0], ["5 -text"])
