"""Cross-project / space links (v0.15.0).

Covered surface:

- ``ck link add <space|project>`` persists targets in the project's
  ``.ck/links.json``; project links are bidirectional (the target gets
  the reciprocal entry), spaces need no file of their own;
- ``ck link`` / ``ck link list`` renders the linked targets and flags
  missing ones; ``ck link rm`` removes a link (idempotent);
- validation: unknown targets, self-links and uninitialized projects
  are refused with clean ``ERROR:`` lines and exit code 2, never a
  partial write;
- ``ck add --share`` mirrors the new task into every linked target and
  skips exact-title duplicates;
- ``ck done <spec> --share`` cascades exact-title completions into the
  linked targets (project rows graduate into HISTORY.md, space rows
  keep the in-file ``[x]`` ledger);
- the legacy ``.ck/links.json`` ``{}`` scaffold is read as "no links".
"""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from cklib import config as ckconfig
from cklib import links as linklib
from cklib import registry as ckregistry
from cklib import spaces
from cklib.cli import main
from cklib.models import TaskStatus


class _LinksHarness(unittest.TestCase):
    """Temp global config + ONE initialized project (``alpha``)."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.root = self.tmp / "alpha"
        self.root.mkdir()
        self._orig_cwd = os.getcwd()
        os.chdir(self.root)
        self.addCleanup(os.chdir, self._orig_cwd)

        self._orig_dir = ckconfig.GLOBAL_CONFIG_DIR
        self._orig_file = ckconfig.GLOBAL_REGISTRY_FILE
        self._orig_legacy = ckconfig.LEGACY_GLOBAL_CONFIG_FILE
        cfg = self.tmp / "cfg"
        cfg.mkdir()
        ckconfig.GLOBAL_CONFIG_DIR = cfg
        ckconfig.GLOBAL_REGISTRY_FILE = cfg / "projects.json"
        ckconfig.LEGACY_GLOBAL_CONFIG_FILE = self.tmp / ".ckrc"
        ckregistry.GLOBAL_CONFIG_DIR = cfg
        ckregistry.GLOBAL_REGISTRY_FILE = cfg / "projects.json"
        ckregistry.LEGACY_GLOBAL_CONFIG_FILE = self.tmp / ".ckrc"
        os.environ["CK_CONFIG_DIR"] = str(cfg)

        code, out = self._run_cli(["init", "--register"])
        self.assertEqual(code, 0, out)

    def tearDown(self):
        ckconfig.GLOBAL_CONFIG_DIR = self._orig_dir
        ckconfig.GLOBAL_REGISTRY_FILE = self._orig_file
        ckregistry.GLOBAL_CONFIG_DIR = self._orig_dir
        ckregistry.GLOBAL_REGISTRY_FILE = self._orig_file
        ckregistry.LEGACY_GLOBAL_CONFIG_FILE = self._orig_legacy
        os.environ.pop("CK_CONFIG_DIR", None)

    # -- helpers ---------------------------------------------------- #

    def _run_cli(self, argv):
        out = io.StringIO()
        with mock.patch.dict(os.environ, {}, clear=False):
            with redirect_stdout(out):
                try:
                    code = main(list(argv))
                except SystemExit as e:
                    code = e.code if isinstance(e.code, int) else 2
        return code, out.getvalue()

    def _make_project(self, name: str) -> Path:
        root = self.tmp / name
        root.mkdir()
        old = os.getcwd()
        os.chdir(root)
        try:
            code, out = self._run_cli(["init", "--register"])
        finally:
            os.chdir(old)
        self.assertEqual(code, 0, out)
        return root

    def _links(self) -> list:
        return linklib.load_links(self.root)

    def _specs(self) -> list:
        return [t.spec for t in self._links()]


class TestLinkStorage(_LinksHarness):
    def test_fresh_project_links_file_is_empty_scaffold(self):
        raw = json.loads(
            (self.root / ".ck" / "links.json").read_text(encoding="utf-8"))
        self.assertEqual(raw, {})
        code, out = self._run_cli(["link"])
        self.assertEqual(code, 0, out)
        self.assertIn("No linked targets", out)

    def test_legacy_empty_dict_loads_as_no_links(self):
        self.assertEqual(self._links(), [])

    def test_add_space_link(self):
        code, out = self._run_cli(["link", "add", "remote"])
        self.assertEqual(code, 0, out)
        self.assertIn("space:remote", out)
        self.assertEqual(self._specs(), ["space:remote"])

        # Idempotent second add.
        code, out = self._run_cli(["link", "add", "remote"])
        self.assertEqual(code, 0, out)
        self.assertIn("Already linked", out)
        self.assertEqual(self._specs(), ["space:remote"])

    def test_list_marks_and_rm(self):
        self._run_cli(["link", "add", "remote"])
        code, out = self._run_cli(["link", "list"])
        self.assertEqual(code, 0, out)
        self.assertIn("LINKED TARGETS", out)
        self.assertIn("remote", out)

        code, out = self._run_cli(["link", "rm", "remote"])
        self.assertEqual(code, 0, out)
        self.assertIn("Unlinked", out)
        self.assertEqual(self._specs(), [])

        code, out = self._run_cli(["link", "rm", "remote"])
        self.assertEqual(code, 0, out)
        self.assertIn("Not linked", out)

    def test_unknown_target_is_refused_without_a_write(self):
        code, out = self._run_cli(["link", "add", "does-not-exist"])
        self.assertEqual(code, 2, out)
        self.assertIn("ERROR", out)
        self.assertEqual(self._specs(), [])

    def test_self_link_is_refused(self):
        code, out = self._run_cli(["link", "add", "alpha"])
        # ``alpha`` is not registered, so it is an unknown target — the
        # same clean refusal either way, and nothing is written.
        self.assertEqual(code, 2, out)
        self.assertEqual(self._specs(), [])

    def test_all_operands_are_validated_before_any_write(self):
        code, out = self._run_cli(
            ["link", "add", "remote", "does-not-exist"])
        self.assertEqual(code, 2, out)
        self.assertEqual(self._specs(), [])


class TestProjectLinks(_LinksHarness):
    def test_project_link_is_bidirectional(self):
        beta = self._make_project("beta")

        code, out = self._run_cli(["link", "add", "beta"])
        self.assertEqual(code, 0, out)
        self.assertEqual(self._specs(), ["project:beta"])

        reverse = linklib.load_links(beta)
        self.assertEqual([t.spec for t in reverse], ["project:alpha"])

        # Removing the forward link removes the reciprocal entry too.
        code, out = self._run_cli(["link", "rm", "beta"])
        self.assertEqual(code, 0, out)
        self.assertEqual(linklib.load_links(beta), [])

    def test_uninitialized_project_is_refused(self):
        ckroot = self.tmp / "gamma"
        ckroot.mkdir()
        code, _ = self._run_cli(
            ["register", "--path", str(ckroot), "--name", "gamma"])
        self.assertEqual(code, 0)
        code, out = self._run_cli(["link", "add", "gamma"])
        self.assertEqual(code, 2, out)
        self.assertIn("no .ck/", out)
        self.assertEqual(self._specs(), [])


class TestSharedTasks(_LinksHarness):
    def test_add_share_mirrors_into_space(self):
        self._run_cli(["link", "add", "remote"])
        code, out = self._run_cli(
            ["add", "Rotate the backup keys", "--share"])
        self.assertEqual(code, 0, out)
        self.assertIn("Shared -> space:remote", out)

        tasks = spaces.SpaceManager("remote").load().tasks
        self.assertEqual([t.title for t in tasks], ["Rotate the backup keys"])

        # A second shared add with the same title is skipped.
        code, out = self._run_cli(
            ["add", "Rotate the backup keys", "--share"])
        self.assertEqual(code, 0, out)
        self.assertIn("Already in sync", out)
        tasks = spaces.SpaceManager("remote").load().tasks
        self.assertEqual(len(tasks), 1)

    def test_add_share_mirrors_into_linked_project(self):
        beta = self._make_project("beta")
        self._run_cli(["link", "add", "beta"])
        code, out = self._run_cli(["add", "Patch the shared library", "--share"])
        self.assertEqual(code, 0, out)
        self.assertIn("Shared -> project:beta", out)

        code, listing = self._run_cli(["list", "beta"])
        self.assertEqual(code, 0, listing)
        self.assertIn("Patch the shared library", listing)
        self.assertEqual(len(linklib.load_links(beta)), 1)

    def test_done_share_cascades_into_space(self):
        self._run_cli(["link", "add", "remote"])
        self._run_cli(["add", "Renew the TLS certificate", "--share"])
        code, out = self._run_cli(["done", "1", "--share"])
        self.assertEqual(code, 0, out)
        self.assertIn("Completed in space:remote", out)

        tasks = spaces.SpaceManager("remote").load().tasks
        self.assertEqual(tasks[0].status, TaskStatus.DONE)

    def test_done_share_cascades_into_project(self):
        beta = self._make_project("beta")
        self._run_cli(["link", "add", "beta"])
        self._run_cli(["add", "Upgrade the database", "--share"])
        code, out = self._run_cli(["done", "1", "--share"])
        self.assertEqual(code, 0, out)
        self.assertIn("Completed in project:beta", out)

        from cklib.core import ContextKeeper
        beta_keeper = ContextKeeper(root=beta)
        self.assertEqual(beta_keeper._load_plan().tasks, [])
        self.assertIn(
            "Upgrade the database",
            beta_keeper.history_file.read_text(encoding="utf-8"))

    def test_add_without_share_does_not_touch_linked_targets(self):
        self._run_cli(["link", "add", "remote"])
        code, _ = self._run_cli(["add", "Local only"])
        self.assertEqual(code, 0)
        self.assertEqual(spaces.SpaceManager("remote").load().tasks, [])


if __name__ == "__main__":
    unittest.main()
