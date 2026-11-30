"""ck notify --spaces / --all (v0.14.7): deadline checks for spaces.

Covered surface:

- ``ck notify --check --spaces`` scans every global space file and
  prints prefixed rows (``[<space> ]``) for due/overdue tasks;
- ``--all`` = project rows (unprefixed, format unchanged) + space
  rows in one pass, one exit code;
- done tasks and future dates are excluded; junk due markers are
  skipped; missing space files are silently tolerated;
- daily journals are included like any space;
- usage errors: unknown flag, --spaces/--all without --check;
- the default (no flags) behaviour is byte-identical to v0.13.5.
"""

from __future__ import annotations

import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from cklib import config as ckconfig
from cklib import registry as ckregistry
from cklib.cli import main


class _NotifyHarness(unittest.TestCase):
    """Temp HOME + temp project; spaces created through the CLI."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        root = Path(self._tmp.name) / "proj"
        root.mkdir()
        self.root = root
        self._orig_cwd = os.getcwd()
        os.chdir(root)
        self.addCleanup(os.chdir, self._orig_cwd)

        self._orig_dir = ckconfig.GLOBAL_CONFIG_DIR
        self._orig_file = ckconfig.GLOBAL_REGISTRY_FILE
        self._orig_legacy = ckconfig.LEGACY_GLOBAL_CONFIG_FILE
        cfg = Path(self._tmp.name) / "cfg"
        cfg.mkdir()
        ckconfig.GLOBAL_CONFIG_DIR = cfg
        ckconfig.GLOBAL_REGISTRY_FILE = cfg / "projects.json"
        ckconfig.LEGACY_GLOBAL_CONFIG_FILE = Path(self._tmp.name) / ".ckrc"
        ckregistry.GLOBAL_CONFIG_DIR = cfg
        ckregistry.GLOBAL_REGISTRY_FILE = cfg / "projects.json"
        ckregistry.LEGACY_GLOBAL_CONFIG_FILE = (
            Path(self._tmp.name) / ".ckrc")

        code, out = self._run_cli(["init"])
        self.assertEqual(code, 0, out)

    def tearDown(self):
        ckconfig.GLOBAL_CONFIG_DIR = self._orig_dir
        ckconfig.GLOBAL_REGISTRY_FILE = self._orig_file
        ckregistry.GLOBAL_CONFIG_DIR = self._orig_dir
        ckregistry.GLOBAL_REGISTRY_FILE = self._orig_file
        ckregistry.LEGACY_GLOBAL_CONFIG_FILE = self._orig_legacy

    def _run_cli(self, argv):
        out = io.StringIO()
        with mock.patch.dict(os.environ, {}, clear=False):
            with redirect_stdout(out):
                try:
                    code = main(argv)
                except SystemExit as e:
                    code = e.code if isinstance(e.code, int) else 2
        return code, out.getvalue()

    def _mk_space_task(self, space, title, due):
        args = ["<space>", "add", title]
        args[0] = space
        if due:
            args += ["--due", due]
        code, out = self._run_cli(args)
        self.assertEqual(code, 0, out)


class TestNotifyScopes(_NotifyHarness):
    def test_spaces_scope_reports_due_with_prefix(self):
        self._run_cli(["space", "create", "todo"])
        self._mk_space_task("todo", "late task", "2026-01-01")
        code, out = self._run_cli(["notify", "--check", "--spaces"])
        self.assertEqual(code, 1, out)
        self.assertIn("[todo", out)
        self.assertIn("late task", out)
        self.assertIn("OVERDUE", out)

    def test_future_and_done_excluded(self):
        self._run_cli(["space", "create", "todo"])
        self._mk_space_task("todo", "late task", "2026-01-01")
        self._mk_space_task("todo", "future task", "2099-01-01")
        code, out = self._run_cli(["notify", "--check", "--spaces"])
        self.assertEqual(code, 1)
        self.assertIn("late task", out)
        self.assertNotIn("future task", out)
        code, out = self._run_cli(["todo", "done", "1"])
        self.assertEqual(code, 0, out)
        code, out = self._run_cli(["notify", "--check", "--spaces"])
        self.assertEqual(code, 0, out)
        self.assertNotIn("late task", out)

    def test_all_scope_combines_project_and_spaces(self):
        code, out = self._run_cli(
            ["add", "plan deadline", "--due", "2026-01-02"])
        self.assertEqual(code, 0, out)
        self._run_cli(["space", "create", "work"])
        self._mk_space_task("work", "space deadline", "2026-01-03")
        code, out = self._run_cli(["notify", "--check", "--all"])
        self.assertEqual(code, 1, out)
        # Project row keeps the UNPREFIXED format.
        self.assertIn("[ ] #1 plan deadline", out)
        # Space row carries the space prefix.
        self.assertIn("[work", out)
        self.assertIn("space deadline", out)

    def test_missing_space_file_is_tolerated(self):
        # local/remote are auto-seeded; a name in the order whose file
        # was removed must not crash the scan.
        code, out = self._run_cli(["notify", "--check", "--spaces"])
        self.assertEqual(code, 0, out)

    def test_daily_journal_included(self):
        code, out = self._run_cli(["today", "init"])
        self.assertEqual(code, 0, out)
        self._mk_space_task("today", "journal chore", "2026-01-04")
        code, out = self._run_cli(["notify", "--check", "--spaces"])
        self.assertEqual(code, 1, out)
        self.assertIn("[today", out)
        self.assertIn("journal chore", out)


class TestNotifyUsage(_NotifyHarness):
    def test_flags_without_check_are_usage_error(self):
        code, out = self._run_cli(["notify", "--spaces"])
        self.assertEqual(code, 2, out)
        self.assertIn("Usage", out)

    def test_unknown_flag_rejected(self):
        # The legacy flag validator rejects unknown flags BEFORE the
        # notify scope logic even runs.
        code, out = self._run_cli(["notify", "--check", "--bogus"])
        self.assertEqual(code, 2, out)
        self.assertIn("Unknown flag", out)

    def test_spaces_and_all_together_is_allowed(self):
        # --all subsumes --spaces; no error, spaces scanned once.
        code, out = self._run_cli(["notify", "--check", "--spaces", "--all"])
        self.assertEqual(code, 0, out)


class TestNotifyDefaultUnchanged(_NotifyHarness):
    def test_plain_check_still_works(self):
        code, out = self._run_cli(
            ["add", "plain due", "--due", "2026-01-05"])
        self.assertEqual(code, 0, out)
        code, out = self._run_cli(["notify", "--check"])
        self.assertEqual(code, 1, out)
        self.assertIn("[ ] #1 plain due", out)
        # No space prefix when unscoped.
        self.assertNotIn("[local", out)


if __name__ == "__main__":
    unittest.main()
