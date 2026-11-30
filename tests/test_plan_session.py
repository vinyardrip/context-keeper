"""Interactive plan session ``ck plan`` (v0.16.0).

Covered surface:

- the compact render: project summary, one row per active task with its
  marker / ID / stable UUID, the focused task starred;
- scripted session verbs: ``a`` (add), ``s`` (start), ``f`` (focus
  switch), ``d`` (done, specs included), ``n`` (note), ``h`` / ``r``;
- errors keep the session alive: unknown verb, invalid ID, empty
  operand, focus conflict (with the ``f`` redirect hint);
- EOF / Ctrl-C leave with exit code 0; the prompt is TTY-only;
- the CLI wiring: ``ck plan`` drives the same session and refuses an
  unmigrated project with a clean error.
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
from cklib.core import ContextKeeper
from cklib.models import TaskStatus
from cklib.plan_session import PROMPT, render_plan, run_plan_session


class _PlanHarness(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name) / "alpha"
        self.root.mkdir()
        self._orig_cwd = os.getcwd()
        os.chdir(self.root)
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
        ckregistry.LEGACY_GLOBAL_CONFIG_FILE = Path(self._tmp.name) / ".ckrc"
        os.environ["CK_CONFIG_DIR"] = str(cfg)

        self.keeper = ContextKeeper(root=self.root)
        self.keeper.init()
        # Start every test from a genuinely empty plan, not the
        # ``ck init`` placeholder seed.
        (self.root / ".ck" / "PLAN.md").write_text(
            "# alpha\n\n## Current Sprint\n", encoding="utf-8")

    def tearDown(self):
        ckconfig.GLOBAL_CONFIG_DIR = self._orig_dir
        ckconfig.GLOBAL_REGISTRY_FILE = self._orig_file
        ckregistry.GLOBAL_CONFIG_DIR = self._orig_dir
        ckregistry.GLOBAL_REGISTRY_FILE = self._orig_file
        ckregistry.LEGACY_GLOBAL_CONFIG_FILE = self._orig_legacy
        os.environ.pop("CK_CONFIG_DIR", None)

    # -- helpers ---------------------------------------------------- #

    def _session(self, lines, *, interactive=False):
        """Run the session over ``lines``; return (code, output text)."""
        emitted = []
        pending = iter(list(lines))

        def ask(prompt):
            try:
                return next(pending)
            except StopIteration:
                raise EOFError

        code = run_plan_session(
            self.keeper, input_fn=ask, out=emitted.append,
            interactive=interactive)
        return code, "\n".join(emitted)

    def _titles(self):
        return [t.title for t in self.keeper._load_plan().tasks]

    def _run_cli(self, argv):
        out = io.StringIO()
        with redirect_stdout(out):
            try:
                code = main(list(argv))
            except SystemExit as e:
                code = e.code if isinstance(e.code, int) else 2
        return code, out.getvalue()


class TestRender(_PlanHarness):
    def test_empty_plan_hint(self):
        text = render_plan(self.keeper)
        self.assertIn("alpha", text)
        self.assertIn("empty plan", text)

    def test_rows_carry_marker_id_uuid_and_focus_star(self):
        self.keeper.add_task("First task")
        self.keeper.add_task("Second task", due="2026-12-31")
        focused = self.keeper.start(1)
        self.assertEqual(focused.task_id, 1)

        text = render_plan(self.keeper)
        self.assertIn("2 task(s): 1 focused, 1 open, 0 paused", text)
        self.assertIn("*[>] 1. First task", text)
        self.assertIn("[ ] 2. Second task", text)
        self.assertIn("@due(2026-12-31)", text)
        self.assertRegex(text, r"\[#[0-9a-z]{8}\]")


class TestSeedRendering(_PlanHarness):
    def test_init_placeholder_marker_is_not_displayed(self):
        from cklib.config import DEFAULT_PLAN

        (self.root / ".ck" / "PLAN.md").write_text(
            DEFAULT_PLAN.format(project_name="alpha"), encoding="utf-8")
        text = render_plan(self.keeper)
        self.assertIn("Describe the first task", text)
        self.assertNotIn("<!-- ck:placeholder -->", text)


class TestSessionCommands(_PlanHarness):
    def test_add_then_quit(self):
        code, out = self._session(["a Buy milk", "q"])
        self.assertEqual(code, 0, out)
        self.assertEqual(self._titles(), ["Buy milk"])
        self.assertIn("Added: Buy milk (id=1)", out)

    def test_add_without_text_is_a_usage_error(self):
        code, out = self._session(["a", "q"])
        self.assertEqual(code, 0, out)
        self.assertIn("usage: a <text>", out)
        self.assertEqual(self._titles(), [])

    def test_start_and_focus_switch(self):
        self.keeper.add_task("One")
        self.keeper.add_task("Two")
        code, out = self._session(["s 1", "s 2", "f 2", "q"])
        self.assertEqual(code, 0, out)
        self.assertIn("Focused: One", out)
        self.assertIn("already focused", out)
        self.assertIn("Use `f 2` to switch focus", out)
        self.assertIn("paused #1: One", out)
        tasks = self.keeper._load_plan().tasks
        self.assertEqual(tasks[0].status, TaskStatus.PAUSED)
        self.assertEqual(tasks[1].status, TaskStatus.FOCUSED)

    def test_done_with_spec_and_history(self):
        for title in ("A", "B", "C"):
            self.keeper.add_task(title)
        code, out = self._session(["d 1-2", "q"])
        self.assertEqual(code, 0, out)
        self.assertIn("Completed: 1, 2", out)
        self.assertEqual(self._titles(), ["C"])
        history = self.keeper.history_file.read_text(encoding="utf-8")
        self.assertIn("A", history)
        self.assertIn("B", history)

    def test_note_is_appended(self):
        self.keeper.add_task("Investigate")
        code, out = self._session(["n 1 need logs", "q"])
        self.assertEqual(code, 0, out)
        self.assertIn("Note saved for [1]: need logs", out)
        self.assertEqual(
            self.keeper.get_note_entries(1)[0]["text"], "need logs")
        self.assertIn("(1 note(s))", render_plan(self.keeper))

    def test_invalid_id_keeps_the_session_alive(self):
        self.keeper.add_task("Keep me")
        code, out = self._session(["s 9", "d 1", "q"])
        self.assertEqual(code, 0, out)
        self.assertIn("ERROR: No task with id 9", out)
        self.assertEqual(self._titles(), [])

    def test_unknown_verb_and_help(self):
        code, out = self._session(["zzz", "h", "q"])
        self.assertEqual(code, 0, out)
        self.assertIn("unknown command: 'zzz'", out)
        self.assertIn("a <text>", out)

    def test_eof_exits_cleanly(self):
        code, out = self._session([])
        self.assertEqual(code, 0, out)

    def test_prompt_only_on_an_interactive_tty(self):
        prompts = []
        lines = iter(["q"])

        def ask(prompt):
            prompts.append(prompt)
            try:
                return next(lines)
            except StopIteration:
                raise EOFError

        run_plan_session(
            self.keeper, input_fn=ask, out=lambda _s: None,
            interactive=False)
        self.assertEqual(prompts, [""])

        prompts.clear()
        lines = iter(["q"])
        run_plan_session(
            self.keeper, input_fn=ask, out=lambda _s: None,
            interactive=True)
        self.assertEqual(prompts, [PROMPT])


class TestCliWiring(_PlanHarness):
    def test_ck_plan_drives_the_same_session(self):
        code, out = self._run_cli(["add", "Outside"])
        self.assertEqual(code, 0, out)
        with mock.patch(
                "builtins.input",
                side_effect=["a Inside", "d 1", EOFError]):
            code, out = self._run_cli(["plan"])
        self.assertEqual(code, 0, out)
        self.assertIn("Added: Inside", out)
        self.assertIn("Completed: 1", out)
        self.assertEqual(self._titles(), ["Inside"])

    def test_unmigrated_project_is_refused(self):
        (self.root / ".ck" / "version").unlink()
        code, out = self._run_cli(["plan"])
        self.assertEqual(code, 1, out)
        self.assertIn("ck migrate", out)


if __name__ == "__main__":
    unittest.main()
