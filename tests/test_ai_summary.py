"""ck summarize / ck suggest (v0.14.8): external-AI drafting.

Covered surface:

- ``--print-prompt`` is fully offline: it prints the assembled prompt
  and never invokes ``CK_AI_CMD``;
- the summarize prompt embeds the project export and the working-tree
  summary; the suggest prompt asks for Conventional Commits; the
  ``--note`` variant embeds only the active task;
- a missing/empty ``CK_AI_CMD`` is a usage error (exit 2) with an
  actionable hint; an unparsable command line is also exit 2;
- the answer is printed verbatim (one surrounding Markdown fence is
  unwrapped), while a missing binary, a non-zero exit, a timeout and
  an empty answer are clean exit-1 errors (no traceback);
- ``ck suggest --note`` without an active task exits 1;
- both commands are present in the grouped help and shell completion.
"""

from __future__ import annotations

import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import tests  # noqa: F401  (filesystem isolation safety net)

from cklib import completion
from cklib.cli import HELP_TEXT, main


def _py(code: str) -> str:
    """A ``CK_AI_CMD`` value running ``code`` with this interpreter."""
    return f"{sys.executable} -c {code!r}"


class _Harness(unittest.TestCase):
    PLAN = (
        "# Demo\n\n## Current Sprint\n"
        "- [ ] Alpha task <!-- id: aaaa1111 -->\n"
        "- [>] Beta task <!-- id: bbbb2222 -->\n"
        "  * Note (2026-11-15 10:00 UTC): waiting on CI\n"
    )
    HISTORY = (
        "## Completed\n\n"
        "- [x] 2026-11-14 09:00: Gamma done <!-- id: cccc3333 -->\n"
    )

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name) / "project"
        (self.root / ".ck").mkdir(parents=True)
        (self.root / ".ck" / "PLAN.md").write_text(
            self.PLAN, encoding="utf-8")
        (self.root / ".ck" / "HISTORY.md").write_text(
            self.HISTORY, encoding="utf-8")
        (self.root / ".ck" / "version").write_text(
            "0.13.0\n", encoding="utf-8")
        self._orig_cwd = os.getcwd()
        os.chdir(self.root)
        self.addCleanup(os.chdir, self._orig_cwd)

    def _env(self, extra=None) -> dict:
        env = {key: value for key, value in os.environ.items()
               if key not in ("CK_AI_CMD", "CK_AI_TIMEOUT")}
        env.update(extra or {})
        return env

    def _run(self, argv, env=None) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, self._env(env), clear=True):
            with redirect_stdout(out), redirect_stderr(err):
                try:
                    code = main(list(argv))
                except SystemExit as exc:
                    code = exc.code if isinstance(exc.code, int) else 2
        return code, out.getvalue(), err.getvalue()

    def _git(self, *args: str) -> None:
        subprocess.run(
            ["git", *args], cwd=self.root, check=True,
            capture_output=True,
            env={**os.environ,
                 "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                 "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t",
                 "GIT_CONFIG_GLOBAL": os.devnull,
                 "GIT_CONFIG_SYSTEM": os.devnull},
        )


class TestPrintPrompt(_Harness):
    def test_summarize_prints_context_without_ai(self):
        code, out, err = self._run(["summarize", "--print-prompt"])
        self.assertEqual(code, 0, err)
        self.assertEqual(err, "")
        self.assertIn("# CK Context Export: project", out)
        self.assertIn("Alpha task", out)
        self.assertIn("Gamma done", out)
        self.assertIn("status digest", out)
        self.assertIn("Suggested next step", out)

    def test_print_prompt_never_runs_the_configured_command(self):
        # A failing command proves the offline path does not spawn it.
        code, out, _err = self._run(
            ["summarize", "--print-prompt"],
            {"CK_AI_CMD": _py("raise SystemExit(99)")})
        self.assertEqual(code, 0)
        self.assertIn("status digest", out)

    def test_suggest_asks_for_conventional_commits(self):
        code, out, err = self._run(["suggest", "--print-prompt"])
        self.assertEqual(code, 0, err)
        self.assertIn("Conventional Commits", out)
        self.assertIn("subject line up to 72", out)
        self.assertIn("Alpha task", out)
        self.assertIn("Gamma done", out)

    def test_note_variant_embeds_only_the_active_task(self):
        code, out, err = self._run(["suggest", "--note", "--print-prompt"])
        self.assertEqual(code, 0, err)
        self.assertIn("process note", out)
        self.assertIn("Beta task", out)
        self.assertIn("## Task #2 (focused)", out)
        self.assertIn("waiting on CI", out)
        self.assertNotIn("Alpha task", out)
        self.assertNotIn("Gamma done", out)

    @unittest.skipUnless(shutil.which("git"), "git is not installed")
    def test_working_tree_summary_is_included(self):
        self._git("init", "-q", ".")
        self._git("add", ".ck/PLAN.md")
        self._git("commit", "-qm", "init")
        (self.root / "dirty.txt").write_text("wip\n", encoding="utf-8")
        plan = self.root / ".ck" / "PLAN.md"
        plan.write_text(
            plan.read_text(encoding="utf-8")
            + "- [ ] freshly changed plan line\n",
            encoding="utf-8")
        code, out, err = self._run(["summarize", "--print-prompt"])
        self.assertEqual(code, 0, err)
        self.assertIn("## Working Tree", out)
        self.assertIn("dirty.txt", out)
        self.assertIn("Diff (ck artifacts)", out)
        self.assertIn("+- [ ] freshly changed plan line", out)


class TestConfiguredAi(_Harness):
    def test_answer_is_printed_verbatim(self):
        code, out, err = self._run(
            ["summarize"],
            {"CK_AI_CMD": _py("print('FAKE STATUS')")})
        self.assertEqual(code, 0, err)
        self.assertEqual(out, "FAKE STATUS\n")

    def test_suggest_answer_is_printed(self):
        code, out, err = self._run(
            ["suggest"],
            {"CK_AI_CMD": _py("print('feat: add thing')")})
        self.assertEqual(code, 0, err)
        self.assertEqual(out, "feat: add thing\n")

    def test_single_markdown_fence_is_unwrapped(self):
        code, out, err = self._run(
            ["suggest"],
            {"CK_AI_CMD": _py("print('```\\nfix: unwrap\\n```')")})
        self.assertEqual(code, 0, err)
        self.assertEqual(out, "fix: unwrap\n")

    def test_prompt_reaches_the_command_on_stdin(self):
        code, out, err = self._run(
            ["summarize"],
            {"CK_AI_CMD": _py(
                "import sys; print('got', len(sys.stdin.read()), 'chars')")})
        self.assertEqual(code, 0, err)
        self.assertRegex(out, r"^got [1-9]\d* chars\n$")


class TestErrors(_Harness):
    def test_missing_command_is_a_usage_error(self):
        code, out, _err = self._run(["summarize"])
        self.assertEqual(code, 2)
        self.assertIn("No AI command configured", out)
        self.assertIn("CK_AI_CMD", out)
        self.assertIn("--print-prompt", out)

    def test_invalid_command_quoting_is_a_usage_error(self):
        code, out, _err = self._run(
            ["summarize"], {"CK_AI_CMD": "llm 'unclosed"})
        self.assertEqual(code, 2)
        self.assertIn("not valid shell syntax", out)

    def test_missing_binary_is_exit_1(self):
        code, out, _err = self._run(
            ["summarize"], {"CK_AI_CMD": "/nonexistent/ck-ai-binary"})
        self.assertEqual(code, 1)
        self.assertIn("not found", out)
        self.assertNotIn("Traceback", out)

    def test_nonzero_exit_is_exit_1_with_stderr(self):
        code, out, _err = self._run(
            ["summarize"],
            {"CK_AI_CMD": _py(
                "import sys; sys.stderr.write('boom'); "
                "raise SystemExit(3)")})
        self.assertEqual(code, 1)
        self.assertIn("exited with code 3", out)
        self.assertIn("boom", out)

    def test_empty_answer_is_exit_1(self):
        code, out, _err = self._run(
            ["suggest"], {"CK_AI_CMD": _py("pass")})
        self.assertEqual(code, 1)
        self.assertIn("empty answer", out)

    def test_timeout_is_exit_1(self):
        code, out, _err = self._run(
            ["summarize"],
            {"CK_AI_CMD": _py("import time; time.sleep(2)"),
             "CK_AI_TIMEOUT": "0.2"})
        self.assertEqual(code, 1)
        self.assertIn("timed out", out)
        self.assertNotIn("Traceback", out)

    def test_note_without_active_task_is_exit_1(self):
        (self.root / ".ck" / "PLAN.md").write_text(
            "## Current Sprint\n- [x] only done\n", encoding="utf-8")
        code, out, _err = self._run(
            ["suggest", "--note", "--print-prompt"])
        self.assertEqual(code, 1)
        self.assertIn("No active task", out)

    def test_unknown_flag_is_rejected(self):
        code, out, _err = self._run(["summarize", "--bogus"])
        self.assertEqual(code, 2)
        self.assertIn("Unknown flag", out)


class TestWiring(_Harness):
    def test_grouped_help_lists_both_commands(self):
        self.assertIn("summarize", HELP_TEXT)
        self.assertIn("suggest", HELP_TEXT)
        self.assertIn("CK_AI_CMD", HELP_TEXT)

    def test_completion_offers_both_commands(self):
        names = {name for name, _desc in completion.COMPLETION_COMMANDS}
        self.assertIn("summarize", names)
        self.assertIn("suggest", names)


if __name__ == "__main__":
    unittest.main()
