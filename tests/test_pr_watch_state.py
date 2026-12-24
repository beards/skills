"""ds-pr-watch must find the state directory ds-code-review tells an agent to use."""

import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRW = ROOT / "skills/ds-pr-watch/scripts/prw"
SETUP = ROOT / "skills/ds-code-review/references/setup.md"
PULL = {
    "url": "https://github.com/a/lib/pull/7", "title": "demo", "state": "OPEN", "isDraft": False,
    "author": {"login": "someone", "__typename": "User"}, "headRefName": "topic", "headRefOid": "h2",
    "baseRefName": "main", "baseRefOid": "b", "mergeable": "MERGEABLE", "reviews": {"nodes": []},
    "comments": {"nodes": []}, "reviewThreads": {"nodes": []},
}


class SharedState(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.clone = self.root / "clone"
        subprocess.run(["git", "init", "-q", self.clone], check=True)
        (self.root / "bin").mkdir()
        gh = self.root / "bin/gh"
        gh.write_text("#!/bin/sh\ncat <<'JSON'\n" + json.dumps(PULL) + "\nJSON\n")
        gh.chmod(0o755)
        watch = self.root / "watch"
        watch.mkdir()
        (watch / "config.json").write_text(json.dumps({
            "me": ["reviewer"], "gh_account_by_owner": {}, "clones": {"a/lib": str(self.clone)},
            "ignore_authors": [], "keep_bots": [], "auto_add_mine": False, "runner": "none",
        }))
        self.env = dict(os.environ, PR_WATCH_DIR=str(watch),
                        PATH=f"{self.root / 'bin'}:{os.environ['PATH']}")

    def prw(self, *args):
        return subprocess.run([PRW, *args], env=self.env, check=True, capture_output=True, text=True).stdout

    def documented_state(self, number):
        """The directory setup.md names for a PR reviewed from inside a clone."""
        text = SETUP.read_text()
        target = re.search(r"\*\*Target id\.\*\* `([^`]+)` for a PR", text)[1].replace("<number>", number)
        path = re.search(r"--git-common-dir\)(/[^`]+)`", text)[1].replace("<target-id>", target)
        return self.clone / ".git" / path.strip("/")

    def test_review_state_is_found(self):
        state = self.documented_state("7")
        state.mkdir(parents=True)
        (state / "state.md").write_text("target: pr-7\n")
        self.assertIn("added as reviewed", self.prw("add", "a/lib#7"))
        self.assertEqual(json.loads(self.prw("news", "a/lib#7"))["code_review_state"], str(state))

    def test_other_pr_is_not_claimed(self):
        state = self.documented_state("70")
        state.mkdir(parents=True)
        (state / "state.md").write_text("target: pr-70\n")
        self.assertIn("added as watch", self.prw("add", "a/lib#7"))
        self.assertEqual(json.loads(self.prw("news", "a/lib#7"))["code_review_state"], "")


if __name__ == "__main__":
    unittest.main()
