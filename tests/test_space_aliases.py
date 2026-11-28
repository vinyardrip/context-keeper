"""Space aliases (v0.14.4): routing sugar for global spaces.

Covered surface:

- ``ck space alias <a> <space>`` persists a validated binding in the
  global ``state.json``; ``ck space aliases`` lists it; ``ck space
  unalias <a>`` removes it;
- ``ck <alias> <command>`` routes exactly like ``ck <space>
  <command>`` (add/list/done through the alias);
- ``ck delete <spec> -s <alias>`` (and ``ck rm``) targets the alias'
  space;
- validation: unsafe / reserved / command-colliding / real-space /
  unknown-target / duplicate-bindings are refused with clean
  ``ERROR:`` lines and exit codes, never partial writes;
- lifecycle: aliases follow ``ck space rename`` and are dropped by
  ``ck space delete`` of their target;
- resolution is routing-only: ``ck space list`` keeps rendering
  canonical space names, no alias rows.
"""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from cklib import config as ckconfig
from cklib import registry as ckregistry
from cklib import spaces
from cklib.spaces_aliases import (
    MAX_CHAIN_STEPS,
    remove_space_alias,
    remap_space_aliases,
    remove_space_aliases_of,
    resolve_space_alias,
    set_space_alias,
    table_name,
)
from cklib.cli import main


class _IsolatedHome(unittest.TestCase):
    """Pin global config (registry + spaces) to a per-test tmp HOME."""

    _ENV_KEYS = ("CK_SANDBOX", "CK_DEV", "CK_SANDBOX_ACTIVE",
                 "CK_SANDBOX_ROOT")

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        fake_home = Path(self._tmp.name)

        # CWD pin: routing tests chdir into project fixtures; restore
        # the original directory so the rest of the suite never
        # observes (or lives inside) a deleted temp dir.
        self._orig_cwd = os.getcwd()
        self.addCleanup(os.chdir, self._orig_cwd)

        self._saved_env = {k: os.environ.get(k) for k in self._ENV_KEYS}
        for key in ("CK_SANDBOX", "CK_DEV", "CK_SANDBOX_ACTIVE"):
            os.environ.pop(key, None)
        os.environ["CK_SANDBOX_ROOT"] = str(fake_home / ".sandbox")

        self._orig_dir = ckconfig.GLOBAL_CONFIG_DIR
        self._orig_file = ckconfig.GLOBAL_REGISTRY_FILE
        self._orig_legacy = ckconfig.LEGACY_GLOBAL_CONFIG_FILE

        new_global_dir = fake_home / ".config" / "ck"
        ckconfig.GLOBAL_CONFIG_DIR = new_global_dir
        ckconfig.GLOBAL_CONFIG_DIR = new_global_dir
        ckconfig.GLOBAL_REGISTRY_FILE = new_global_dir / "projects.json"
        ckconfig.LEGACY_GLOBAL_CONFIG_FILE = fake_home / ".ckrc"
        ckregistry.GLOBAL_CONFIG_DIR = ckconfig.GLOBAL_CONFIG_DIR
        ckregistry.GLOBAL_REGISTRY_FILE = ckconfig.GLOBAL_REGISTRY_FILE
        ckregistry.LEGACY_GLOBAL_CONFIG_FILE = (
            self._orig_legacy.__class__(fake_home / ".ckrc")
            if False else fake_home / ".ckrc")

    def tearDown(self):
        ckconfig.GLOBAL_CONFIG_DIR = self._orig_dir
        ckconfig.GLOBAL_REGISTRY_FILE = self._orig_file
        ckconfig.GLOBAL_CONFIG_DIR = self._orig_dir
        ckconfig.GLOBAL_REGISTRY_FILE = self._orig_file
        ckregistry.GLOBAL_CONFIG_DIR = self._orig_dir
        ckregistry.GLOBAL_REGISTRY_FILE = self._orig_file
        ckregistry.LEGACY_GLOBAL_CONFIG_FILE = self._orig_legacy
        for key, value in self._saved_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def _run_cli(self, argv, *, expected_code=0):
        """Run ``main(argv)``; return (exit code, stdout, stderr)."""
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, {}, clear=False):
            with redirect_stdout(out), redirect_stderr(err):
                try:
                    code = main(argv)
                except SystemExit as e:  # argparse errors exit via SystemExit
                    code = e.code if isinstance(e.code, int) else 2
        return code, out.getvalue(), err.getvalue()


class TestAliasCrud(_IsolatedHome):
    def test_set_list_remove_roundtrip(self):
        code, out, _ = self._run_cli(
            ["space", "create", "work"])
        self.assertEqual(code, 0, out)
        code, out, _ = self._run_cli(
            ["space", "alias", "w", "work"])
        self.assertEqual(code, 0, out)
        self.assertIn("Alias 'w' -> space 'work'", out)

        code, out, _ = self._run_cli(["space", "aliases"])
        self.assertEqual(code, 0, out)
        self.assertIn("w -> work", out)

        code, out, _ = self._run_cli(["space", "unalias", "w"])
        self.assertEqual(code, 0, out)
        code, out, _ = self._run_cli(["space", "aliases"])
        self.assertEqual(code, 0, out)
        self.assertIn("No space aliases defined", out)

    def test_unalias_missing_is_exit_1(self):
        code, out, err = self._run_cli(["space", "unalias", "nope"])
        self.assertEqual(code, 1)
        self.assertIn("No such alias", out + err)

    def test_alias_usage_errors(self):
        code, _, _ = self._run_cli(["space", "alias"])
        self.assertEqual(code, 2)
        code, _, _ = self._run_cli(["space", "alias", "only-one"])
        self.assertEqual(code, 2)
        code, _, _ = self._run_cli(["space", "unalias"])
        self.assertEqual(code, 2)
        code, _, _ = self._run_cli(["space", "aliases", "extra"])
        self.assertEqual(code, 2)

    def test_realias_same_target_is_idempotent(self):
        self._run_cli(["space", "create", "work"])
        code1, _, _ = self._run_cli(["space", "alias", "w", "work"])
        code2, out, _ = self._run_cli(["space", "alias", "w", "work"])
        self.assertEqual(code1, 0)
        self.assertEqual(code2, 0)
        self.assertIn("Alias 'w' -> space 'work'", out)


class TestAliasValidation(_IsolatedHome):
    def _expect_value_error(self, argv, needle):
        code, out, err = self._run_cli(argv)
        self.assertEqual(code, 2, (out, err))
        self.assertIn(needle, out + err)

    def test_reserved_names_refused(self):
        self._run_cli(["space", "create", "work"])
        # `local` / `list` collide with ck COMMAND heads first (the CLI
        # layer's table check runs before the reserved-words check);
        # `project` is a reserved space name.
        for name, needle in (("add", "collides with a ck command"),
                             ("local", "collides with a ck command"),
                             ("project", "reserved")):
            code, out, err = self._run_cli(
                ["space", "alias", name, "work"])
            self.assertEqual(code, 2, (out, err))
            self.assertIn(needle, out + err)

    def test_command_collision_refused(self):
        self._run_cli(["space", "create", "work"])
        for cmd in ("add", "delete", "done", "st", "export", "init"):
            code, out, err = self._run_cli(
                ["space", "alias", cmd, "work"])
            self.assertEqual(code, 2, (out, err))
            self.assertIn("collides with a ck command", out + err)

    def test_real_space_collision_refused(self):
        self._run_cli(["space", "create", "work"])
        self._run_cli(["space", "create", "prod"])
        code, out, err = self._run_cli(["space", "alias", "prod", "work"])
        self.assertEqual(code, 2)
        self.assertIn("collides with an existing space", out + err)

    def test_unknown_target_refused(self):
        code, out, err = self._run_cli(["space", "alias", "w", "ghost"])
        self.assertEqual(code, 2)
        self.assertIn("does not exist", out + err)

    def test_daily_target_refused(self):
        code, out, err = self._run_cli(["space", "alias", "w", "today"])
        self.assertEqual(code, 1)
        self.assertIn("Daily journals cannot take aliases", out + err)

    def test_unsafe_names_refused(self):
        self._run_cli(["space", "create", "work"])
        for bad in ("a b", "a/b", "..", "a.md", "hist.HISTORY"):
            code, out, err = self._run_cli(["space", "alias", bad, "work"])
            self.assertEqual(code, 2, bad)
            self.assertIn("ERROR:", out + err)

    def test_duplicate_binding_other_target_refused(self):
        self._run_cli(["space", "create", "work"])
        self._run_cli(["space", "create", "home"])
        self._run_cli(["space", "alias", "w", "work"])
        code, out, err = self._run_cli(["space", "alias", "w", "home"])
        self.assertEqual(code, 2)
        self.assertIn("already points at 'work'", out + err)


class TestAliasRouting(_IsolatedHome):
    def _project(self):
        root = Path(self._tmp.name) / "proj"
        root.mkdir()
        (root / ".ck").mkdir()
        (root / ".ck" / "PLAN.md").write_text(
            "## Current Sprint\n", encoding="utf-8")
        (root / ".ck" / "version").write_text(
            ckconfig.VERSION + "\n", encoding="utf-8")
        return root

    def test_alias_routes_space_commands(self):
        self._run_cli(["space", "create", "work"])
        self._run_cli(["space", "alias", "w", "work"])
        os.chdir(self._project())
        code, out, _ = self._run_cli(["w", "add", "ship the release"])
        self.assertEqual(code, 0, out)
        # The notice names the CANONICAL space (alias = routing sugar,
        # the canonical name stays the identity).
        self.assertIn("Added task to work space", out)
        code, out, _ = self._run_cli(["work", "list"])
        self.assertIn("ship the release", out)
        code, out, _ = self._run_cli(["w", "done", "1"])
        self.assertEqual(code, 0, out)
        code, out, _ = self._run_cli(["work", "list"])
        # The completed row stays visible, now marked [x] (space done
        # marks, daily journals delete).
        self.assertIn("[x] 1. ship the release", out)

    def test_alias_routes_delete_s_flag(self):
        self._run_cli(["space", "create", "work"])
        self._run_cli(["space", "alias", "w", "work"])
        os.chdir(self._project())
        self._run_cli(["w", "add", "alpha"])
        self._run_cli(["w", "add", "beta"])
        code, out, err = self._run_cli(
            ["delete", "1", "-s", "w", "-f"])
        self.assertEqual(code, 0, (out, err))
        code, out, _ = self._run_cli(["work", "list"])
        self.assertNotIn("alpha", out)
        self.assertIn("beta", out)

    def test_rm_alias_routes_s_flag(self):
        self._run_cli(["space", "create", "work"])
        self._run_cli(["space", "alias", "w", "work"])
        os.chdir(self._project())
        self._run_cli(["w", "add", "solo"])
        code, _, err = self._run_cli(["rm", "1", "-s", "w", "-f"])
        self.assertEqual(code, 0, err)
        code, out, _ = self._run_cli(["work", "list"])
        self.assertNotIn("solo", out)

    def test_delete_s_alias_does_not_touch_project_plan(self):
        self._run_cli(["space", "create", "work"])
        self._run_cli(["space", "alias", "w", "work"])
        root = self._project()
        plan = root / ".ck" / "PLAN.md"
        plan.write_text(
            "## Current Sprint\n- [ ] project task\n",
            encoding="utf-8")
        self._run_cli(["w", "add", "space task"])
        code, _, err = self._run_cli(["delete", "1", "-s", "w", "-f"])
        self.assertEqual(code, 0, err)
        self.assertIn("project task", plan.read_text(encoding="utf-8"))

    def test_alias_resolution_is_space_list_invisible(self):
        self._run_cli(["space", "create", "work"])
        self._run_cli(["space", "alias", "w", "work"])
        code, out, _ = self._run_cli(["space", "list"])
        # Canonical names only: WORK row, no alias row.
        self.assertIn("WORK", out)
        self.assertNotIn("-> w", out)
        self.assertNotRegex(out, r"^\| w ")


class TestAliasLifecycle(_IsolatedHome):
    def test_remap_follows_rename(self):
        self._run_cli(["space", "create", "work"])
        self._run_cli(["space", "alias", "w", "work"])
        self._run_cli(["space", "rename", "work", "project-x"])
        code, out, _ = self._run_cli(["space", "aliases"])
        self.assertIn("w -> project-x", out)
        self.assertEqual(resolve_space_alias("w"), "project-x")

    def test_remove_on_delete(self):
        self._run_cli(["space", "create", "work"])
        self._run_cli(["space", "alias", "w", "work"])
        self._run_cli(["space", "delete", "work", "-y"])
        self.assertEqual(resolve_space_alias("w"), None)
        code, out, _ = self._run_cli(["space", "aliases"])
        self.assertIn("No space aliases defined", out)

    def test_rename_hook_is_directly_callable(self):
        self._run_cli(["space", "create", "work"])
        set_space_alias("w", "work")
        remap = remap_space_aliases("work", "newname")
        self.assertEqual(remap, {"retargeted": ["w"]})
        self.assertEqual(resolve_space_alias("w"), "newname")

    def test_remove_hook_is_directly_callable(self):
        self._run_cli(["space", "create", "work"])
        set_space_alias("w", "work")
        set_space_alias("w2", "work")
        removed = remove_space_aliases_of("work")
        self.assertEqual(removed, ["w", "w2"])
        self.assertEqual(resolve_space_alias("w"), None)

    def test_remove_missing_returns_false(self):
        self.assertFalse(remove_space_alias("ghost"))

    def test_chain_resolution_and_cycle_refusal(self):
        self._run_cli(["space", "create", "work"])
        set_space_alias("a", "work")
        set_space_alias("b", "a")
        self.assertEqual(resolve_space_alias("b"), "work")

        # Hand-edited cycle: refuses instead of looping.
        path = ckconfig.GLOBAL_CONFIG_DIR / "state.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data[table_name()] = {"x": "y", "y": "x"}
        path.write_text(json.dumps(data), encoding="utf-8")
        self.assertEqual(resolve_space_alias("x"), None)

    def test_chain_step_cap(self):
        self._run_cli(["space", "create", "work"])
        # Build a chain longer than MAX_CHAIN_STEPS; resolution refuses
        # (None) instead of following it forever.
        set_space_alias("s0", "work")
        prev = "s0"
        for i in range(1, MAX_CHAIN_STEPS + 4):
            set_space_alias(f"s{i}", prev)
            prev = f"s{i}"
        self.assertEqual(resolve_space_alias(prev), None)

    def test_state_file_key_is_space_aliases(self):
        self._run_cli(["space", "create", "work"])
        set_space_alias("w", "work")
        data = json.loads(
            (ckconfig.GLOBAL_CONFIG_DIR / "state.json")
            .read_text(encoding="utf-8"))
        self.assertIn(table_name(), data)
        self.assertEqual(data[table_name()], {"w": "work"})


if __name__ == "__main__":
    unittest.main()
