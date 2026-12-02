"""ck diff (v0.14.5): plan changes since the last save commit.

Covered surface:

- ``ck diff`` prints ``git diff HEAD`` restricted to the Context
  Keeper artifacts and a clean "No changes" line when everything
  matches HEAD;
- ``ck diff --stat`` prints the compact summary;
- exit codes: 0 on clean/diff, 1 outside a Git repository;
- unrelated project files (not ck artifacts) never leak into the
  output;
- both dispatch styles (argparse and legacy) share one path.
"""

from __future__ import annotations

import io
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from cklib import config as ckconfig
from cklib import git as gith
from cklib.cli import main


def _git(args: list[str], cwd: Path) -> None:
    subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True,
        env={**os.environ,
             "GIT_AUTHOR_NAME": "tester",
             "GIT_AUTHOR_EMAIL": "tester@example.com",
             "GIT_COMMITTER_NAME": "tester",
             "GIT_COMMITTER_EMAIL": "tester@example.com",
             "GIT_CONFIG_GLOBAL": os.devnull,
             "GIT_CONFIG_SYSTEM": os.devnull},
    )


class _DiffHarness(unittest.TestCase):
    """A temp project with an initialized ck plan and a Git repo."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        root = Path(self._tmp.name) / "proj"
        root.mkdir()
        self.root = root
        self._orig_cwd = os.getcwd()
        os.chdir(root)
        self.addCleanup(os.chdir, self._orig_cwd)

        code, out = self._run_cli(["init"])
        self.assertEqual(code, 0, out)
        _git(["init", "-q", "."], root)
        _git(["add", ".ck/PLAN.md"], root)
        _git(["commit", "-qm", "save checkpoint"], root)

    def _run_cli(self, argv):
        out = io.StringIO()
        with mock.patch.dict(os.environ, {}, clear=False):
            with redirect_stdout(out):
                try:
                    code = main(argv)
                except SystemExit as e:
                    code = e.code if isinstance(e.code, int) else 2
        return code, out.getvalue()

    def _plan(self) -> Path:
        return self.root / ".ck" / "PLAN.md"


class TestDiffClean(_DiffHarness):
    def test_clean_repo_reports_no_changes(self):
        code, out = self._run_cli(["diff"])
        self.assertEqual(code, 0)
        self.assertIn("No changes since the last save commit", out)

    def test_stat_clean_reports_no_changes(self):
        code, out = self._run_cli(["diff", "--stat"])
        self.assertEqual(code, 0)
        self.assertIn("No changes since the last save commit", out)


class TestDiffShowsChanges(_DiffHarness):
    def test_plan_edit_shows_in_diff(self):
        plan = self._plan()
        plan.write_text(
            "## Current Sprint\n- [ ] freshly added line\n",
            encoding="utf-8")
        code, out = self._run_cli(["diff"])
        self.assertEqual(code, 0)
        self.assertIn("diff --git", out)
        self.assertIn(".ck/PLAN.md", out)
        self.assertIn("+ freshly added line" if False else "+- [ ] freshly added line", out)

    def test_stat_shows_summary_line(self):
        plan = self._plan()
        plan.write_text(
            "## Current Sprint\n- [ ] another line\n",
            encoding="utf-8")
        code, out = self._run_cli(["diff", "--stat"])
        self.assertEqual(code, 0)
        self.assertIn(".ck/PLAN.md", out)
        self.assertIn("|", out)

    def test_unrelated_files_do_not_leak(self):
        (self.root / "unrelated.txt").write_text(
            "secret-ish project work\n", encoding="utf-8")
        _git(["add", "unrelated.txt"], self.root)
        code, out = self._run_cli(["diff"])
        self.assertEqual(code, 0)
        self.assertIn("No changes since the last save commit", out)
        self.assertNotIn("unrelated.txt", out)

    def test_journal_change_shows_in_diff(self):
        journal = self.root / ".ck" / "JOURNAL.md"
        # JOURNAL.md is lazy (created by the first `ck save`); after
        # that first save it is TRACKED, so simulate the post-save
        # state by staging it: `git diff HEAD` never lists untracked
        # files.
        journal.write_text("### 2026-11-30\n", encoding="utf-8")
        _git(["add", ".ck/JOURNAL.md"], self.root)
        code, out = self._run_cli(["diff"])
        self.assertEqual(code, 0)
        self.assertIn(".ck/JOURNAL.md", out)


class TestDiffErrors(_DiffHarness):
    def test_no_git_repo_is_exit_1(self):
        import shutil
        # Move .git away: same project, no repository anymore.
        git_dir = self.root / ".git"
        parking = self.root / ".git-parked"
        git_dir.rename(parking)
        self.addCleanup(git_dir.rename, parking)  # restore for cleanup
        try:
            code, out = self._run_cli(["diff"])
        finally:
            parking.rename(git_dir)
        self.assertEqual(code, 1)
        self.assertIn("ERROR:", out)

    def test_no_flag_pollution(self):
        code, out = self._run_cli(["diff", "--bogus"])
        self.assertEqual(code, 2)


class TestDiffGitLayer(unittest.TestCase):
    def test_diff_ck_paths_are_ck_artifacts(self):
        for path in gith.CK_DIFF_PATHS:
            self.assertTrue(path.startswith(".ck/") or
                            path in ("PLAN.md", "ROADMAP.md"), path)

    def test_diff_ck_runs_without_repo_cleanly(self):
        with tempfile.TemporaryDirectory() as td:
            result = gith.diff_ck(Path(td))
            self.assertNotEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
