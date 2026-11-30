"""Interactive Plan session (``ck plan``, v0.16.0).

A line-oriented task manager for the CURRENT project's PLAN.md. It is
deliberately dependency-free (no curses): the whole session is
built from the same :class:`~cklib.core.ContextKeeper` operations the
individual commands use, so the TUI can never drift from the CLI.

Session grammar (case-insensitive verbs)::

    a <text>            add a new open task
    s <ID|uuid>         start (focus) a task — refuses to steal a focus
    f <ID|uuid>         switch focus (parks the previous focus as [~])
    d <ID|spec>         complete task(s); ranges/lists/UUIDs supported
    n <ID|uuid> <text>  append a timestamped process note
    r                   redraw
    h, help, ?          show the command help
    q, quit, exit       leave the session

Every mutation is followed by a full redraw. Errors (unknown ID, empty
title, focus conflict, I/O) are printed and the session CONTINUES, so
a typo never throws the user out. EOF (piped stdin / Ctrl-D) and
Ctrl-C leave cleanly with exit code 0.

The session reads through ``input_fn`` and writes through ``out``, so
tests drive it with a scripted list of lines without touching a real
terminal. The ``ck-plan> `` prompt is printed only on an interactive
TTY — piped runs stay byte-clean.
"""

from __future__ import annotations

import sys
from typing import Callable, Optional

from .config import PLACEHOLDER_MARKER
from .core import ContextKeeper, FocusExistsError
from .models import TaskStatus

PROMPT = "ck-plan> "

HELP_LINES = (
    "  a <text>            add a new task",
    "  s <ID|uuid>         start a task (refuses when another is focused)",
    "  f <ID|uuid>         switch focus (parks the previous focus)",
    "  d <ID|spec>         complete task(s): 3, 2-4, 1,3,5, uuid",
    "  n <ID|uuid> <text>  append a process note",
    "  r                   redraw",
    "  h, help, ?          this help",
    "  q, quit, exit       leave",
)


def render_plan(keeper: ContextKeeper) -> str:
    """Compact, pipe-friendly snapshot of the active plan."""
    tl = keeper._load_plan()
    tasks = list(tl.tasks)
    focus_id = keeper.current_focus_id()

    project = keeper.root.name if keeper.root is not None else "?"
    counts = {status: 0 for status in TaskStatus}
    for task in tasks:
        counts[task.status] += 1
    summary = (
        f"PLAN: {project} — {len(tasks)} task(s): "
        f"{counts[TaskStatus.FOCUSED]} focused, "
        f"{counts[TaskStatus.OPEN]} open, "
        f"{counts[TaskStatus.PAUSED]} paused"
    )
    lines = [summary]
    if not tasks:
        lines.append("  (empty plan — `a <text>` to add the first task)")
        return "\n".join(lines)
    for task in tasks:
        marker = task.status.canonical_marker
        uuid = f"  [#{task.uuid[:8]}]" if task.uuid else ""
        notes = ""
        if task.notes:
            notes = f"  ({len(task.notes)} note(s))"
        due = f"  @due({task.due})" if task.due else ""
        mark = "*" if task.id == focus_id else " "
        # The untouched `ck init` seed carries a structural marker inside
        # its title; never show it in the session (the first `a` replaces
        # that seed anyway).
        title = task.title.replace(PLACEHOLDER_MARKER, "").rstrip()
        lines.append(
            f"{mark}[{marker}] {task.id}. {title}{due}{notes}{uuid}")
    return "\n".join(lines)


def run_plan_session(
    keeper: ContextKeeper,
    *,
    input_fn: Optional[Callable[[str], str]] = None,
    out: Optional[Callable[[str], None]] = None,
    interactive: Optional[bool] = None,
) -> int:
    """Run the interactive plan loop; returns a process exit code.

    ``input_fn`` / ``out`` default to stdin/print and are injectable for
    tests. ``interactive`` defaults to ``sys.stdin.isatty()`` and only
    controls whether the prompt is printed.
    """
    ask = input_fn or input
    emit = out or print
    if interactive is None:
        try:
            interactive = sys.stdin.isatty()
        except (AttributeError, ValueError):
            interactive = False

    while True:
        try:
            emit(render_plan(keeper))
        except (ValueError, KeyError, OSError) as e:
            emit(f"ERROR: {e}")
            return 1

        try:
            raw = ask(PROMPT if interactive else "")
        except (EOFError, KeyboardInterrupt):
            if interactive:
                emit("")
            return 0
        line = (raw or "").strip()
        if not line:
            continue

        verb, _, rest = line.partition(" ")
        verb = verb.lower()
        rest = rest.strip()

        if verb in ("q", "quit", "exit"):
            return 0
        if verb in ("h", "help", "?"):
            emit("")
            for row in HELP_LINES:
                emit(row)
            continue
        if verb == "r":
            continue
        if verb == "a":
            if not rest:
                emit("usage: a <text>")
                continue
            try:
                new_id = keeper.add_task(rest)
            except (ValueError, KeyError, OSError) as e:
                emit(f"ERROR: {_error_text(e)}")
                continue
            emit(f"Added: {rest} (id={new_id})")
            continue
        if verb in ("s", "f"):
            _start(emit, keeper, verb, rest)
            continue
        if verb == "d":
            if not rest:
                emit("usage: d <ID|spec>")
                continue
            try:
                done_ids = keeper.done(rest)
            except (ValueError, KeyError, OSError) as e:
                emit(f"ERROR: {_error_text(e)}")
                continue
            emit(f"Completed: {', '.join(map(str, done_ids))}")
            continue
        if verb == "n":
            _note(emit, keeper, rest)
            continue

        emit(f"unknown command: {verb!r} — press h for help")


def _error_text(exc: BaseException) -> str:
    """User-facing error text (KeyError's repr quotes stripped)."""
    if isinstance(exc, KeyError) and exc.args:
        return str(exc.args[0])
    return str(exc)


def _start(emit, keeper: ContextKeeper, verb: str, token: str) -> None:
    if not token:
        emit(f"usage: {verb} <ID|uuid>")
        return
    task_id = keeper.resolve_task_ref(token)
    if task_id is None:
        emit(f"ERROR: Invalid task ID: {token!r}")
        return
    try:
        result = keeper.focus(task_id) if verb == "f" else keeper.start(task_id)
    except FocusExistsError as e:
        detail = f": {e.title}" if e.title else ""
        emit(
            f"ERROR: task #{e.task_id} is already focused{detail}. "
            f"Use `f {task_id}` to switch focus.")
        return
    except (ValueError, KeyError, OSError) as e:
        emit(f"ERROR: {_error_text(e)}")
        return
    if result.demoted_id is not None:
        emit(
            f"Focused: {result.title} "
            f"(paused #{result.demoted_id}: {result.demoted_title})")
    else:
        emit(f"Focused: {result.title}")


def _note(emit, keeper: ContextKeeper, rest: str) -> None:
    token, _, text = rest.partition(" ")
    if not token or not text.strip():
        emit("usage: n <ID|uuid> <text>")
        return
    task_id = keeper.resolve_task_ref(token)
    if task_id is None:
        emit(f"ERROR: Invalid task ID: {token!r}")
        return
    try:
        info = keeper.set_note(text.strip(), task_id=task_id)
    except (ValueError, KeyError, OSError) as e:
        emit(f"ERROR: {_error_text(e)}")
        return
    emit(f"Note saved for [{info['id']}]: {info['note']}")


__all__ = ["PROMPT", "HELP_LINES", "render_plan", "run_plan_session"]
