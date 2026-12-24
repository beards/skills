"""Collecting a PR's comments, against a stand-in for gh that pages the way GitHub does."""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/ds-code-review/scripts"))
import review

# Without --paginate only the first page comes back; without --slurp the pages are not one JSON list.
GH = """#!{python}
import json, os, sys
args = sys.argv[1:]
data = json.load(open(os.environ["FAKE_GH"]))
if args[0] == "pr":
    print(json.dumps(data["metadata"]))
    sys.exit()
name = "graphql" if "graphql" in args else args[-1]
if name not in data:
    sys.exit("404 " + name)
pages = data[name] if "--paginate" in args else data[name][:1]
print(json.dumps(pages) if "--slurp" in args else "".join(json.dumps(page) for page in pages))
"""


def threads(ids, more=False, **extra):
    connection = {"nodes": [{"id": i, "isResolved": False} for i in ids], "pageInfo": {"hasNextPage": more}}
    return dict({"data": {"repository": {"pullRequest": {"reviewThreads": connection}}}}, **extra)


class GitHub(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        (root / "gh").write_text(GH.replace("{python}", sys.executable))
        (root / "gh").chmod(0o755)
        self.file = root / "data.json"
        env = {"PATH": f"{root}{os.pathsep}{os.environ['PATH']}", "FAKE_GH": str(self.file)}
        mocked = patch.dict(os.environ, env)
        mocked.start()
        self.addCleanup(mocked.stop)
        self.data = {
            "metadata": {"title": "demo"},
            "repos/a/lib/pulls/1/comments": [["inline 1"], ["inline 2"]],
            "repos/a/lib/pulls/1/reviews": [["review 1"], ["review 2"]],
            "repos/a/lib/issues/1/comments": [["talk 1"], ["talk 2"]],
            "graphql": [threads(["T1"], more=True), threads(["T2"])],
        }

    def collect(self):
        self.file.write_text(json.dumps(self.data))
        return review.github("a/lib", 1)

    def test_every_page_of_every_source(self):
        data = self.collect()
        self.assertEqual(data["metadata"], {"title": "demo"})
        self.assertEqual(data["pulls/1/comments"], ["inline 1", "inline 2"])
        self.assertEqual(data["pulls/1/reviews"], ["review 1", "review 2"])
        self.assertEqual(data["issues/1/comments"], ["talk 1", "talk 2"])
        self.assertEqual([t["id"] for t in data["threads"]], ["T1", "T2"])

    def test_no_comments_is_not_an_error(self):
        for source in list(self.data)[1:4]:
            self.data[source] = [[]]
        self.data["graphql"] = [threads([])]
        data = self.collect()
        self.assertEqual((data["issues/1/comments"], data["threads"]), ([], []))

    def test_incomplete_answers_fail(self):
        broken = {
            "graphql": [[threads(["T1"], more=True)], [threads(["T1"], errors=[{"message": "limit"}])], []],
            "repos/a/lib/pulls/1/comments": [[], [{"message": "Not Found"}]],
        }
        for source, answers in broken.items():
            for answer in answers:
                with self.subTest(source=source, answer=answer):
                    good = self.data[source]
                    self.data[source] = answer
                    with self.assertRaises(ValueError):
                        self.collect()
                    self.data[source] = good

    def test_failed_call_is_not_empty(self):
        del self.data["repos/a/lib/issues/1/comments"]
        with self.assertRaises(Exception):
            self.collect()


if __name__ == "__main__":
    unittest.main()
