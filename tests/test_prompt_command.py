"""``ck prompt`` (v0.17.0): AI system prompts on demand.

Covered surface:

- no ``--role`` prints the default engineer prompt (the exact text
  ``ck init`` writes to ``.ck/prompt.md``);
- ``--role architect|reviewer|maintainer`` prints the matching role
  prompt, in both the argparse and the legacy (``--role=x``) spellings;
- an unknown role, a missing ``--role`` value and an unknown flag are
  clean usage errors (exit 2, no traceback);
- ``--install`` writes ``.ck/prompt.md``, is idempotent, refuses to
  clobber a customized file without ``--force`` and needs a project;
- the packaged role texts stay identical to ``templates/prompts/*.md``;
- the command is wired into grouped help and shell completion.
"""

from __future__ import annotations

import io
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import tests  # noqa: F401  (filesystem isolation safety net)

from cklib import completion, config as ckconfig, prompts
from cklib.cli import HELP_TEXT, main

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = ROOT / "templates" / "prompts"


class _Harness(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name) / "project"
        (self.root / ".ck").mkdir(parents=True)
        (self.root / ".ck" / "PLAN.md").write_text(
            "# Demo\n\n## Current Sprint\n- [ ] Alpha <!-- id: aaaa1111 -->\n",
            encoding="utf-8")
        self._orig_cwd = os.getcwd()
        os.chdir(self.root)
        self.addCleanup(os.chdir, self._orig_cwd)

    def _run(self, argv) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                code = main(list(argv))
            except SystemExit as exc:
                code = exc.code if isinstance(exc.code, int) else 2
        return code, out.getvalue(), err.getvalue()


class TestPrintPrompt(_Harness):
    def test_default_prints_the_init_prompt(self):
        code, out, err = self._run(["prompt"])
        self.assertEqual(code, 0, err)
        self.assertEqual(out, ckconfig.DEFAULT_PROMPT)

    def test_default_works_without_a_project(self):
        outside = Path(self._tmp.name) / "outside"
        outside.mkdir()
        os.chdir(outside)
        code, out, err = self._run(["prompt"])
        self.assertEqual(code, 0, err)
        self.assertIn("STRICT FORMATTING RULES", out)

    def test_each_role_prints_its_prompt(self):
        for role in prompts.ROLE_NAMES:
            with self.subTest(role=role):
                code, out, err = self._run(["prompt", "--role", role])
                self.assertEqual(code, 0, err)
                self.assertEqual(out, prompts.ROLE_PROMPTS[role])
                self.assertIn("STRICT FORMATTING RULES", out)
                self.assertIn("<!-- id: a1b2c3d4 -->", out)

    def test_inline_role_value_is_accepted(self):
        code, out, err = self._run(["prompt", "--role=maintainer"])
        self.assertEqual(code, 0, err)
        self.assertEqual(out, prompts.ROLE_MAINTAINER)

    def test_plain_output_has_no_ansi(self):
        code, out, _err = self._run(["prompt", "--role", "architect"])
        self.assertEqual(code, 0)
        self.assertNotIn("\033[", out)


class TestErrors(_Harness):
    def test_unknown_role_is_exit_2(self):
        code, out, _err = self._run(["prompt", "--role", "poet"])
        self.assertEqual(code, 2)
        self.assertIn("Unknown role", out)
        self.assertIn("architect, reviewer, maintainer", out)
        self.assertNotIn("Traceback", out)

    def test_missing_role_value_is_exit_2(self):
        code, out, _err = self._run(["prompt", "--role"])
        self.assertEqual(code, 2)
        self.assertIn("requires a value", out)

    def test_unknown_flag_is_rejected(self):
        code, out, _err = self._run(["prompt", "--bogus"])
        self.assertEqual(code, 2)
        self.assertIn("Unknown flag", out)


class TestInstall(_Harness):
    def _file(self) -> Path:
        return self.root / ".ck" / "prompt.md"

    def test_install_writes_the_selected_prompt(self):
        code, out, err = self._run(["prompt", "--role", "reviewer",
                                    "--install"])
        self.assertEqual(code, 0, err)
        self.assertIn("Installed", out)
        self.assertEqual(self._file().read_text(encoding="utf-8"),
                         prompts.ROLE_REVIEWER)

    def test_install_is_idempotent(self):
        self._run(["prompt", "--install"])
        code, out, _err = self._run(["prompt", "--install"])
        self.assertEqual(code, 0)
        self.assertIn("Already installed", out)

    def test_install_refuses_to_clobber_a_customized_prompt(self):
        self._file().write_text("my custom prompt\n", encoding="utf-8")
        code, out, _err = self._run(["prompt", "--role", "reviewer",
                                    "--install"])
        self.assertEqual(code, 2)
        self.assertIn("--force", out)
        self.assertEqual(self._file().read_text(encoding="utf-8"),
                         "my custom prompt\n")

    def test_force_overwrites(self):
        self._file().write_text("my custom prompt\n", encoding="utf-8")
        code, out, err = self._run(["prompt", "--role", "architect",
                                    "--install", "--force"])
        self.assertEqual(code, 0, err)
        self.assertIn("role: architect", out)
        self.assertEqual(self._file().read_text(encoding="utf-8"),
                         prompts.ROLE_ARCHITECT)

    def test_install_without_a_project_is_exit_1(self):
        outside = Path(self._tmp.name) / "outside"
        outside.mkdir()
        os.chdir(outside)
        code, out, _err = self._run(["prompt", "--install"])
        self.assertEqual(code, 1)
        self.assertIn("No active project found", out)


class TestTemplateParity(unittest.TestCase):
    def test_role_prompts_match_the_markdown_templates(self):
        if not TEMPLATES.is_dir():
            self.skipTest("templates/prompts/ is absent")
        for role, text in prompts.ROLE_PROMPTS.items():
            with self.subTest(role=role):
                template = TEMPLATES / f"{role}.md"
                self.assertTrue(template.is_file(), template)
                self.assertEqual(template.read_text(encoding="utf-8"), text)

    def test_default_prompt_is_not_a_role_prompt(self):
        self.assertNotIn(ckconfig.DEFAULT_PROMPT,
                         set(prompts.ROLE_PROMPTS.values()))


class TestWiring(_Harness):
    def test_grouped_help_lists_the_command(self):
        self.assertIn("prompt [--role R]", HELP_TEXT)

    def test_completion_offers_the_command(self):
        names = {name for name, _desc in completion.COMPLETION_COMMANDS}
        self.assertIn("prompt", names)


if __name__ == "__main__":
    unittest.main()
