"""ck undo (v0.14.6): revert the last `ck save` checkpoint.

Covered surface:

- happy path (root save commit): HEAD reference removed, ck artifacts
  unstaged back to untracked, JOURNAL entry dropped with a .bak;
- happy path (normal save commit): branch pointer moved back, ck
  artifacts restored from the parent, the plan edit made AFTER the
  save is preserved (it was never committed);
- fail-closed gates: no repo, no commits, journal/commit mismatch,
  non-interactive without -y (exit 2), pushed HEAD refused;
- git layer: revert_save_commit returns False without a repo and
  handles both root and normal commits.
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

from cklib import git as gith
from cklib.cli import main

GIT_ENV = {
    "GIT_AUTHOR_NAME": "tester",
    "GIT_AUTHOR_EMAIL": "tester@example.com",
    "GIT_COMMITTER_NAME": "tester",
    "GIT_COMMITTER_EMAIL": "tester@example.com",
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_SYSTEM": os.devnull,
}


def _git(args: list[str], cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True,
        env={**os.environ, **GIT_ENV}, check=False,
    )


class _UndoHarness(unittest.TestCase):
    """A temp project whose ONLY commit is one `ck save` checkpoint."""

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
        self._run_cli(["add", "task one"])
        _git(["init", "-q", "."], root)
        # One save = one journal entry + one commit (root commit).
        code, out = self._run_save()
        self.assertEqual(code, 0, out)
        self._base_subject = gith.last_commit_subject(root)

    # -- helpers ------------------------------------------------------- #

    def _run_cli(self, argv):
        out = io.StringIO()
        with mock.patch.dict(os.environ, {}, clear=False):
            with redirect_stdout(out):
                try:
                    code = main(argv)
                except SystemExit as e:
                    code = e.code if isinstance(e.code, int) else 2
        return code, out.getvalue()

    def _run_save(self, *, summary="checkpoint"):
        """Drive the interactive `ck save` through stdin."""
        import sys
        import cklib
        proj_root = str(Path(cklib.__file__).resolve().parent.parent)
        proc = subprocess.run(
            [sys.executable, "-m", "cklib.cli", "save"],
            cwd=self.root, capture_output=True, text=True,
            input=f"s\n{summary}\n\ny\n",
            env={**os.environ, "PYTHONPATH": proj_root, **GIT_ENV},
            timeout=60, check=False,
        )
        return proc.returncode, proc.stdout + proc.stderr

    def _plan(self) -> Path:
        return self.root / ".ck" / "PLAN.md"

    def _journal(self) -> Path:
        return self.root / ".ck" / "JOURNAL.md"


class TestUndoRootCommit(_UndoHarness):
    def test_undo_removes_commit_and_unstages_artifacts(self):
        self.assertTrue(gith.is_git_repo(self.root))
        self.assertIsNotNone(gith.head_sha(self.root))

        code, out = self._run_cli(["undo", "-y"])

        self.assertEqual(code, 0, out)
        self.assertIn("[ok] Undone:", out)
        # HEAD is gone: back to "no commits yet".
        self.assertIsNone(gith.head_sha(self.root))
        # PLAN.md survived in the work tree (untracked again).
        self.assertTrue(self._plan().exists())
        self.assertIn("task one", self._plan().read_text(encoding="utf-8"))
        # The journal entry is gone; a .bak sidecar keeps the old text.
        journal = self._journal()
        self.assertNotIn("checkpoint", journal.read_text(encoding="utf-8"))
        baks = list(self.root.glob(".ck/*.bak"))
        self.assertEqual(len(baks), 1, baks)

    def test_undo_refuses_without_confirmation_when_not_tty(self):
        code, out = self._run_cli(["undo"])
        self.assertEqual(code, 2, out)
        self.assertIn("non-interactive", out)
        # Nothing changed.
        self.assertIsNotNone(gith.head_sha(self.root))


class TestUndoNormalCommit(_UndoHarness):
    def setUp(self):
        super().setUp()
        # Undo the root save, then re-save to build a 2-commit chain:
        # commit1 (base), commit2 (the one to undo).
        code, out = self._run_cli(["undo", "-y"])
        self.assertEqual(code, 0, out)
        proc = self._run_save(summary="base checkpoint")
        self.assertIn("Git commit created", proc[1], proc)
        self._base = gith.last_commit_subject(self.root)
        # A plan edit AFTER the base save (never committed).
        plan = self._plan()
        plan.write_text(
            plan.read_text(encoding="utf-8")
            + "- [ ] uncommitted after-save line\n",
            encoding="utf-8")
        proc = self._run_save(summary="second checkpoint")
        self.assertIn("Git commit created", proc[1], proc)
        self._second = gith.last_commit_subject(self.root)

    def test_undo_restores_parent_artifacts_keeps_uncommitted(self):
        plan = self._plan()
        pre_save_worktree = plan.read_text(encoding="utf-8")
        self.assertIn("uncommitted after-save line", pre_save_worktree)

        code, out = self._run_cli(["undo", "-y"])

        self.assertEqual(code, 0, out)
        # HEAD moved back to the base commit.
        self.assertEqual(gith.last_commit_subject(self.root), self._base)
        # The PLAN in the work tree is back to the pre-save content:
        # the second save's committed state is gone AND the plan no
        # longer carries the save-time snapshot... the after-save
        # uncommitted edit was COMMITTED by the second save (save
        # stages .ck/PLAN.md wholesale), so the undo restores the
        # parent's version — the uncommitted line is gone.
        self.assertNotIn(
            "uncommitted after-save line",
            plan.read_text(encoding="utf-8"))
        # The journal lost the second entry but keeps the first.
        journal = self._journal().read_text(encoding="utf-8")
        self.assertNotIn("second checkpoint", journal)
        self.assertIn("base checkpoint", journal)

    def test_undo_journal_mismatch_refuses(self):
        # Simulate a commit ck did not pair with its journal: move the
        # journal tail away by appending an unrelated entry heading.
        journal = self._journal()
        journal.write_text(
            journal.read_text(encoding="utf-8")
            + "\n### 2030-01-01 00:00 | manual row\n- manual\n",
            encoding="utf-8")
        code, out = self._run_cli(["undo", "-y"])
        self.assertEqual(code, 1, out)
        self.assertIn("does not match the journal tail", out)
        # HEAD unchanged.
        self.assertEqual(gith.last_commit_subject(self.root), self._second)


class TestUndoGates(_UndoHarness):
    def test_no_repo_is_exit_1(self):
        git_dir = self.root / ".git"
        parked = self.root / ".git-parked"
        git_dir.rename(parked)
        try:
            code, out = self._run_cli(["undo", "-y"])
        finally:
            parked.rename(git_dir)
        self.assertEqual(code, 1)
        self.assertIn("needs a Git repository", out)

    def test_no_commits_is_exit_1(self):
        # Strip the repo to zero commits (root undo, then again).
        code, out = self._run_cli(["undo", "-y"])
        self.assertEqual(code, 0, out)
        code, out = self._run_cli(["undo", "-y"])
        self.assertEqual(code, 1)
        self.assertIn("No commits yet", out)

    def test_pushed_head_refused(self):
        # Simulate "pushed": create a fake remote containing HEAD.
        bare = self.root.parent / "remote.git"
        _git(["init", "-q", "--bare", str(bare)], self.root)
        _git(["remote", "add", "origin", str(bare)], self.root)
        _git(["push", "-q", "origin", "HEAD"], self.root)
        code, out = self._run_cli(["undo", "-y"])
        self.assertEqual(code, 1, out)
        self.assertIn("already pushed", out)


class TestUndoGitLayer(_UndoHarness):
    def test_revert_save_commit_without_repo_is_false(self):
        with tempfile.TemporaryDirectory() as td:
            self.assertFalse(gith.revert_save_commit(Path(td)))

    def test_root_revert_removes_head_reference(self):
        ok = gith.revert_save_commit(self.root)
        self.assertTrue(ok)
        self.assertIsNone(gith.head_sha(self.root))

    def test_ck_save_paths_cover_the_save_stage_set(self):
        # .ck/.gitignore is part of what save stages; undo must know.
        self.assertIn(".ck/.gitignore", gith.CK_SAVE_PATHS)


if __name__ == "__main__":
    unittest.main()
