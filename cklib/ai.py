"""External AI bridge for ``ck summarize`` / ``ck suggest``.

Context Keeper never talks to a model provider directly and never
stores credentials. The user points ``CK_AI_CMD`` at an EXTERNAL
command that reads a prompt from STDIN and writes the answer to
STDOUT::

    export CK_AI_CMD='llm -m gpt-4o-mini'
    ck summarize

The command line is split with :func:`shlex.split` and executed
WITHOUT a shell, so pipes, redirects and ``$VAR`` expansions are not
interpreted. Wrap a pipeline in a script when one is needed.

``CK_AI_TIMEOUT`` overrides the default 120-second deadline. A
malformed value falls back to the default instead of raising.

The prompt builders live here (they are pure strings); the project
context itself is assembled by :class:`cklib.core.ContextKeeper`,
which already owns PLAN/HISTORY/Git reads.
"""

from __future__ import annotations

import os
import shlex
import subprocess
from typing import List, Optional

AI_COMMAND_ENV = "CK_AI_CMD"
AI_TIMEOUT_ENV = "CK_AI_TIMEOUT"
DEFAULT_TIMEOUT = 120.0

#: Max characters of command stderr echoed back in an error line.
_ERROR_DETAIL_LIMIT = 500


class AiError(RuntimeError):
    """The configured AI command failed or answered nothing usable."""


class AiNotConfigured(AiError):
    """``CK_AI_CMD`` is unset/empty or cannot be parsed."""


def command_argv() -> Optional[List[str]]:
    """The configured AI command as an argv list (None when unset).

    Raises :class:`AiNotConfigured` for an unparsable value (for
    example an unbalanced quote), so a broken configuration reports
    an actionable message instead of silently doing nothing.
    """
    raw = os.environ.get(AI_COMMAND_ENV, "")
    if not raw.strip():
        return None
    try:
        argv = shlex.split(raw)
    except ValueError as exc:
        raise AiNotConfigured(
            f"{AI_COMMAND_ENV} is not valid shell syntax: {exc}") from exc
    return argv or None


def timeout_seconds() -> float:
    """Effective AI timeout (``CK_AI_TIMEOUT`` env override). Never raises."""
    raw = os.environ.get(AI_TIMEOUT_ENV, "").strip()
    if not raw:
        return DEFAULT_TIMEOUT
    try:
        value = float(raw)
    except ValueError:
        return DEFAULT_TIMEOUT
    return value if value > 0 else DEFAULT_TIMEOUT


def summary_prompt(context: str) -> str:
    """Prompt for ``ck summarize``."""
    return (
        "You are summarizing the current state of a software project "
        "for its developer.\n\n"
        "Write a concise status digest in plain Markdown using ONLY the "
        "context below. Cover, in this order:\n"
        "- Focus: what is actively being worked on.\n"
        "- Progress: open, paused and recently completed work.\n"
        "- Blockers: only when the notes or journal mention them.\n"
        "- Suggested next step: one concrete action.\n\n"
        "Do not invent tasks, files or facts. Keep it under 200 words.\n\n"
        "Context:\n-----\n"
        f"{context.rstrip()}\n"
        "-----\n"
    )


def commit_prompt(context: str) -> str:
    """Prompt for ``ck suggest`` (a Conventional Commits message)."""
    return (
        "You are drafting ONE Git commit message for the current project "
        "checkpoint.\n\n"
        "Use Conventional Commits (feat, fix, refactor, docs, style, "
        "test, chore) and base the message ONLY on the context below.\n"
        "Return ONLY the commit message: a subject line up to 72 "
        "characters, then an optional short body separated by a blank "
        "line. No quotes, no code fences, no commentary.\n\n"
        "Context:\n-----\n"
        f"{context.rstrip()}\n"
        "-----\n"
    )


def note_prompt(context: str) -> str:
    """Prompt for ``ck suggest --note`` (a process-note draft)."""
    return (
        "You are drafting ONE process note for the active task of a "
        "software project.\n\n"
        "Write 1-3 factual sentences about current progress, any "
        "blocker, and the next concrete step, using ONLY the context "
        "below. Return ONLY the note text, no quotes, no code fences, "
        "no commentary.\n\n"
        "Context:\n-----\n"
        f"{context.rstrip()}\n"
        "-----\n"
    )


def clean_answer(text: str) -> str:
    """Strip whitespace and ONE surrounding Markdown code fence.

    Models often wrap a commit message in ``` fences even when asked
    not to; removing the outer fence makes the draft directly
    copy-pasteable. Anything else is returned verbatim.
    """
    value = (text or "").strip()
    lines = value.splitlines()
    if (len(lines) >= 2 and lines[0].lstrip().startswith("```")
            and lines[-1].strip() == "```"):
        return "\n".join(lines[1:-1]).strip()
    return value


def run_prompt(prompt: str) -> str:
    """Send ``prompt`` to the configured command and return its answer.

    Raises :class:`AiNotConfigured` when no command is configured and
    :class:`AiError` for a missing binary, a timeout, a non-zero exit
    or an empty answer. The prompt goes to STDIN; only STDOUT is used
    as the answer, so a command that logs to STDERR stays clean.
    """
    argv = command_argv()
    if not argv:
        raise AiNotConfigured(
            "No AI command configured. Set CK_AI_CMD to an external "
            "command that reads a prompt from STDIN and writes the "
            "answer to STDOUT (for example "
            "CK_AI_CMD='llm -m gpt-4o-mini'), or print the prompt "
            "with --print-prompt."
        )
    try:
        result = subprocess.run(
            argv,
            input=prompt,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_seconds(),
            check=False,
        )
    except FileNotFoundError as exc:
        raise AiError(
            f"AI command not found: {argv[0]!r} "
            f"(from {AI_COMMAND_ENV}).") from exc
    except subprocess.TimeoutExpired as exc:
        raise AiError(
            f"AI command timed out after {timeout_seconds():g}s "
            f"({AI_TIMEOUT_ENV} overrides the deadline).") from exc
    except OSError as exc:
        raise AiError(f"Cannot run the AI command: {exc}") from exc

    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "").strip()
        if len(detail) > _ERROR_DETAIL_LIMIT:
            detail = detail[:_ERROR_DETAIL_LIMIT] + "..."
        suffix = f": {detail}" if detail else ""
        raise AiError(
            f"AI command exited with code {result.returncode}{suffix}")
    answer = clean_answer(result.stdout or "")
    if not answer:
        raise AiError("AI command returned an empty answer.")
    return answer
