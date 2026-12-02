"""Command-line entry point and dispatcher for Context Keeper."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path
from typing import List, Optional

from . import ui
from .config import (
    LockTimeoutError,
    DEFAULT_PROMPT,
    SNAPSHOT_INSTALL_DIR,
    USER_INSTALL_PATH,
    VERSION,
    find_project_root,
)
from .core import (
    ContextKeeper,
    FocusExistsError,
    UpdateResult,
    _collapse_ids,
    is_standalone_install,
    maybe_notify_update_for,
)
from .parser import parse_due
from .models import CompletedTaskError
from .registry import RegistryCorruptError
from .sandbox import (
    SANDBOX_ACTIVE_ENV,
    active_sandbox_project,
    dev_context_active,
    emit_interceptor_banner_if_needed,
    enter_sandbox,
    exit_sandbox,
    is_dev_entrypoint,
    is_dev_mode,
    reject_dev_exit,
)


# ---------------------------------------------------------------------- #
# Grouped top-level help (dpx-style, v0.11.0)
# ---------------------------------------------------------------------- #
#
# The README Commands table is the CANONICAL spec: it carries the
# per-command detail (ranges, flags, edge cases) that this grouped help
# intentionally condenses away. The help is a quick-reference index
# grouped by intent, rendered with ONE global description column so the
# rows scan vertically.
#
# Alignment rule: within each group the longest command would set its
# own column, but a single GLOBAL column (max over all command forms,
# padded with a 2-space gap) keeps the eye moving in a straight line
# down the page.
_HELP_GROUPS: List[tuple] = [
    ("TASKS", [
        ("plan", "Interactive plan session (add/start/focus/done/note)"),
        ("add <text> [--due DATE]",
         "Add a task (optional deadline: @due marker)"),
        ("start <ID>", "Focus a task (0 resets; refuses to steal focus)"),
        ("focus <ID>", "Switch focus: pause the current task ([~])"),
        ("done <ID|spec>", "Mark task(s) done -> HISTORY.md"),
        ("delete <ID|spec>", "Delete a task (alias: rm)"),
        ("move <ID> <pos>", "Move a task"),
        ("swap <ID1> <ID2>", "Swap two tasks"),
        ("reorder <ID...>", "Set task order"),
    ]),
    ("NOTES", [
        ("note <text>", "Append a process note to the active task"),
        ("notes", "List active process notes"),
        ("desc <ID> [text]", "Show / set the task's multiline "
                             "description (--stdin / --clear)"),
    ]),
    ("VIEW", [
        ("st", "Status: Focus / Next / Paused / last history"),
        ("st --history N", "Show the last N completed entries"),
        ("list [project]", "Print task list (pipe-friendly)"),
        ("notify --check", "Due-date check for cron (exit 1 when due)"),
        ("dashboard [-v]", "Cross-project dashboard"),
        ("export", "Assemble AI context (PLAN+HISTORY+git log) on STDOUT"),
        ("summarize", "AI status digest (external command via CK_AI_CMD)"),
        ("suggest", "AI-drafted commit message (--note: process note)"),
        ("prompt [--role R]",
         "Print the AI system prompt (--install: write .ck/prompt.md)"),
        ("diff [--stat]", "Plan changes since the last save commit"),
        ("undo", "Undo the last ck save (journal entry + commit)"),
    ]),
    ("SAVE", [
        ("save", "Checkpoint to JOURNAL.md + optional local git commit"),
        ("edit", "Open PLAN.md in editor"),
        ("log [--all]", "View HISTORY.md (all archives with --all)"),
    ]),
    ("SPACES (GLOBAL CONTEXTS)", [
        ("space list", "List all spaces"),
        ("space aliases", "List space aliases"),
        ("space alias <a> <space>",
         "Add a space alias (ck <alias> … like ck <space> …)"),
        ("space unalias <a>", "Remove a space alias"),
        ("space create <n>", "Create a new space"),
        ("space rename <o> <n>", "Rename a space"),
        ("space move <n> <pos>", "Move a space"),
        ("space swap <a> <b>", "Swap two spaces"),
        ("space reorder", "Normalize space order"),
        ("space delete <n>", "Delete a space and its notes"),
        ("<space> move|swap|reorder",
         "Reorder tasks inside a space or daily journal"),
        ("today [<command>]", "Daily journal (default: list)"),
        ("today init", "Initialize the daily journal"),
        ("today migrate [--name]",
         "Rename a legacy 'today' space"),
        ("week|month|year [<command>]",
         "Period journal: ISO week / month / year (default: list)"),
        ("week|month|year init",
         "Initialize the period journal"),
        ("<space> <command>",
         "Run any task command against a space (local / remote / "
         "<name>), or through its alias"),
        ("delete -s <space|alias>",
         "Delete tasks from a space: ID, range (1-4), list (1 3 5)"),
    ]),
    ("PROJECTS", [
        ("link [list|add|rm]",
         "Link projects/spaces; --share mirrors add/done"),
        ("init [--register]", "Initialize a project locally"),
        ("migrate [--apply]", "Upgrade a legacy project to v0.13.0 "
                              "(dry-run by default)"),
        ("migrate --spaces [--apply]",
         "Migrate global spaces to the v0.13 format (dry-run by "
         "default)"),
        ("migrate --all [--apply]",
         "Migrate spaces + every registered project (dry-run by "
         "default)"),
        ("register", "Add project to global registry"),
        ("unregister", "Remove project from registry"),
        ("prune", "Purge missing projects"),
    ]),
    ("SHELL", [
        ("completion <sh>", "Print completion script (bash | zsh)"),
    ]),
    ("SELF", [
        ("info", "Installation diagnostics"),
        ("install", "Install to ~/.local/bin"),
        ("uninstall", "Remove installed files"),
        ("update", "Self-update from git"),
    ]),
    ("DEV", [
        ("dev setup", "Build sandbox mock environment"),
        ("dev emulate", "History rotation stress emulator"),
        ("dev clean", "Clean the sandbox (alias: sandbox clean)"),
    ]),
    ("SHORTHANDS", [
        ("-l, --list", "Same as st -l"),
        ("-e, --edit", "Same as st -e"),
        ("-g, --global", "Same as st -g"),
    ]),
    ("OPTIONS", [
        ("-h, --help", "Show this help"),
        ("-v, --version", "Show version"),
    ]),
]


def _help_color_enabled(stream=None) -> bool:
    """Color decision for the help screen only.

    Help deliberately follows the documentation convention (plain when
    piped) instead of the CLI always-color badge policy: ``ck -h >
    file`` must stay escape-free. ``NO_COLOR`` wins over everything,
    ``FORCE_COLOR`` forces color for captures, and otherwise color is
    enabled only for a TTY.
    """
    if os.environ.get("NO_COLOR"):
        return False
    forced = (os.environ.get("FORCE_COLOR")
              or os.environ.get("CLICOLOR_FORCE") or "").strip().lower()
    if forced and forced not in ("0", "false", "no", "off"):
        return True
    target = stream if stream is not None else sys.stdout
    try:
        return bool(target.isatty())
    except (AttributeError, OSError):
        return False


def render_help(*, color: Optional[bool] = None, stream=None) -> str:
    """The grouped ``ck -h`` screen (see :data:`HELP_TEXT`).

    ``color=None`` auto-detects per :func:`_help_color_enabled`;
    ``color=False`` is the canonical plain layout stored in
    :data:`HELP_TEXT`. Styling wraps only the token — the command
    padding is computed on the plain name, so ANSI escapes never
    shift the description column.
    """
    if color is None:
        color = _help_color_enabled(stream)
    p = ui.Palette(color)
    entries = [entry for _name, rows in _HELP_GROUPS for entry in rows]
    width = max(len(command) for command, _desc in entries)
    column = width + 2
    lines = [
        p.paint("--- CK - Context Keeper ---", ui.BOLD),
        'Minimalist Unix-way "external memory" for developers',
        "",
        p.paint("USAGE:", ui.BOLD_CYAN),
        "    ck <command> [options]",
        "    ck <space> <command> [options]",
    ]
    for group_name, rows in _HELP_GROUPS:
        lines.append("")
        lines.append(p.paint(f"{group_name}:", ui.BOLD_CYAN))
        for command, desc in rows:
            pad = " " * (column - len(command))
            lines.append(
                f"    {p.paint(command, ui.BOLD_GREEN)}{pad}{desc}")
    return "\n".join(lines) + "\n"


HELP_TEXT = render_help(color=False)


# Commands that may print a non-blocking update notice to stderr.
# MUTATIVE flows only (explicit user-initiated state changes):
# read-only / diagnostic commands (st, list, dashboard, info, log,
# help, version) must answer instantly — no network probes, no
# git subprocesses on their execution path.
_NOTIFIER_COMMANDS = frozenset({"done", "save"})

# Commands that REQUIRE a resolvable local project root: all mutative
# flows plus the editor launches. Global commands (dashboard / register
# / unregister / prune) operate purely on registry state, and the read
# commands (st / list) fall back to the global registry tier by design
# — all three groups stay usable even when the working directory is
# dangling (the keeper is rootless there, not broken).
_LOCAL_ONLY_COMMANDS = frozenset({
    "init", "start", "done", "add", "note", "notes", "desc", "notify",
    "save", "edit", "log", "export", "summarize", "suggest", "link",
    "plan",
})
# ``delete`` / ``rm`` are deliberately NOT local-only: with
# ``-s <space>`` they mutate a GLOBAL space and must work even when
# no project is bound. The default (project) path still reports the
# standard "No active project found" error from the core guard.
# `ck space …` is GLOBAL (it operates purely on ~/.config/ck/spaces/),
# so it is deliberately NOT in _LOCAL_ONLY_COMMANDS — the management
# layer must work from any directory, including a dangling one.

# User-facing message shown when a local command runs from a working
# directory whose descriptor is gone (rootless keeper).
# Plain TEXT (no literal badge): rendered through ``notice()`` so the
# ``[!]`` token is styled and NO_COLOR still suppresses it. Built LAZILY
# because the colour decision must be taken at call time — the
# environment can change between import and dispatch.
_NO_ROOT_TEXT = (
    "Not in a valid project directory. "
    "cd into your project (or use a global command: ck st -g)."
)


def _no_root_message() -> str:
    """The rootless-cwd guidance line, with a styled ``[!]`` badge."""
    return ui.notice(ui.WARN, _NO_ROOT_TEXT)


def build_parser() -> "argparse.ArgumentParser":
    """Build the top-level argument parser with subcommands.

    ``argparse`` is imported lazily: the legacy positional dispatch
    (the hot path for every known command) never needs it, keeping
    read-only invocations startup-light.
    """
    import argparse

    class _CkParser(argparse.ArgumentParser):
        """Parser with a one-line unknown-command error.

        The stock argparse wording inlines EVERY registered command
        (``invalid choice: 'status' (choose from init, st, ...``).
        That line overflows an 80-column terminal, and the wrapped
        tail (``... dev, s`` = the first character of ``sandbox``)
        reads like a stray one-letter alias. Name just the offending
        command and point at the help text instead; exit code 2 is
        unchanged.
        """

        def error(self, message: str) -> None:
            prefix = "argument <command>: invalid choice: "
            if message.startswith(prefix):
                bad = message[len(prefix):].split(" (choose from", 1)[0]
                self.print_usage(sys.stderr)
                self.exit(
                    2,
                    f"{self.prog}: error: unknown command {bad} "
                    f"(run `{self.prog} --help` for the full list)\n",
                )
            super().error(message)

    parser = _CkParser(
        prog="ck",
        description="Context Keeper CLI",
        add_help=False,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("-v", "--version", action="store_true",
                        help="Show version and exit")
    parser.add_argument("-h", "--help", action="store_true",
                        help="Show help and exit")

    sub = parser.add_subparsers(dest="command", metavar="<command>")

    p_init = sub.add_parser(
        "init", help="Initialize .ck/ locally (use --register for global registration)"
    )
    p_init.add_argument(
        "--register", action="store_true",
        help="Also register the project in the global registry",
    )

    p_migrate = sub.add_parser(
        "migrate",
        help="Upgrade a legacy (.ck/state.json) project to the "
             "v0.13.0 split layout (dry-run preview by default)",
    )
    p_migrate.add_argument(
        "--apply", action="store_true",
        help="Apply the migration (writes a .ck_backup_<version>/ "
             "backup first)",
    )
    p_migrate.add_argument(
        "--dry-run", dest="dry_run", action="store_true",
        help="Preview only (the default; mutually exclusive with "
             "--apply)",
    )
    p_migrate.add_argument(
        "--spaces", action="store_true",
        help="Migrate the GLOBAL spaces (~/.config/ck/spaces/) to the "
             "v0.13 format instead of the current project",
    )
    p_migrate.add_argument(
        "--all", action="store_true",
        help="Migrate the global spaces AND every project registered "
             "in projects.json",
    )
    p_migrate.add_argument(
        "-y", "--yes", dest="assume_yes", action="store_true",
        help="Accepted with --apply as a no-op confirmation alias",
    )

    p_st = sub.add_parser(
        "st",
        help="Status of current project (-l: list tasks, -e: edit plan, "
             "-g: global dashboard)",
    )
    p_st.add_argument("-l", "--list", dest="list_tasks", action="store_true",
                      help="Print the task list (same as `ck list`)")
    p_st.add_argument("-e", "--edit", dest="edit", action="store_true",
                      help="Open PLAN.md in your editor (same as `ck edit`)")
    p_st.add_argument("-g", "--global", dest="global_dash", action="store_true",
                      help="Show the global dashboard (same as `ck dashboard`)")
    p_st.add_argument("--all", action="store_true", help="Include full PLAN.md")
    p_st.add_argument(
        "--history", type=int, default=None, metavar="N",
        help="Show the last N completed entries from HISTORY.md "
             "(default 3; PLAN.md holds active tasks only)")
    p_st.add_argument(
        "project_name", nargs="?", default=None,
        help="Registered project to show (default: the current "
             "project; outside every project `ck st` names the "
             "single nested project or lists the choices)")

    p_dash = sub.add_parser(
        "dashboard",
        help="Cross-project dashboard (compact table; -v for block view)",
    )
    p_dash.add_argument("-v", "--verbose", dest="verbose", action="store_true",
                        help="Block view: full triad context per project")

    p_list = sub.add_parser(
        "list", help="Print the task list to STDOUT")
    p_list.add_argument(
        "project_name", nargs="?", default=None,
        help="Registered project to list (default: the current project)")

    p_start = sub.add_parser("start", help="Focus a task (0 resets focus)")
    p_start.add_argument(
        "task_id", type=int,
        help="Task ID to focus; 0 resets focus (demoted task is reported)")
    p_start.add_argument(
        "--no-input", dest="no_input", action="store_true",
        help="Never prompt for a note on focus loss (non-interactive)")
    p_start.add_argument(
        "-y", "--yes", dest="assume_yes", action="store_true",
        help="Assume 'yes' at the note prompt (asks only for the text)")

    p_focus = sub.add_parser(
        "focus",
        help="Switch focus: pause the current task ([~]) and focus "
             "another (0 resets)")
    p_focus.add_argument(
        "task_id", type=int,
        help="Task ID to focus; 0 resets focus (focused task returns "
             "to open, never paused)")
    p_focus.add_argument(
        "--no-input", dest="no_input", action="store_true",
        help="Never prompt for a note on focus loss (non-interactive)")
    p_focus.add_argument(
        "-y", "--yes", dest="assume_yes", action="store_true",
        help="Assume 'yes' at the note prompt (asks only for the text)")

    p_done = sub.add_parser(
        "done",
        help="Mark task(s) done (bare `ck done` completes the "
             "current focus)")
    p_done.add_argument(
        "spec", nargs="?", default="",
        help="Task ID, range, or list (e.g. 3, 2-4); omitted = the "
             "currently focused task")
    p_done.add_argument(
        "--share", dest="share", action="store_true",
        help="Also complete exact-title copies in every linked target")

    p_delete = sub.add_parser(
        "delete", aliases=["rm"],
        help="Permanently remove a task from PLAN.md (re-indexes the "
             "remaining IDs)")
    p_delete.add_argument(
        "task_id", nargs="?", default=None,
        help="Task ID to delete (numbers only; whole spaces are "
             "deleted with `ck space delete <name>`)")
    p_delete.add_argument(
        "-s", "--space", dest="space", default=None, metavar="SPACE",
        help="Delete the task from this global space instead of the "
             "active project (`project` targets the project explicitly)")
    p_delete.add_argument(
        "-f", "--force", dest="force", action="store_true",
        help="Skip the [y/N] confirmation prompt (automation)")

    p_add = sub.add_parser("add", help="Add a new task")
    p_add.add_argument("text", nargs="+", help="Task text")
    p_add.add_argument(
        "--due", default=None, metavar="YYYY-MM-DD",
        help="Attach a deadline: stored as the trailing "
             "@due(YYYY-MM-DD) marker on the task line")
    p_add.add_argument(
        "--share", dest="share", action="store_true",
        help="Mirror the task into every linked project/space")

    sub.add_parser(
        "plan", help="Interactive plan session: add / start / focus / "
                     "done / note from one prompt")

    p_link = sub.add_parser(
        "link", help="Link the project with projects/spaces "
                     "(shared tasks via `add`/`done --share`)")
    link_sub = p_link.add_subparsers(dest="link_action")
    link_sub.add_parser("list", help="List linked targets")
    p_link_add = link_sub.add_parser(
        "add", help="Link a space or registered project (bidirectional "
                    "for projects)")
    p_link_add.add_argument(
        "targets", nargs="+", metavar="target",
        help="space name, registered project, or space:<n> / project:<n>")
    p_link_rm = link_sub.add_parser(
        "rm", aliases=["remove"], help="Remove a link")
    p_link_rm.add_argument(
        "targets", nargs="+", metavar="target", help="Linked target")
    sub.add_parser(
        "move",
        help="Move a pending/active task to a position (or top/bottom)")
    sub.add_parser(
        "swap",
        help="Exchange the positions of two pending/active tasks")
    sub.add_parser(
        "reorder",
        help="Set the relative order of pending/active tasks; prints "
             "the new order plus the refreshed sprint view")

    p_note = sub.add_parser(
        "note", help="Append a process note to a task")
    p_note.add_argument("text", nargs="*", help="Note text")
    p_note.add_argument(
        "--clear", action="store_true",
        help="Remove every note from the target task")
    p_note.add_argument(
        "--list", action="store_true", dest="list_notes",
        help="List the target task's notes with timestamps")

    sub.add_parser(
        "notes", help="List all active process notes (focus + paused)")

    p_desc = sub.add_parser(
        "desc", help="Show or set a task's multiline description "
                     "(stored inline in PLAN.md as `> text` lines)")
    p_desc.add_argument("task_id", type=int, help="Task ID")
    p_desc.add_argument(
        "text", nargs="*", help="New description (omit to show; an "
        "empty --stdin value clears it)")
    p_desc.add_argument(
        "--stdin", dest="stdin_mode", action="store_true",
        help="Read the (multi-line) description from STDIN")
    p_desc.add_argument(
        "--clear", action="store_true",
        help="Remove the task's description")

    p_notify = sub.add_parser(
        "notify", help="Deadline checks for cron (quiet; exit 1 when due)")
    p_notify.add_argument(
        "--check", action="store_true",
        help="Print due/overdue tasks; exit 0 clean, 1 when due")
    p_notify.add_argument(
        "--spaces", action="store_true",
        help="Check GLOBAL SPACES instead of the active project")
    p_notify.add_argument(
        "--all", action="store_true",
        help="Check the project AND every global space")

    sub.add_parser(
        "save", help="Checkpoint to HISTORY.md + optional local commit "
                     "(does not complete the task; use `ck done`)")
    sub.add_parser("edit", help="Open PLAN.md in $EDITOR")
    p_log = sub.add_parser(
        "log", help="Open HISTORY.md in $EDITOR (--all: view the "
        "full archive history)"
    )
    p_log.add_argument(
        "--all", action="store_true",
        help="View the full history: every rotation archive (.md.gz "
             "decompressed / legacy .md.bak, oldest first) followed by "
             "the current HISTORY.md",
    )
    p_export = sub.add_parser(
        "export",
        help="Assemble project context (PLAN.md + HISTORY.md + recent "
             "git commits) as clean Markdown on STDOUT",
    )
    p_export.add_argument(
        "--task", type=int, default=None, metavar="ID",
        help="Export ONE task: its line, status and notes (looked up "
             "in PLAN.md by ID, then positionally in HISTORY.md; "
             "1 = oldest history entry)",
    )
    p_export.add_argument(
        "--with-errors", dest="with_errors", action="store_true",
        help="Append the latest error logs (*.log / *.err) found in "
             "airlock/ and tests/ under the project root",
    )
    p_prompt = sub.add_parser(
        "prompt",
        help="Print the AI system prompt for an assistant (--role "
             "architect|reviewer|maintainer; --install writes "
             ".ck/prompt.md)")
    p_prompt.add_argument(
        "--role", choices=["architect", "reviewer", "maintainer"],
        default=None,
        help="Role-specific prompt instead of the default engineer "
             "prompt")
    p_prompt.add_argument(
        "--install", action="store_true",
        help="Write the selected prompt to .ck/prompt.md instead of "
             "printing it")
    p_prompt.add_argument(
        "--force", action="store_true",
        help="With --install: overwrite a .ck/prompt.md that differs "
             "from the requested prompt")
    p_summarize = sub.add_parser(
        "summarize",
        help="AI status digest of the project (external command via "
             "CK_AI_CMD; --print-prompt skips the model)")
    p_summarize.add_argument(
        "--print-prompt", dest="print_prompt", action="store_true",
        help="Print the assembled prompt instead of invoking the AI "
             "command")
    p_suggest = sub.add_parser(
        "suggest",
        help="AI-drafted commit message (--note: a process note for the "
             "active task; --print-prompt skips the model)")
    p_suggest.add_argument(
        "--note", action="store_true",
        help="Draft a process note for the active task instead of a "
             "commit message")
    p_suggest.add_argument(
        "--print-prompt", dest="print_prompt", action="store_true",
        help="Print the assembled prompt instead of invoking the AI "
             "command")
    p_diff = sub.add_parser(
        "diff", help="Show .ck/PLAN.md (and ck artifact) changes since "
        "the last save commit (--stat: compact)")
    p_diff.add_argument(
        "--stat", action="store_true",
        help="Compact --stat summary instead of the full diff")
    sub.add_parser(
        "undo", help="Undo the last `ck save`: drop its journal entry "
        "and revert its commit (ck artifacts only, never pushes)")
    sub.add_parser("info", help="Show installation diagnostics")

    p_completion = sub.add_parser(
        "completion",
        help="Print a shell completion script (bash|zsh) to STDOUT")
    p_completion.add_argument(
        "shell", nargs="?", choices=["bash", "zsh"],
        help="Shell to generate completion for")
    p_completion.add_argument(
        "--list-projects", dest="list_projects", action="store_true",
        help="Internal: print registered project names one per line "
             "(used by the generated completion scripts)")
    p_completion.add_argument(
        "--list-spaces", dest="list_spaces", action="store_true",
        help="Internal: print space names in the persisted sequence one "
             "per line (used by the generated completion scripts)")

    p_space = sub.add_parser(
        "space", help="Manage global spaces (list/create/rename/delete)")
    space_sub = p_space.add_subparsers(dest="space_action")
    space_sub.add_parser("list", help="List spaces + the active project")
    p_screate = space_sub.add_parser(
        "create", help="Create a new space")
    p_screate.add_argument("name", help="Space name (no spaces/slashes)")
    p_srename = space_sub.add_parser("rename", help="Rename a space")
    p_srename.add_argument("old_name", help="Existing space name")
    p_srename.add_argument("new_name", help="New space name")
    p_sdelete = space_sub.add_parser(
        "delete", help="Permanently delete a space and its notes")
    p_sdelete.add_argument("name", help="Space name")
    p_sdelete.add_argument(
        "-y", "--yes", "--force", dest="assume_yes", action="store_true",
        help="Skip the confirmation prompt (for automation)")
    p_salias = space_sub.add_parser(
        "alias", help="Add a space alias (ck <alias> … like ck <space> …)")
    p_salias.add_argument("alias", help="Short alias name")
    p_salias.add_argument("target", help="Existing space to point at")
    space_sub.add_parser("aliases", help="List space aliases")
    p_sunalias = space_sub.add_parser(
        "unalias", help="Remove a space alias")
    p_sunalias.add_argument("alias", help="Alias to remove")

    p_reg = sub.add_parser("register", help="Register a project globally")
    p_reg.add_argument("-n", "--name", default=None,
                       help="Display name (default: folder name)")
    p_reg.add_argument("--path", default=None,
                       help="Project path (default: current directory)")

    p_unreg = sub.add_parser("unregister", help="Unregister a project")
    p_unreg.add_argument("--path", default=None,
                         help="Project path to unregister")
    p_unreg.add_argument("name", nargs="?", default=None,
                         help="Project name to unregister")

    sub.add_parser("prune", help="Drop entries whose folders no longer exist")
    p_install = sub.add_parser(
        "install",
        help=f"Copy ck to {USER_INSTALL_PATH} "
             "(physical copy, no symlink)")
    p_install.add_argument(
        "--dev", action="store_true",
        help="Deprecated: dev mode runs via ./ck-dev from the checkout "
             "(no global dev entrypoint is installed)",
    )
    sub.add_parser(
        "uninstall",
        help="Remove the installed ck copy and legacy dev entrypoint")
    sub.add_parser(
        "update",
        help="Self-update: git pull --ff-only for checkouts, "
             "in-place install.sh refresh for standalone installs")
    sub.add_parser("help", help="Show this help")
    sub.add_parser(
        "exit",
        help="Dev entrypoint only: warns that a top-level exit cannot "
             "close an active subshell (exit code 1)")

    p_dev = sub.add_parser("dev", help="Dev-mode sandbox utilities")
    dev_sub = p_dev.add_subparsers(dest="dev_command", metavar="<action>")
    dev_sub.add_parser(
        "setup",
        help="Build an isolated mock environment in .sandbox/ "
             "(bulk test data generation)",
    )
    dev_sub.add_parser("clean", help="Remove the .sandbox/ directory")
    dev_sub.add_parser(
        "emulate",
        help="Interactive history-rotation stress emulator "
             "(sandbox only)",
    )

    p_sandbox = sub.add_parser(
        "sandbox",
        help="Sandbox environment utilities (setup/clean)",
    )
    sandbox_sub = p_sandbox.add_subparsers(
        dest="sandbox_action", metavar="<action>")
    sandbox_sub.add_parser(
        "setup",
        help="Build an isolated mock environment in .sandbox/ "
             "(bulk test data generation)",
    )
    sandbox_sub.add_parser(
        "clean", help="Remove the .sandbox/ directory",
    )

    return parser


# Legacy positional parser (for backward compatibility with old ck
# invocations like `ck add foo bar`).
_LEGACY_CHOICES = (
    "init", "st", "dashboard", "start", "focus", "done", "add", "note",
    "notes", "desc", "notify", "save", "edit", "log", "install",
    "uninstall", "update",
    "help", "list", "register", "unregister", "prune", "info",
    "move", "swap", "reorder", "migrate",
    "delete", "rm", "link", "plan",
    "local", "remote", "today", "week", "month", "year", "space",
    "completion",
    "dev", "sandbox", "ck-clean",
    "export", "summarize", "suggest", "diff", "undo", "prompt",
)

# Space-routed actions: `ck <space> <action> [...]` dispatches to
# the space's Markdown file for ANY space — the built-in defaults
# (local / remote) or any file discovered in
# ~/.config/ck/spaces/ (dynamic spaces).
_SPACE_ACTIONS = frozenset({
    "add", "list", "done", "focus", "start", "move", "swap", "reorder",
    "note", "notes", "st", "status", "edit", "dashboard",
})

# Flags each SPACE ACTION accepts (keyed by the action, not by the
# space name — `local`, `remote` and every dynamic space share one
# table). Mirrors the project flag sets in ``_LEGACY_FLAGS``:
# ``st``/``status`` carry the same three view shorthands as
# ``ck st`` (documented for projects in :data:`_STATUS_SHORTCUTS`),
# and ``dashboard`` carries the verbose switch. Every other space
# action takes no flags at all, so a stray ``-x`` is reported as an
# error instead of being swallowed into task text.
_SPACE_ACTION_FLAGS: dict[str, frozenset] = {
    "add": frozenset({"--due"}),
    "st": frozenset({"-l", "--list", "-e", "--edit", "-g", "--global"}),
    "status": frozenset({"-l", "--list", "-e", "--edit",
                         "-g", "--global"}),
    "note": frozenset({"--clear", "--list"}),
    "dashboard": frozenset({"-v", "--verbose"}),
    "move": frozenset(),
    "swap": frozenset(),
    "reorder": frozenset(),
}

# Flags each SPACE MANAGEMENT action accepts (``ck space …``).
# Only the irreversible ``delete`` takes a bypass flag; the others
# reject every flag so a typo can never be swallowed silently.
_SPACE_MGMT_FLAGS: dict[str, frozenset] = {
    "delete": frozenset({"-y", "--yes", "--force", "-f"}),
    "alias": frozenset(),
    "aliases": frozenset(),
    "unalias": frozenset(),
}

# Head tokens that are real commands. The built-in space names are
# EXCLUDED: `ck local …` / `ck remote …` route through the space
# dispatcher (uniformly with every dynamic space) instead of the
# generic command dispatch.
_COMMAND_HEADS = frozenset(_LEGACY_CHOICES) - {
    "local", "remote", "today", "week", "month", "year",
}

# Top-level shorthands for the ``st`` view flags: ``ck -l`` is an
# exact synonym for ``ck st -l``, ``ck -e`` for ``ck st -e`` and
# ``ck -g`` for ``ck st -g``. They are TRANSLATED to the canonical
# form (never dispatched separately) so both spellings always share
# one code path and cannot drift apart.
_STATUS_SHORTCUTS = frozenset({"-l", "--list", "-e", "--edit",
                               "-g", "--global"})

# Flags each legacy command accepts. Anything else starting with "-"
# is reported as an error instead of being silently swallowed into
# task text / ignored.
_LEGACY_FLAGS: dict[str, frozenset] = {
    "init": frozenset({"--register"}),
    "st": frozenset({"-l", "--list", "-e", "--edit", "-g", "--global",
                     "--all", "--history"}),
    "dashboard": frozenset({"-v", "--verbose"}),
    "list": frozenset(),
    "start": frozenset({"--no-input", "-y", "--yes"}),
    "focus": frozenset({"--no-input", "-y", "--yes"}),
    "done": frozenset({"--share"}),
    "add": frozenset({"--due", "--share"}),
    "move": frozenset(),
    "swap": frozenset(),
    "reorder": frozenset(),
    "delete": frozenset({"-f", "--force", "-s", "--space"}),
    "rm": frozenset({"-f", "--force", "-s", "--space"}),
    "note": frozenset({"--clear", "--list"}),
    "notes": frozenset(),
    "desc": frozenset({"--stdin", "--clear"}),
    "notify": frozenset({"--check", "--spaces", "--all"}),
    "save": frozenset(),
    "edit": frozenset(),
    "log": frozenset({"--all"}),
    "export": frozenset({"--task", "--with-errors"}),
    "prompt": frozenset({"--role", "--install", "--force"}),
    "summarize": frozenset({"--print-prompt"}),
    "suggest": frozenset({"--note", "--print-prompt"}),
    "diff": frozenset({"--stat"}),
    "undo": frozenset({"-y", "--yes"}),
    "info": frozenset(),
    "register": frozenset({"-n", "--name", "--path"}),
    "unregister": frozenset({"--path"}),
    "prune": frozenset(),
    "migrate": frozenset({"--apply", "--dry-run", "-y", "--yes",
                          "--spaces", "--all"}),
    "local": frozenset(),
    "remote": frozenset(),
    "today": frozenset(),
    "week": frozenset(),
    "month": frozenset(),
    "year": frozenset(),
    "completion": frozenset({"--list-projects", "--list-spaces"}),
    "link": frozenset(),
    "plan": frozenset(),
    "install": frozenset({"--dev"}),
    "uninstall": frozenset(),
    "update": frozenset(),
    "help": frozenset(),
    "dev": frozenset(),
    "sandbox": frozenset(),
    "ck-clean": frozenset(),
}


def _reject_unknown_flags(cmd: str, rest: List[str],
                          *,
                          allowed: Optional[frozenset] = None
                          ) -> Optional[List[str]]:
    """Validate legacy flags for ``cmd``.

    Returns the argument list with the ``--`` escape marker removed,
    or None (after printing an error) when an unknown flag appears.
    A literal ``--`` marks everything after it as positional text —
    e.g. ``ck add -- --not-a-flag``.

    ``allowed`` overrides the ``_LEGACY_FLAGS`` lookup for callers
    whose flag set is decided per INVOCATION rather than per
    command name — the space dispatcher validates against the
    ACTION's table, since ``ck local st -l`` is valid while
    ``ck local add -l`` is not. When it is None the command's own
    entry is used, exactly as before.
    """
    if allowed is None:
        allowed = _LEGACY_FLAGS.get(cmd, frozenset())
    out: list[str] = []
    positional_only = False
    for tok in rest:
        if positional_only:
            out.append(tok)
            continue
        if tok == "--":
            positional_only = True
            continue
        if tok.startswith("-") and tok != "-":
            # Long options with an inline value (`--space=work`) are
            # validated against the flag name, exactly like the
            # separated form (`--space work`).
            flag_name = tok.split("=", 1)[0] if tok.startswith("--") else tok
            if flag_name not in allowed:
                _print_error(
                    f"ERROR: Unknown flag for `ck {cmd}`: {tok}\n"
                    f"   Run `ck --help` for usage."
                )
                return None
            out.append(tok)
        else:
            out.append(tok)
    return out


def _validate_space_route(space: str) -> Optional[int]:
    """Enforce STRICT space routing before any write or lock.

    ``ck <name> <command>`` addresses SPACES ONLY:

    1. an existing space file (or a built-in default) proceeds;
    2. a registered project name/path basename is refused with an
       actionable hint (``ck list <name>`` / ``cd <path> && ck …``);
    3. anything else is an unknown space.

    Branches 2 and 3 return exit code 1 and print to STDERR. They run
    before :func:`_run_space_command`, so a rejected invocation never
    creates a ``*.lock`` file, mutates ``spaces_order`` or emits
    ``[ok]``.
    """
    from . import spaces

    if spaces.is_valid_space(space):
        return None

    project = spaces.registered_project_for(space)
    if project is not None:
        print(ui.notice(
            ui.ERR,
            f"'{space}' is a registered project, not a space."),
            file=sys.stderr)
        print(ui.notice(
            ui.INFO,
            f"Use 'ck list {space}' to view its tasks, or "
            f"`cd {project.path} && ck <command>` to operate on it."),
            file=sys.stderr)
        return 1

    available = ", ".join(spaces.space_order())
    print(ui.notice(ui.ERR, f"Unknown space: '{space}'."),
          file=sys.stderr)
    print(ui.notice(ui.INFO, f"Available spaces: {available}."),
          file=sys.stderr)
    return 1


def _dispatch_space(space: str, rest: List[str]) -> int:
    """Run a space command with the shared CLI error translation.

    Space commands are dispatched from two sites (the dynamic
    routing in :func:`_dispatch` and the legacy positional path in
    :func:`_legacy_dispatch`); this wrapper gives both the same
    fail-closed error handling as every other command: domain
    errors (unknown task ID, bad spec, missing space) print a clean
    ``ERROR:`` line and exit 2 instead of raising a traceback.
    """
    # SPACE ALIASES (v0.14.4): a user-defined alias resolves to its
    # canonical space at this single routing entry, so every
    # ``ck <alias> <command>`` behaves exactly like spelling the
    # space out. Non-alias names pass through untouched.
    from . import spaces_aliases
    canonical = spaces_aliases.resolve_space_alias(space)
    if canonical is not None:
        space = canonical
    route_error = _validate_space_route(space)
    if route_error is not None:
        return route_error
    try:
        return _run_space_command(space, rest)
    except KeyError as e:
        _print_error(f"ERROR: {e}")
        return 2
    except ValueError as e:
        _print_error(f"ERROR: {e}")
        return 2
    except (LockTimeoutError, RegistryCorruptError) as e:
        # Fail-closed concurrency / data-integrity guards: surface a
        # clean diagnostic instead of an unlocked write or a wipe.
        _print_error(f"ERROR: {e}")
        return 3
    except EOFError:
        # Non-interactive stdin (piped / /dev/null / Ctrl-D) on an
        # interactive prompt — abort cleanly instead of a traceback.
        _print_error("ERROR: Non-interactive input: command aborted.")
        return 4
    except UnicodeDecodeError as e:
        # Non-UTF-8 space file reads.
        _print_error(f"ERROR: Cannot decode file contents as UTF-8: {e}")
        return 4
    except OSError as e:
        # Unreadable files, permission errors, …
        _print_error(f"ERROR: I/O error: {e}")
        return 4


def _space_routed_command(raw: List[str]) -> Optional[str]:
    """Space name when ``raw`` is a ``ck <space> <action>`` invocation.

    DYNAMIC SPACE ROUTING: ``ck <space> <action>`` routes to the
    space's Markdown file whenever the head token is NOT a known
    command (or is a built-in space name) and the second token is a
    space action (``add`` / ``list`` / ``done`` / ``focus`` /
    ``move`` / ``swap`` / ``reorder`` / ``note``). The space itself
    must be a built-in default
    (``local`` / ``remote`` / ``today``) or an EXISTING file in
    ``~/.config/ck/spaces/``. STRICT routing (v0.9.3) validates the
    target in :func:`_dispatch_space`: a registered project or an
    unknown name is refused before any lock/write, so a project can
    never be mistaken for a space.

    Returns None for every non-space invocation so command dispatch
    is completely unaffected.
    """
    if len(raw) < 2 or raw[1] not in _SPACE_ACTIONS:
        return None
    head = raw[0]
    if head.startswith("-") or head in _COMMAND_HEADS:
        return None
    # Daily/period journals (``today`` / ``week`` / ``month`` /
    # ``year``) have daily-specific routing (init / migrate / rollover /
    # save-log refusals), so they are handled by ``_run_daily_command``
    # in the legacy dispatcher instead of the generic space path.
    from . import spaces
    if head in spaces.DAILY_SPACES:
        return None
    return spaces.routable_space_name(head)


def _prompt_note_before_switch(ck: ContextKeeper, *, no_input: bool = False,
                               assume_yes: bool = False) -> None:
    """Interactive note prompt before a focus switch demotes a task.

    When the currently focused task has NO process note and stdin
    AND stdout are interactive TTYs, ask:

        Task #<OLD_ID> lost focus. Add a process note? [y/N]:

    - 'y'/'Y' -> ask ``Note text: `` and save it onto the old task
      (the subsequent switch then carries it into the paused
      registry instead of losing it).
    - 'N'/Enter/EOF -> proceed silently; the post-switch soft hint
      is emitted by :func:`_print_focus_result`.
    - Non-interactive (CI/pipe/script) -> never prompt; the soft
      hint after the switch is the only notice.

    ``no_input`` skips the prompt unconditionally; ``assume_yes``
    (``-y``) skips the y/N confirmation and asks only for the text.
    """
    if no_input:
        return
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        return
    info = ck.pending_focus_loss()
    if info is None or info["has_note"]:
        return
    try:
        if not assume_yes:
            answer = input(
                f"Task #{info['id']} lost focus. "
                "Add a process note? [y/N]: ")
            if answer.strip().lower() not in ("y", "yes"):
                return
        text = input("Note text: ")
    except (EOFError, KeyboardInterrupt):
        return
    text = text.strip()
    if not text:
        return
    saved = ck.set_note(text)
    print(f"* Note saved for [{saved['id']}]: {saved['note']}")


def _resolve_task_id(owner, raw: str) -> Optional[int]:
    """Resolve ONE CLI token to a positional task ID.

    ``owner`` is the project keeper or a ``SpaceManager``; both expose
    :meth:`resolve_task_ref` (positional ID or STABLE uuid, v0.14.0).
    ``None`` means "unresolvable" — callers keep their standard
    invalid-ID error path.
    """
    try:
        return int(raw)
    except ValueError:
        pass
    try:
        return owner.resolve_task_ref(raw)
    except (KeyError, ValueError, OSError):
        return None


def _run_start_like(ck: ContextKeeper, verb: str, task_id: int, *,
                    no_input: bool = False, assume_yes: bool = False) -> int:
    """Shared runner for ``ck start <ID>`` / ``ck focus <ID>``.

    - IDEMPOTENCY: re-focusing the already-focused task is a clean
      no-op — no note prompt, no plan mutation.
    - ``0`` RESETS focus (the focused task returns to open, never
      paused by a reset).
    - ``start`` REFUSES to steal an existing focus: another task
      holding ``[>]`` aborts with a redirect hint to
      ``ck focus <NEW_ID>``.
    - ``focus`` PARKS the old task as ``[~]`` (paused) after the
      optional note prompt.

    Returns the process exit code.
    """
    if task_id > 0 and ck.is_already_focused(task_id):
        print(f"Task #{task_id} is already focused.")
        return 0
    if not (verb == "start" and task_id > 0):
        # A positive ``start`` never demotes anything: with no focus
        # set there is nothing to lose (the prompt would decline
        # anyway), and with a foreign focus the command aborts below
        # with the ``ck focus`` redirect — asking "Task #N lost
        # focus?" before that refusal would be false.
        _prompt_note_before_switch(
            ck, no_input=no_input, assume_yes=assume_yes)
    try:
        if verb == "focus":
            result = ck.focus(task_id)
        else:
            result = ck.start(task_id)
    except FocusExistsError as exc:
        _print_error(
            f"ERROR: Task #{exc.task_id} is already focused. "
            f"Use: ck focus {task_id} to pause it and switch.")
        return 1
    _print_focus_result(result)
    return 0


def _run_migrate(ck: ContextKeeper, args) -> int:
    """Run ``ck migrate`` — legacy → v0.13.0 layout upgrade.

    Dry-run is the DEFAULT: without ``--apply`` the command only
    previews the actions it would take. ``--apply`` performs the
    migration after writing a ``.ck_backup_<version>/`` backup of
    the whole ``.ck/`` directory. Errors are logged to
    ``.ck/migrate.log`` by the migration itself; the CLI maps them
    to exit code 1.

    ``--spaces`` / ``--all`` switch to the BATCH flows: global spaces
    and/or every registered project (see :func:`_run_batch_migrate`).
    """
    if getattr(args, "all", False) or getattr(args, "spaces", False):
        return _run_batch_migrate(
            apply=bool(getattr(args, "apply", False)),
            spaces_only=bool(getattr(args, "spaces", False))
            and not getattr(args, "all", False),
        )
    apply = bool(getattr(args, "apply", False))
    try:
        result = ck.migrate(dry_run=not apply)
    except ValueError as e:
        _print_error(f"ERROR: {e}")
        return 1
    except OSError as e:
        _print_error(f"ERROR: I/O error: {e}")
        return 4
    for line in result.messages:
        print(line)
    for line in result.errors:
        _print_error(line)
    if result.errors:
        return 1
    if not result.applied and not result.dry_run:
        return 1
    return 0


def _run_batch_migrate(*, apply: bool, spaces_only: bool) -> int:
    """Run ``ck migrate --spaces`` / ``--all`` (batch migrations).

    ``--spaces`` migrates ONLY the global spaces;
    ``--all`` migrates the spaces FIRST, then every project
    registered in ``~/.config/ck/projects.json``. Both default to a
    dry-run preview; ``--apply`` writes (spaces get a
    ``spaces_backup_<tag>/`` backup, projects their
    ``.ck_backup_<version>/``). A failing project is reported and the
    batch continues; the exit code is non-zero when anything failed.
    """
    from .migrations import migrate_all_projects, migrate_spaces

    dry_run = not apply
    spaces_result = migrate_spaces(dry_run=dry_run)
    for line in spaces_result.messages:
        print(line)
    for line in spaces_result.errors:
        _print_error(line)
    rc = 1 if spaces_result.errors else 0
    if spaces_only:
        return rc

    batch = migrate_all_projects(dry_run=dry_run)
    for line in batch.messages:
        print(line)
    for line in batch.errors:
        _print_error(line)
    return 1 if (rc or batch.errors) else 0


def _print_focus_result(result) -> None:
    """Print ``ck start``/``ck focus`` output: the new focus, plus the
    paused task handling.

    - The demoted task carries a note -> its scratchpad stays with
      the task (inline in PLAN.md) and a paused-context block is
      printed.
    - The demoted task had NO note -> a soft hint nudges the user to
      attach one before switching (the task stays safely parked).
    """
    if result.task_id > 0:
        print(f"-> Focused [{result.task_id}]: {result.title}")
    else:
        _notice(ui.OK, "Focus reset.")
    if result.demoted_id is not None:
        if result.task_id == 0:
            # RESET: the demoted task returned to OPEN — it lost the
            # focus but was deliberately NOT parked as ``[~]``.
            _notice(ui.INFO,
                    f"Task #{result.demoted_id} lost focus — returned "
                    "to open (not paused).")
        elif result.had_note:
            _notice(ui.INFO,
                    f"Task [{result.demoted_id}] {result.demoted_title} "
                    "parked as [~] — paused (notes preserved; "
                    "graduate into HISTORY.md on `ck done`).")
        else:
            _notice(ui.WARN,
                    f"Task #{result.demoted_id} parked as [~] without a "
                    "note. Attach one via `ck note <ID> <text>`.")


def _help_via_argparse(argv: List[str]) -> int:
    """Per-command help through argparse's default subparser formatting.

    ``ck <command> --help`` and ``ck help <command>`` delegate here:
    argparse short-circuits on the help flag and prints the subparser's
    usage line and flags (the redesigned per-command screen is deferred;
    the argparse default is acceptable). Unknown command names ride the
    same path and surface the 0.9.2 one-liner from the parser error,
    exiting 2. The bare grouped screen is NOT printed here.
    """
    parser = build_parser()
    try:
        parser.parse_args(argv)
    except SystemExit as e:
        return int(e.code) if e.code is not None else 2
    # parse_args fell through without a help flag: nothing was printed.
    return 2


def main(argv: Optional[List[str]] = None) -> int:
    """CLI entry point. Returns a process exit code.

    WORKING-DIRECTORY GUARANTEE: the caller's working directory is
    captured before dispatch and strictly restored afterwards — on
    normal return, on error, and after a sandbox subshell exits. No
    ``ck`` command may leak a directory change into the shell that
    invoked it.
    """
    try:
        original_cwd: Optional[str] = os.getcwd()
    except OSError:
        original_cwd = None
    try:
        return _dispatch(argv)
    finally:
        if original_cwd is not None:
            try:
                current = os.getcwd()
            except OSError:
                current = None
            if current != original_cwd:
                try:
                    os.chdir(original_cwd)
                except OSError:
                    pass


def _dispatch(argv: Optional[List[str]] = None) -> int:
    """Inner command dispatcher (see :func:`main`)."""
    raw = list(sys.argv[1:] if argv is None else argv)
    argv0 = sys.argv[0] if sys.argv else ""
    is_dev_call = Path(argv0).name.lower() == "ck-dev"
    # Bare `ck-dev`: explicit sandbox ENTRY (help stays plain-`ck`).
    if not raw:
        if is_dev_call:
            return enter_sandbox()
        print(render_help())
        return 0
    if raw[0] == "exit" and is_dev_call:
        # SAFEGUARD: `ck-dev exit` cannot close an active subshell.
        # Warn (with the real entrypoint name) and exit 1 without
        # launching a new subshell; the real exit is typing `exit` /
        # Ctrl+D inside the session subshell.
        return reject_dev_exit([argv0, *raw])
    # Sandbox interceptor: plain `ck` inside a dev-mode session warns
    # with the sandbox banner first, then executes transparently.
    # Help/version flows stay banner-free.
    if raw[0] in ("-h", "--help", "help"):
        # v0.11.0 grouped help: `ck -h` / `ck --help` / `ck help` are
        # byte-identical. `ck help <command>` routes to the argparse
        # subparser help (per-command detail); unknown names get the
        # 0.9.2 one-liner from the parser's error path.
        if raw[0] == "help" and len(raw) > 1:
            return _help_via_argparse([raw[1], "--help"])
        print(render_help())
        return 0
    if raw[0] == "-v" or raw[0] == "--version":
        print(f"ck version {VERSION}")
        return 0
    # A subcommand followed by a help flag gets the argparse subparser
    # help (per-command usage + flags), never the grouped top-level
    # screen: `ck add --help` and `ck st --help` stay useful. Unknown
    # names flow through the one-liner error path unchanged.
    if ("-h" in raw or "--help" in raw) and len(raw) > 1:
        return _help_via_argparse(raw)
    # SHELL COMPLETION: handled BEFORE any startup side effect (space
    # auto-init, update probe, sandbox banner). The generated scripts
    # call `ck completion --list-projects` on every TAB, so this path
    # must stay fast AND silent — its STDOUT is parsed by the shell.
    if raw[0] == "completion":
        return _run_completion(raw[1:])
    # AUTO-INIT: default global spaces (local/remote/today) materialize
    # on the first CLI use, from any working directory; existing space
    # files are strictly preserved. In dev mode the hook seeds the
    # sandbox copy (`.sandbox/config/spaces/`) only.
    _ensure_default_spaces()
    # LIGHTWEIGHT STARTUP VERSION CHECK (standalone installs only):
    # one throttled GitHub API probe per day, a single stderr line
    # when a newer release exists; a no-op for dev checkouts, pip
    # installs and update/install flows themselves.
    _startup_version_check(raw[0])
    if not is_dev_call and dev_context_active():
        emit_interceptor_banner_if_needed(
            argv=[Path(argv0).name if argv0 else "ck", *raw])
    if raw[0] == "exit":
        # Plain `ck exit` is not a command; the dev entrypoint was
        # handled above.
        print("Unknown command: 'exit'. Use `ck --help`.")
        return 2

    # TOP-LEVEL STATUS SHORTCUTS: `ck -l` / `-e` / `-g` are exact
    # synonyms for the documented `ck st -l` / `-e` / `-g`. Rewrite
    # to the canonical form so legacy dispatch (and its flag
    # validation) handles them identically.
    if raw[0] in _STATUS_SHORTCUTS:
        raw = ["st", *raw]

    # `ck --all log` (flag-first) is a documented synonym of
    # `ck log --all`; normalize so the legacy dispatcher sees the
    # command first.
    if raw[0] == "--all" and len(raw) >= 2 and raw[1] == "log":
        raw = ["log", "--all", *raw[2:]]

    # DANGLING WORKING DIRECTORY: when the cwd's descriptor is gone
    # (wiped sandbox, external rebuild), a rootless keeper can still
    # serve the GLOBAL registry commands and global-fallback reads —
    # but the commands above have no project to operate on and must
    # fail with a clean, actionable message instead of a traceback.
    if raw[0] in _LOCAL_ONLY_COMMANDS and find_project_root() is None:
        print(_no_root_message())
        return 1

    # DYNAMIC SPACE ROUTING: `ck <space> <action>` routes to the
    # targeted space file for ANY space — the built-in defaults
    # (local / remote) or any file discovered in
    # ~/.config/ck/spaces/. Space commands are global
    # (project-independent), so they work from any working
    # directory, including a dangling one.
    routed_space = _space_routed_command(raw)
    if routed_space is not None:
        return _dispatch_space(routed_space, raw[1:])

    # Always use legacy positional dispatch (handles all known
    # commands including the global registry ones).
    if raw and raw[0] in _LEGACY_CHOICES:
        return _legacy_dispatch(raw)

    # Otherwise fall through to argparse for forward-compatible flags.
    parser = build_parser()
    try:
        args = parser.parse_args(raw)
    except SystemExit as e:
        return int(e.code) if e.code is not None else 2

    ck = ContextKeeper()
    try:
        if args.command is None or args.command == "help":
            print(render_help())
            return 0
        if args.command == "init":
            ck.init(register=args.register)
        elif args.command == "st":
            # One implementation path for BOTH dispatch styles:
            # translate the namespace to the legacy token list and
            # run the shared ``ck st`` runner (targeting + views).
            rest = []
            if getattr(args, "project_name", None):
                rest.append(args.project_name)
            if args.list_tasks:
                rest.append("-l")
            elif args.edit:
                rest.append("-e")
            elif getattr(args, "global_dash", False):
                rest.append("-g")
            elif args.all:
                rest.append("--all")
            if getattr(args, "history", None) is not None:
                rest.extend(["--history", str(args.history)])
            return _run_status(ck, rest)
        elif args.command == "dashboard":
            print(ck.dashboard(verbose=getattr(args, "verbose", False)))
        elif args.command == "list":
            out, rc = ck.list_tasks(getattr(args, "project_name", None))
            if rc:
                _print_error(out)
                return rc
            print(out)
        elif args.command == "info":
            print(ck.info())
        elif args.command == "space":
            # argparse sub-namespace -> the same positional pipeline the
            # legacy dispatcher uses, so `ck space …` has exactly ONE
            # implementation path.
            action = getattr(args, "space_action", None)
            rest = [action] if action else []
            if action == "create":
                rest.append(args.name)
            elif action == "rename":
                rest.extend([args.old_name, args.new_name])
            elif action == "delete":
                rest.append(args.name)
                if getattr(args, "assume_yes", False):
                    rest.append("-y")
            elif action == "alias":
                rest.extend([args.alias, args.target])
            elif action == "unalias":
                rest.append(args.alias)
            return _run_space_mgmt(rest)
        elif args.command == "start":
            _run_start_like(ck, "start", args.task_id,
                            no_input=getattr(args, "no_input", False),
                            assume_yes=getattr(args, "assume_yes", False))
        elif args.command == "focus":
            _run_start_like(ck, "focus", args.task_id,
                            no_input=getattr(args, "no_input", False),
                            assume_yes=getattr(args, "assume_yes", False))
        elif args.command == "migrate":
            return _run_migrate(ck, args)
        elif args.command == "done":
            spec = args.spec
            if not spec:
                # IMPLICIT FOCUS TARGET: `ck done` without arguments
                # completes the CURRENT FOCUS. Without a focus the
                # standard usage error applies (non-zero exit).
                focus_id = ck.current_focus_id()
                if focus_id is None:
                    print("Usage: ck done <ID|spec>")
                    return 2
                spec = str(focus_id)
            titles = _titles_for_spec(ck, spec) if args.share else []
            ids = ck.done(spec)
            _notice(ui.OK, f"Marked done: {', '.join(map(str, ids))}")
            if args.share:
                _share_done(ck, titles)
            _maybe_notify(ck)
        elif args.command == "plan":
            return _run_plan(ck)
        elif args.command == "link":
            rest = [args.link_action] if args.link_action else []
            rest.extend(getattr(args, "targets", []) or [])
            return _run_link(rest)
        elif args.command in ("delete", "rm"):
            # argparse spelling of the same runner the legacy
            # dispatcher uses — one implementation path.
            rest = []
            if getattr(args, "task_id", None):
                rest.append(args.task_id)
            if getattr(args, "space", None):
                rest.extend(["-s", args.space])
            if getattr(args, "force", False):
                rest.append("-f")
            return _run_task_delete(args.command, rest)
        elif args.command == "add":
            text = " ".join(args.text)
            if args.due is not None and parse_due(args.due) is None:
                _print_error(
                    "ERROR: Invalid --due date (YYYY-MM-DD expected): "
                    f"{args.due!r}")
                return 2
            due = args.due or ""
            new_id = ck.add_task(text, due=due)
            echoed = text + (f" @due({due})" if due else "")
            _notice(ui.OK, f"Added task (id={new_id}): {echoed}")
            if args.share:
                _share_new_task(ck, text, due)
        elif args.command == "note":
            tokens = list(args.text)
            if args.clear and args.list_notes:
                print("Usage: ck note <ID> <text> [--clear|--list]")
                return 2
            if not tokens:
                if args.list_notes:
                    print(ck.notes())
                    return 0
                if args.clear:
                    active = ck.get_note()
                    if active is None:
                        _print_error(
                            "ERROR: No active task with process notes.")
                        return 2
                    info = ck.clear_notes(active["id"])
                    print(f"* Cleared {info['cleared']} note(s) for "
                          f"[{info['id']}]: {info['title']}")
                    return 0
                print("Usage: ck note <ID> <text>")
                return 2
            task_id = _resolve_task_id(ck, tokens[0]) if tokens else None
            if task_id is not None:
                if args.list_notes:
                    print(ck.note_listing(task_id))
                    return 0
                if args.clear:
                    info = ck.clear_notes(task_id)
                    print(f"* Cleared {info['cleared']} note(s) for "
                          f"[{info['id']}]: {info['title']}")
                    return 0
                text = " ".join(tokens[1:])
                if not text:
                    _print_note_required("Usage: ck note <ID> <text>")
                    return 2
                info = ck.set_note(text, task_id=task_id)
            else:
                if args.clear or args.list_notes:
                    print("Usage: ck note <ID> <text> [--clear|--list]")
                    return 2
                info = ck.set_note(" ".join(tokens))
            print(f"* Note saved for [{info['id']}]: {info['note']}")
        elif args.command == "notes":
            print(ck.notes())
        elif args.command == "desc":
            # One implementation path: translate the argparse
            # namespace into the legacy token pipeline.
            rest = [str(args.task_id)]
            if args.clear:
                rest.append("--clear")
            if args.stdin_mode:
                rest.append("--stdin")
            rest.extend(args.text)
            return _run_desc(ck, rest)
        elif args.command == "notify":
            flags = ["--check"]
            if getattr(args, "spaces", False):
                flags.append("--spaces")
            if getattr(args, "all", False):
                flags.append("--all")
            return _run_notify(ck, flags)
        elif args.command == "save":
            ck.save()
            _maybe_notify(ck)
        elif args.command == "diff":
            return _run_diff(ck, stat=bool(getattr(args, "stat", False)))
        elif args.command == "undo":
            return _run_undo(ck)  # argparse path: interactive only
        elif args.command == "edit":
            ck.edit_plan()
        elif args.command == "log":
            if args.all:
                print(ck.read_full_history())
            else:
                ck.edit_log()
        elif args.command == "export":
            return _run_export(ck, task_id=args.task,
                               with_errors=args.with_errors)
        elif args.command == "prompt":
            return _run_prompt(
                ck, role=getattr(args, "role", None),
                install=getattr(args, "install", False),
                force=getattr(args, "force", False))
        elif args.command == "summarize":
            return _run_summarize(
                ck, print_prompt=getattr(args, "print_prompt", False))
        elif args.command == "suggest":
            return _run_suggest(
                ck, note=getattr(args, "note", False),
                print_prompt=getattr(args, "print_prompt", False))
        elif args.command == "register":
            path = Path(args.path).resolve() if args.path else None
            entry = ck.register(path=path, name=args.name)
            _notice(ui.OK, f"Registered: {entry.name} -> {entry.path}")
        elif args.command == "unregister":
            path = Path(args.path).resolve() if args.path else None
            removed = ck.unregister(path=path, name=args.name)
            if removed:
                _notice(ui.OK, "Unregistered.")
            else:
                _notice(ui.INFO, "Not in registry.")
        elif args.command == "completion":
            rest = [args.shell] if args.shell else []
            if getattr(args, "list_projects", False):
                rest.insert(0, "--list-projects")
            if getattr(args, "list_spaces", False):
                rest.insert(0, "--list-spaces")
            return _run_completion(rest)
        elif args.command == "prune":
            pruned = ck.prune()
            if pruned:
                print(f"Pruned {len(pruned)} missing entries:")
                for p in pruned:
                    print(f"   * {p}")
                _notice(ui.OK, f"Summary: {len(pruned)} project(s) "
                          "purged from the global registry.")
            else:
                _notice(ui.OK, "Nothing to prune.")
        elif args.command == "install":
            _install_user(
                dev=getattr(args, "dev", False) or is_dev_entrypoint())
        elif args.command == "uninstall":
            _uninstall_user()
        elif args.command == "update":
            return _do_update(ck)
        elif args.command == "dev":
            return _run_dev_command(getattr(args, "dev_command", None))
        elif args.command == "sandbox":
            return _run_sandbox_command(
                getattr(args, "sandbox_action", None))
        return 0
    except KeyError as e:
        _print_error(f"ERROR: {e}")
        return 2
    except ValueError as e:
        _print_error(f"ERROR: {e}")
        return 2
    except (LockTimeoutError, RegistryCorruptError) as e:
        # Fail-closed concurrency / data-integrity guards: surface a
        # clean diagnostic instead of an unlocked write or a wipe.
        _print_error(f"ERROR: {e}")
        return 3
    except EOFError:
        # Non-interactive stdin (piped / /dev/null / Ctrl-D) on an
        # interactive prompt — abort cleanly instead of a traceback.
        _print_error("ERROR: Non-interactive input: command aborted.")
        return 4
    except UnicodeDecodeError as e:
        # Non-UTF-8 PLAN.md / HISTORY.md / registry reads.
        _print_error(f"ERROR: Cannot decode file contents as UTF-8: {e}")
        return 4
    except OSError as e:
        # Unreadable files, permission errors, missing editors, …
        _print_error(f"ERROR: I/O error: {e}")
        return 4


def _maybe_notify(ck: ContextKeeper) -> None:
    """Run the non-blocking update notifier; swallow all errors.

    Only invoked after explicit mutative flows (``done``, ``save``) —
    never on read-only commands, which must stay latency-free.
    """
    try:
        ck.maybe_notify_update()
    except Exception:
        pass


# Commands that must never trigger the STARTUP version check: the
# updater / installer either IS the newer version or would race it.
_NO_STARTUP_CHECK_COMMANDS = frozenset({
    "update", "install", "uninstall", "dev", "sandbox", "ck-clean",
})


def _ensure_default_spaces() -> None:
    """Materialize the default spaces (``local`` / ``remote`` / ``today``).

    Startup auto-init (v0.8.12): the first ``ck`` invocation — from
    ANY working directory — creates the missing built-in space files
    from the canonical scaffold. Safety contract (enforced by
    :func:`cklib.spaces.ensure_default_spaces`):

    - an existing space file is strictly preserved — never
      rewritten, reset or deleted;
    - custom spaces are never touched; only the built-ins are
      probed;
    - dev-mode sessions seed the SANDBOX copy
      (``.sandbox/config/spaces/``) only — production global config
      is never created or mutated from a session;
    - any failure is swallowed so initialization can never break the
      command being started, and the hook itself prints nothing.
    """
    try:
        from . import spaces
        spaces.ensure_default_spaces()
    except Exception:
        pass


def _startup_version_check(cmd: str) -> None:
    """Lightweight startup version check for STANDALONE installs.

    ``install.sh`` deployments carry no ``.git`` metadata, so the
    post-mutation git notifier never fires for them. This check —
    throttled to once per ``UPDATE_CHECK_INTERVAL_HOURS`` and
    hard-capped by ``RELEASE_CHECK_TIMEOUT`` — queries the GitHub
    releases API (``/repos/vinyardrip/context-keeper/releases/latest``)
    and prints ONE non-intrusive stderr line when a newer version
    exists, prompting ``ck update``.

    Dev checkouts and pip installs are skipped: git checkouts are
    already covered by the post-mutation notifier (``done`` /
    ``save``), and read-only commands there stay latency-free. Never
    raises; failures are swallowed.
    """
    if cmd in _NO_STARTUP_CHECK_COMMANDS:
        return
    try:
        if is_dev_mode():
            return
        # Same symlink-resolved root the launcher pins as sys.path[0]:
        # a standalone install's cklib lives in the install dir, a
        # dev checkout's inside the repository (with ``.git``).
        root = Path(__file__).resolve().parent.parent
        if not is_standalone_install(root):
            return
        maybe_notify_update_for(root)
    except Exception:
        pass


def _print_error(message: str) -> None:
    """Print an ERROR line in bold red when colors are enabled.

    The whole line is painted ``\\033[1;31m`` … ``\\033[0m`` (the
    :data:`ui.ERR` style) so failures are unmistakable. Contrast
    policy: errors use the high-visibility bold red treatment, never
    DIM/dark-gray. With colors off (NO_COLOR, pipes) the output is
    byte-identical to a plain ``print``.
    """
    p = ui.get_palette()
    if not p.enabled:
        print(message)
        return
    print(f"{ui.BOLD_RED}{message}{ui.RESET}")


def _print_note_required(usage: str) -> None:
    """The shared ``ck note <ID>`` missing-text error (badge + usage)."""
    print(ui.notice(ui.ERR, "Note text required."))
    print(usage)


def _notice(badge: str, message: str = "") -> None:
    """Print a styled status line: badge first, plain text after.

    The single funnel for every ``[!]`` / ``[i]`` / ``[ok]`` notice
    the CLI emits, so badge styling can never drift between commands.
    See :func:`cklib.ui.notice` for the reset-immediately-after-the-
    badge contract.
    """
    print(ui.notice(badge, message))


# Usage strings for the three reordering commands, keyed by action.
# Shared by the arity check and the "not a number" message so the two
# can never disagree.
_REORDER_USAGE = {
    "move": "ck move <ID> <position|top|bottom>",
    "swap": "ck swap <ID1> <ID2>",
    "reorder": "ck reorder <ID1> <ID2> [<ID3> ...]",
}


def _render_sprint_after_reorder(ck) -> None:
    """Print the target project's sprint view after ``ck reorder``.

    A reorder changes what the user sees, so the fresh ``ck list``
    rendering follows the confirmation immediately instead of making
    them run a second command (v0.8.10). ONLY the multi-id ``reorder``
    does this — the single-task ``move`` / ``swap`` keep their
    one-line confirmation.

    Rendering is best-effort: the reorder is already committed, so a
    view failure can never turn a successful command into a failing
    one (the sprint view is skipped, exit code stays 0).
    """
    try:
        out, rc = ck.list_tasks()
    except Exception:
        return
    if rc or not out:
        return
    print()
    print(out)


def _run_reorder(ck, action: str, tokens: List[str]) -> int:
    """Run ``move`` / ``swap`` / ``reorder`` and translate domain errors.

    All three share one contract, enforced here rather than in three
    near-identical dispatch branches:

    - a non-numeric id → exit 2 (usage error);
    - an UNKNOWN id    → exit 2 with the plain "No task with id N";
    - a COMPLETED id   → exit 1 with the explicit
      ``Cannot move completed task #N. Only pending/active tasks can
      be reordered.`` refusal;
    - success          → exit 0 and a styled ``[ok]`` confirmation.

    ``reorder`` alone (never ``move`` / ``swap``) then re-renders the
    project's sprint view, and its confirmation is the multi-line
    summary produced by :meth:`ContextKeeper.reorder_tasks`.

    Returns the exit code (0 = success).
    """
    usage = _REORDER_USAGE[action]
    # 1. Parse the id tokens FIRST so a typo can never be reported as
    #    a domain error (and vice versa).
    id_count = 2 if action == "swap" else len(tokens)
    if action == "move":
        id_count = 1
    ids: List[int] = []
    for tok in tokens[:id_count]:
        try:
            ids.append(int(tok))
        except ValueError:
            _print_error(f"ERROR: Task ID must be a number: {tok!r}\n"
                         f"   Usage: {usage}")
            return 2

    # 2. Execute against the domain.
    try:
        if action == "move":
            message = ck.move_task(ids[0], tokens[1])
        elif action == "swap":
            message = ck.swap_tasks(ids[0], ids[1])
        else:
            message = ck.reorder_tasks(ids)
    except CompletedTaskError as e:
        # The STRICT rule: completed work is never reordered.
        _notice(ui.ERR,
                f"Cannot move completed task #{e.task_id}. "
                "Only pending/active tasks can be reordered.")
        return 1
    except KeyError as e:
        _print_error(f"ERROR: {e.args[0] if e.args else e}\n"
                     f"   Usage: {usage}")
        return 2
    except ValueError as e:
        # Domain range errors ("Position 9 is out of range (1..3)").
        _print_error(f"ERROR: {e}\n   Usage: {usage}")
        return 2
    _notice(ui.OK, message)
    if action == "reorder":
        # v0.8.10: a successful reorder immediately shows the fresh
        # sprint view (the `ck list` equivalent) for the target
        # project. Deliberately NOT done for single-task `move` /
        # `swap`, whose confirmation stays a single line.
        _render_sprint_after_reorder(ck)
    return 0


def _space_reorder_usage(space: str, action: str) -> str:
    """Usage line for ``ck <space> move|swap|reorder``."""
    return {
        "move": f"ck {space} move <ID> <position|top|bottom>",
        "swap": f"ck {space} swap <ID1> <ID2>",
        "reorder": f"ck {space} reorder <ID1> <ID2> [<ID3> ...]",
    }[action]


def _run_space_reorder(mgr, space: str, action: str,
                       args: List[str]) -> int:
    """Run ``ck <space> move|swap|reorder`` against one space file.

    Mirrors :func:`_run_reorder` (same messages, exit codes and
    completed-task refusal) but resolves operands through
    :func:`_resolve_task_id`, so positional IDs and stable task UUIDs
    are both accepted — including inside daily/period journals.
    ``reorder`` re-renders the space listing after the summary, exactly
    like the project command.
    """
    usage = _space_reorder_usage(space, action)
    if action == "move":
        if len(args) < 2:
            print(f"Usage: {usage}")
            return 2
        if len(args) > 2:
            _print_error(f"ERROR: Too many arguments.\n   Usage: {usage}")
            return 2
        task_id = _resolve_task_id(mgr, args[0])
        if task_id is None:
            _print_error(f"ERROR: Invalid task ID: {args[0]!r}\n"
                         f"   Usage: {usage}")
            return 2
        ids = [task_id]
    else:
        if action == "swap" and len(args) < 2:
            print(f"Usage: {usage}")
            return 2
        if action == "reorder" and not args:
            print(f"Usage: {usage}")
            return 2
        if action == "swap" and len(args) > 2:
            _print_error(f"ERROR: Too many arguments.\n   Usage: {usage}")
            return 2
        ids = []
        for tok in args:
            task_id = _resolve_task_id(mgr, tok)
            if task_id is None:
                _print_error(f"ERROR: Invalid task ID: {tok!r}\n"
                             f"   Usage: {usage}")
                return 2
            ids.append(task_id)

    try:
        if action == "move":
            message = mgr.move_task(ids[0], args[1])
        elif action == "swap":
            message = mgr.swap_tasks(ids[0], ids[1])
        else:
            message = mgr.reorder_tasks(ids)
    except CompletedTaskError as e:
        # The STRICT rule: completed work is never reordered.
        _notice(ui.ERR,
                f"Cannot move completed task #{e.task_id}. "
                "Only pending/active tasks can be reordered.")
        return 1
    except KeyError as e:
        _print_error(f"ERROR: {e.args[0] if e.args else e}\n"
                     f"   Usage: {usage}")
        return 2
    except ValueError as e:
        _print_error(f"ERROR: {e}\n   Usage: {usage}")
        return 2
    _notice(ui.OK, message)
    if action == "reorder":
        try:
            listing = mgr.list_tasks()
        except Exception:
            return 0
        if listing:
            print()
            print(listing)
    return 0


def _is_valid_task_id_spec(spec: str) -> bool:
    """Whether every comma-separated chunk is a real ID/range/UUID.

    ``resolve_id_spec`` intentionally ignores unrecognised chunks so
    callers that scan free-form text can use it leniently. Deletion
    must be stricter: ``ck delete 1,typo -f`` may not silently delete
    task 1, so this guard rejects the whole spec before any mutation.
    """
    chunks = spec.split(",")
    if not chunks:
        return False
    for raw in chunks:
        chunk = raw.strip()
        if not chunk:
            return False
        if "-" in chunk:
            lo, _, hi = chunk.partition("-")
            if not (lo.isdigit() and hi.isdigit()):
                return False
        elif chunk.isdigit():
            continue
        elif len(chunk) == 8 and chunk.isalnum():
            # Stable task UUID; unknown values still fail resolution.
            continue
        else:
            return False
    return True


def _run_task_delete(cmd: str, rest: List[str]) -> int:
    """``ck delete <ID|spec> [-s <space>]`` / ``ck rm <ID|spec>``.

    TASK deletion, deliberately distinct from space deletion: the
    target is one task inside either the bound project's ``PLAN.md``
    (the default ``project`` space) or an explicitly named global
    space file. Removing a whole global SPACE remains the separate,
    spelled-out ``ck space delete <name>`` command.

    ``-s`` / ``--space`` selects a GLOBAL space. Without it, the
    active project context (the virtual ``project`` space) is used
    — never an arbitrary space and never a silently switched project.
    Cross-space deletion operates only on the target space, its note
    sidecar and its ``<space>.HISTORY.md``; the active project's
    ``.ck/state.json`` / ``PLAN.md`` are not touched.

    Without ``-f`` / ``--force`` the task's ID and title are printed
    and a ``[y/N]`` confirmation is required on an interactive
    terminal. A non-interactive run REFUSES rather than deleting blind
    (the same fail-closed policy as ``ck space delete``); ``-f`` skips
    the prompt for automation.

    :meth:`ContextKeeper.delete_task` / :meth:`SpaceManager.delete_task`
    perform the removal, sequential ID re-index and note/state
    reconciliation; this layer owns argument parsing, target
    validation, the confirmation gate and exit-code mapping.
    """
    from . import spaces

    force = False
    space_name = None
    positional: List[str] = []
    index = 0
    while index < len(rest):
        tok = rest[index]
        if tok in ("-f", "--force"):
            force = True
        elif tok in ("-s", "--space"):
            if space_name is not None:
                _print_error(
                    f"ERROR: `--space` was given more than once.")
                return 2
            if index + 1 >= len(rest):
                _print_error(
                    f"ERROR: `{tok}` requires a space name.")
                return 2
            value = rest[index + 1]
            if not value or value.startswith("-"):
                _print_error(
                    f"ERROR: `{tok}` requires a space name.")
                return 2
            space_name = value
            index += 1
        elif tok.startswith("--space="):
            if space_name is not None:
                _print_error(
                    f"ERROR: `--space` was given more than once.")
                return 2
            value = tok.split("=", 1)[1]
            if not value:
                _print_error("ERROR: `--space` requires a space name.")
                return 2
            space_name = value
        elif tok.startswith("-") and tok != "-":
            # Defensive: the legacy validator/argparse normally catches
            # this first, but a direct caller must still get a clean
            # error instead of a silently swallowed flag.
            _print_error(
                f"ERROR: Unknown flag for `ck {cmd}`: {tok}")
            return 2
        else:
            positional.append(tok)
        index += 1

    usage = f"Usage: ck {cmd} <ID|spec> [-f|--force] [-s <space|alias>]"
    if not positional:
        print(usage)
        return 2
    # ``ck delete 3 5`` and ``ck delete 3,5`` are the same spec; every
    # form _parse-style specs accept (ranges, lists, stable UUIDs)
    # works here too.
    spec = ",".join(positional)
    if not _is_valid_task_id_spec(spec):
        _print_error(
            f"ERROR: Invalid task ID or spec: {spec!r}. Task IDs are "
            f"numbers or stable IDs (see `ck list`); to delete a "
            f"global space use `ck space delete {spec}`.")
        return 2

    target_space = space_name or spaces.PROJECT_SPACE
    # SPACE ALIASES (v0.14.4): `-s <alias>` resolves to the alias'
    # canonical space at this single flag entry; non-alias names pass
    # through untouched (unknown alias falls through to the standard
    # "space not found" error below, which lists the real spaces).
    from . import spaces_aliases
    alias_target = spaces_aliases.resolve_space_alias(target_space)
    if alias_target is not None:
        target_space = alias_target
    ck = None
    manager = None
    if target_space == spaces.PROJECT_SPACE:
        ck = ContextKeeper()
        summary_owner = ck
    else:
        safe_name = spaces.routable_space_name(target_space)
        if safe_name is None:
            _print_error(
                f"ERROR: Invalid space name: {target_space!r}.")
            return 2
        if not spaces.is_valid_space(safe_name):
            _print_error(
                f"ERROR: Space {target_space!r} not found: "
                f"{spaces.space_path(safe_name)} does not exist.")
            return 1
        target_space = safe_name
        try:
            manager = spaces.SpaceManager(target_space)
        except ValueError as e:
            _print_error(f"ERROR: {e}")
            return 1
        summary_owner = manager

    # SPEC RESOLUTION: positional IDs, ranges, lists and STABLE UUIDs
    # (v0.14.0) all land here. UUID resolution needs the target's
    # TaskList; an unbound project (no .ck/PLAN.md) fails the same way
    # the other project mutations do.
    from .core import resolve_id_spec

    try:
        tl = ck._load_plan() if ck is not None else manager.load()
    except ValueError as e:
        _print_error(f"ERROR: {e}")
        return 2
    try:
        ids = resolve_id_spec(spec, tl)
    except KeyError:
        # A non-numeric token here is most likely an attempt to delete
        # a SPACE — point at the dedicated command instead of guessing
        # (and never treat it as a path to remove).
        _print_error(
            f"ERROR: Invalid task ID or spec: {spec!r}. Task IDs are "
            f"numbers or stable IDs (see `ck list`); to delete a "
            f"global space use `ck space delete {spec}`.")
        return 2
    if not ids:
        _print_error(
            f"ERROR: Invalid task ID or spec: {spec!r}. Task IDs are "
            f"numbers or stable IDs (see `ck list`); to delete a "
            f"global space use `ck space delete {spec}`.")
        return 2

    try:
        infos = []
        for tid in ids:
            infos.append(summary_owner.task_summary(tid))
    except KeyError:
        _print_error(f"ERROR: No task with id {tid}.")
        return 2
    except ValueError as e:
        _print_error(f"ERROR: {e}")
        return 2

    for info in infos:
        print(f"Task #{info['id']}: {info['title']}")
    ids_label = _collapse_ids(ids)
    if not force:
        if not sys.stdin.isatty() or not sys.stdout.isatty():
            target_desc = (f"task #{ids[0]}" if len(ids) == 1
                           else f"task(s) #{ids_label}")
            _print_error(
                f"ERROR: Refusing to delete {target_desc} from "
                f"space {target_space!r} without confirmation "
                "(non-interactive terminal). Pass -f to confirm.")
            return 2
        try:
            if len(ids) == 1:
                answer = input(
                    f"Permanently delete task #{ids[0]} from space "
                    f"'{target_space}'? [y/N]: ")
            else:
                answer = input(
                    f"Permanently delete {len(ids)} task(s) "
                    f"#{ids_label} from space '{target_space}'? "
                    "[y/N]: ")
        except (EOFError, KeyboardInterrupt):
            _notice(ui.INFO, "Aborted.")
            return 2
        if answer.strip().lower() not in ("y", "yes"):
            _notice(ui.INFO, "Aborted.")
            return 2

    notes_archived = 0
    last_removed = None
    try:
        # Descending order: positional IDs shift on every delete, so
        # the highest must go first (same ordering `ck done` uses).
        for tid in sorted(ids, reverse=True):
            last_removed = (ck.delete_task(tid) if ck is not None
                            else manager.delete_task(tid))
            notes_archived += int(last_removed.get("notes_archived") or 0)
    except KeyError:
        # The task vanished between the prompt and the write (another
        # process edited the plan): a clean not-found error.
        _print_error(f"ERROR: No task with id {tid}.")
        return 2
    except ValueError as e:
        _print_error(f"ERROR: {e}")
        return 2
    except OSError as e:
        _print_error(f"ERROR: I/O error: {e}")
        return 4

    if len(infos) == 1:
        _notice(
            ui.OK,
            f"Deleted task #{last_removed['id']}: "
            f"{last_removed['title']} from "
            f"space '{target_space}' ({last_removed['remaining']} task(s) "
            "remaining, IDs re-indexed).")
    else:
        _notice(
            ui.OK,
            f"Deleted {len(infos)} task(s) #{ids_label} from space "
            f"'{target_space}' ({last_removed['remaining']} task(s) "
            "remaining, IDs re-indexed).")
    if notes_archived:
        _notice(
            ui.INFO,
            f"Archived {notes_archived} process note(s) "
            f"to HISTORY.md of space '{target_space}'.")
    # v0.13.0: the refreshed listing (new positional IDs) prints right
    # after the confirmation — the next `ck done N` always points at
    # what the user just saw.
    listing = last_removed.get("listing")
    if listing:
        print(listing)
    return 0


def _run_space_mgmt(rest: List[str]) -> int:
    """Dispatch ``ck space <action> …`` — the space management layer.

    Actions (with their explicit aliases):

    - ``list`` (``ls``)   — every global space in the PERSISTED order
      plus the ACTIVE PROJECT row (the virtual ``project`` space) that
      un-prefixed commands resolve against;
    - ``create <name>`` (``new``) — scaffold a new space file;
    - ``rename <old> <new>`` (``mv``) — rename it, carrying the note
      sidecar along;
    - ``move <name> <position>`` — 1-based move in the space sequence
      (``project`` is a legal target);
    - ``swap <name1> <name2>`` — exchange two positions;
    - ``reorder`` — normalize/re-index the persisted sequence;
    - ``delete <name>``   — permanently remove it plus its sidecar.
      NO short alias on purpose: deletion is irreversible, so the verb
      is spelled out and requires an interactive ``[y/N]`` confirmation
      (or an explicit ``-f`` / ``-y`` / ``--yes`` / ``--force``).
      TASK deletion is the separate top-level ``ck delete <ID|spec>``.

    Validation lives in :mod:`cklib.spaces` (``validate_new_space_name``
    and friends); this layer only maps failures to clean ``ERROR:`` lines
    and exit codes.
    """
    from . import spaces

    usage = (
        "Usage: ck space <list|create <name>|rename <old> <new>|"
        "move <name> <pos>|swap <a> <b>|reorder|delete <name> [-f]>"
    )
    if not rest:
        print(usage)
        return 2

    action, args = rest[0], rest[1:]
    validated = _reject_unknown_flags(
        f"space {action}", rest,
        allowed=_SPACE_MGMT_FLAGS.get(action, frozenset()))
    if validated is None:
        return 2
    args = validated[1:]

    try:
        if action in ("list", "ls"):
            if args:
                _print_error("ERROR: `ck space list` takes no arguments.")
                return 2
            ck = ContextKeeper()
            print(ck.space_manager_list())
            return 0

        if action in ("create", "new"):
            if not args:
                print("Usage: ck space create <name>")
                return 2
            if len(args) > 1:
                _print_error(
                    "ERROR: `ck space create` takes exactly one name "
                    f"(got {len(args)}). Spaces never contain spaces.")
                return 2
            if args[0] in spaces.DAILY_SPACES:
                status = spaces.daily_status(args[0])
                if status == "legacy":
                    message = (f"'{args[0]}' is reserved. Run `ck "
                               f"{args[0]} migrate` first.")
                elif status == "active":
                    message = f"'{args[0]}' is reserved."
                else:
                    message = (f"'{args[0]}' is reserved. Run "
                               f"`ck {args[0]} init`.")
                _notice(ui.ERR, message)
                return 1
            path = spaces.create_space(args[0])
            _notice(ui.OK, f"Created space {args[0]!r}: {path}")
            print(f"     Add a task with `ck {args[0]} add <text>`.")
            return 0

        if action in ("rename", "mv"):
            if len(args) != 2:
                print("Usage: ck space rename <old> <new>")
                return 2
            old_name, new_name = args
            if new_name in spaces.DAILY_SPACES:
                _notice(ui.ERR,
                        f"Cannot rename to reserved name '{new_name}'.")
                return 1
            if old_name in spaces.DAILY_SPACES:
                status = spaces.daily_status(old_name)
                if status == "active":
                    if old_name == "today":
                        _notice(
                            ui.ERR,
                            "Cannot rename active daily space. "
                            "Use `ck today migrate <new>`.")
                    else:
                        # A period journal's state key (<name>_date) is
                        # bound to the name: renaming would orphan it.
                        _notice(
                            ui.ERR,
                            f"Cannot rename active daily space "
                            f"'{old_name}'.")
                    return 1
                if status == "none":
                    _notice(ui.ERR, f"No space '{old_name}'.")
                    return 1
                # 'legacy' falls through: the pre-v0.12.0 'today' file
                # is an ordinary space until migrated — renaming it is
                # exactly what `ck today migrate` does.
            info = spaces.rename_space(old_name, new_name)
            from .spaces_aliases import remap_space_aliases
            remap = remap_space_aliases(old_name, new_name)
            _notice(ui.OK, f"Renamed space {info['from']!r} -> "
                      f"{info['to']!r}: {info['moved']}")
            if info["notes_moved"]:
                print("     Process notes (sidecar) carried along.")
            if remap["retargeted"]:
                print("     Space aliases retargeted: "
                      + ", ".join(remap["retargeted"]))
            return 0

        if action == "move":
            if len(args) != 2:
                print("Usage: ck space move <name> <position>")
                return 2
            try:
                position = int(args[1])
            except ValueError:
                _print_error(
                    f"ERROR: Invalid position: {args[1]!r}. Use a "
                    "1-based number.")
                return 2
            order = spaces.move_space(args[0], position)
            _notice(ui.OK,
                    f"Moved space {args[0]!r} -> position {position}")
            return 0

        if action == "swap":
            if len(args) != 2:
                print("Usage: ck space swap <name1> <name2>")
                return 2
            spaces.swap_spaces(args[0], args[1])
            _notice(ui.OK,
                    f"Swapped spaces {args[0]!r} <-> {args[1]!r}")
            return 0

        if action == "reorder":
            if args:
                _print_error(
                    "ERROR: `ck space reorder` takes no arguments.")
                return 2
            order = spaces.reorder_spaces()
            lines = "\n".join(
                f"       {i}. {name}"
                for i, name in enumerate(order, start=1))
            _notice(ui.OK, f"Normalized space order:\n{lines}")
            return 0

        if action == "delete":
            # Split the confirmation flags off FIRST: `ck space delete
            # work -f` is one name plus a bypass, not two names.
            assume_yes = any(
                tok in ("-f", "-y", "--yes", "--force") for tok in args)
            names = [a for a in args
                     if a not in ("-f", "-y", "--yes", "--force")]
            if not names:
                print("Usage: ck space delete <name> [-f]")
                return 2
            if len(names) > 1:
                _print_error(
                    "ERROR: `ck space delete` takes exactly one name.")
                return 2
            name = names[0]
            if (name in spaces.DAILY_SPACES
                    and spaces.daily_status(name) == "none"):
                _notice(ui.ERR, f"No space '{name}'.")
                return 1
            # PRE-FLIGHT: validate the TARGET before asking anything.
            # A space that does not exist (or a protected built-in) can
            # never be deleted, so the honest ERROR wins — the user is
            # never asked to confirm a no-op, and a script piping into
            # `ck space delete` never blocks on a prompt it could only
            # meaningfully answer "yes" to.
            spaces.validate_deletable_space(name)
            # Confirmation gate: `-y` / `--yes` / `--force` bypass the
            # prompt for automation; otherwise ask interactively and
            # REFUSE on a non-TTY (never delete on a bare newline,
            # never delete when stdin is piped).
            if not assume_yes:
                if not sys.stdin.isatty() or not sys.stdout.isatty():
                    _print_error(
                        "ERROR: Refusing to delete space "
                        f"{name!r} without confirmation "
                        "(non-interactive terminal). Pass -y (or -f) "
                        "to confirm.")
                    return 2
                try:
                    answer = input(
                        f"Are you sure you want to permanently delete "
                        f"space '{name}' and its process notes? [y/N]: ")
                except (EOFError, KeyboardInterrupt):
                    _notice(ui.INFO, "Aborted.")
                    return 2
                if answer.strip().lower() not in ("y", "yes"):
                    _notice(ui.INFO, "Aborted.")
                    return 2
            info = spaces.delete_space(name, confirmed=True)
            from .spaces_aliases import remove_space_aliases_of
            removed_aliases = remove_space_aliases_of(name)
            _notice(ui.OK, f"Deleted space {info['name']!r} "
                      f"({info['removed']}).")
            if info["notes"]:
                print("     Process notes (sidecar) deleted too.")
            if removed_aliases:
                print("     Space aliases removed: "
                      + ", ".join(removed_aliases))
            return 0

        if action == "alias":
            if len(args) != 2:
                print("Usage: ck space alias <alias> <space>")
                return 2
            from . import spaces_aliases
            alias, target = args
            if (alias in _COMMAND_HEADS
                    or alias in _LEGACY_CHOICES):
                _print_error(
                    f"ERROR: Alias {alias!r} collides with a ck "
                    "command — pick a different name.")
                return 2
            if target in spaces.DAILY_SPACES:
                _notice(ui.ERR,
                        f"Daily journals cannot take aliases: {target!r}.")
                return 1
            spaces_aliases.set_space_alias(alias, target)
            _notice(ui.OK,
                    f"Alias {alias!r} -> space {target!r}. "
                    f"Use it as `ck {alias} <command>` or "
                    f"`ck delete <spec> -s {alias}`.")
            return 0

        if action == "aliases":
            if args:
                _print_error(
                    "ERROR: `ck space aliases` takes no arguments.")
                return 2
            from . import spaces_aliases
            table = spaces_aliases.list_space_aliases()
            if not table:
                print("No space aliases defined.")
                print("     Add one with `ck space alias <alias> <space>`.")
                return 0
            print("Space aliases:")
            for alias, target in table.items():
                print(f"       {alias} -> {target}")
            return 0

        if action == "unalias":
            if len(args) != 1:
                print("Usage: ck space unalias <alias>")
                return 2
            from . import spaces_aliases
            alias = args[0]
            if not spaces_aliases.remove_space_alias(alias):
                _print_error(
                    f"ERROR: No such alias: {alias!r}. "
                    "List existing ones with `ck space aliases`.")
                return 1
            _notice(ui.OK, f"Removed alias {alias!r}.")
            return 0

    except spaces.SpaceNotFoundError as e:
        # "Not found" is its own outcome, not a usage error: report it
        # with exit 1 so a script can tell "you asked for something
        # that isn't there" apart from "you asked for something
        # invalid". Handled before the generic ValueError branch.
        _print_error(f"ERROR: {e}")
        return 1
    except ValueError as e:
        _print_error(f"ERROR: {e}")
        return 2
    except OSError as e:
        _print_error(f"ERROR: I/O error: {e}")
        return 4

    _print_error(
        f"ERROR: Unknown `ck space` action: {action!r}\n   {usage}"
    )
    return 2


def _print_full_plan(ck: ContextKeeper) -> None:
    # AMBIGUOUS directory (several nested projects, none chosen): the
    # discovery notice printed above already says why nothing follows
    # — a plan exists in every listed project, so neither "PLAN.md not
    # found" nor some other project's plan may appear here.
    if ck.status_is_ambiguous():
        return
    print("=" * 45)
    print(" FULL PLAN (PLAN.md)")
    print("=" * 45)
    # Follows the SAME target resolution as the status block above
    # (local → ancestors up to the Git repo root → nested-project
    # discovery → global registry), so the plan printed here always
    # belongs to the project that block named.
    text = ck.full_plan_text()
    if text is None:
        _notice(ui.WARN, "PLAN.md not found.\n")
    else:
        print(text)


def _run_plan(ck: ContextKeeper) -> int:
    """``ck plan`` — the interactive plan session."""
    from .plan_session import run_plan_session

    if ck.root is None:
        _print_error(_no_root_message())
        return 1
    if not ck.is_migrated():
        _print_error(
            "ERROR: This project predates the v0.13.0 split layout. "
            "Run `ck migrate` first.")
        return 1
    return run_plan_session(ck)


def _run_link(rest: List[str]) -> int:
    """``ck link [list|add|rm]`` — manage cross-project/space links.

    Links live in the CURRENT project's ``.ck/links.json``. Every
    operand is resolved by :mod:`cklib.links` (spaces win over
    projects; ``space:`` / ``project:`` prefixes disambiguate), and
    ``add`` validates every operand before writing anything.
    """
    from . import links as link_store

    ck = ContextKeeper()
    if ck.root is None:
        _print_error(_no_root_message())
        return 1

    action = rest[0] if rest else "list"
    args = rest[1:] if rest else []

    if action in ("list", "ls"):
        if args:
            _print_error("ERROR: `ck link list` takes no arguments.")
            return 2
        targets = link_store.load_links(ck.root)
        if not targets:
            _notice(
                ui.INFO,
                "No linked targets. Add one with "
                "`ck link add <space|project>`.")
            return 0
        print("LINKED TARGETS")
        for target in targets:
            missing = "  (missing)" if not link_store.target_exists(
                target) else ""
            print(f"  {target.kind:7} {target.name}{missing}")
        return 0

    if action == "add":
        if not args:
            print("Usage: ck link add <space|project> [...]")
            return 2
        # Two passes: resolve and self-check EVERY operand first, so an
        # invalid second target can never leave a half-written list.
        resolved = []
        for token in args:
            try:
                target = link_store.resolve_target(token)
            except link_store.LinkError as e:
                _print_error(f"ERROR: {e}")
                return 2
            if target.kind == "project":
                target_root = link_store.project_root_for(target)
                try:
                    same = (target_root is not None
                            and target_root.resolve() == ck.root.resolve())
                except OSError:
                    same = target_root == ck.root
                if same:
                    _print_error(
                        "ERROR: Cannot link a project to itself.")
                    return 2
            resolved.append(target)
        for target in resolved:
            try:
                target, added = link_store.add_link(ck.root, target.spec)
            except link_store.LinkError as e:
                _print_error(f"ERROR: {e}")
                return 2
            if added:
                _notice(ui.OK, f"Linked: {target.spec}")
            else:
                _notice(ui.INFO, f"Already linked: {target.spec}")
        return 0

    if action in ("rm", "remove"):
        if not args:
            print("Usage: ck link rm <space|project> [...]")
            return 2
        for token in args:
            target, removed = link_store.remove_link(ck.root, token)
            if removed:
                _notice(ui.OK, f"Unlinked: {target.spec}")
            else:
                _notice(ui.WARN, f"Not linked: {token}")
        return 0

    _print_error(
        f"ERROR: Unknown `ck link` action: {action!r}\n"
        "   Usage: ck link [list|add <target>|rm <target>]")
    return 2


def _print_share_rows(rows) -> None:
    """Render the per-target result rows of a shared add/done."""
    for row in rows:
        target = row["target"]
        status = row.get("status")
        if status == "added":
            _notice(ui.OK, f"Shared -> {target.spec} (id={row.get('id')})")
        elif status == "done":
            ids = row.get("ids") or []
            _notice(
                ui.OK,
                f"Completed in {target.spec}: "
                f"{', '.join(map(str, ids))}")
        elif status == "skipped":
            _notice(ui.INFO, f"Already in sync: {target.spec}")
        else:
            _notice(
                ui.WARN,
                f"Could not update {target.spec}: "
                f"{row.get('detail', 'unknown error')}")


def _share_new_task(ck: ContextKeeper, text: str, due: str = "") -> None:
    """Mirror the just-added task into every linked target."""
    from . import links as link_store

    if ck.root is None:
        return
    _print_share_rows(link_store.share_add(ck.root, text, due=due))


def _share_done(ck: ContextKeeper, titles) -> None:
    """Cascade the just-completed titles into every linked target."""
    from . import links as link_store

    if ck.root is None or not titles:
        return
    _print_share_rows(link_store.share_done(ck.root, titles))


def _titles_for_spec(ck: ContextKeeper, spec: str) -> List[str]:
    """Titles addressed by ``spec`` — captured BEFORE ``ck done`` runs.

    Completion removes the rows from PLAN.md, so the cascade needs the
    titles while the plan still holds them. Unknown specs simply yield
    an empty list; ``done`` itself reports the real error.
    """
    from .core import resolve_id_spec

    try:
        tl = ck._load_plan()
        ids = resolve_id_spec(spec, tl)
    except (KeyError, ValueError, OSError):
        return []
    titles = []
    for tid in ids:
        task = tl.by_id(tid)
        if task is not None:
            titles.append(task.title)
    return titles


def _run_status(ck: ContextKeeper, rest: List[str]) -> int:
    """Run ``ck st`` — view flags plus EXPLICIT project targeting.

    ``ck st <project_name>`` rebinds the whole command to that
    project from ANY working directory (same resolution as
    ``ck list <project_name>``: registry name → folder name → the
    nested-project scan), so an explicitly named target always wins
    over whichever project the user happens to be standing in. An
    unknown name is the same clean exit-1 error ``ck list`` prints —
    never a silent fall back to a different project, never a
    traceback. More than one positional token is a usage error.

    ``-g`` (the GLOBAL dashboard) is a cross-project view, so
    pairing it with a project name is rejected as a usage error
    instead of silently ignoring the target.

    Returns the exit code (0 = rendered, 1 = unknown project,
    2 = usage).
    """
    # ``--history N`` (or ``--history=N``) caps the History section.
    # Extracted FIRST so its numeric VALUE can never be mistaken for
    # a positional project name below.
    history_shown: Optional[int] = None
    cleaned: List[str] = []
    index = 0
    while index < len(rest):
        tok = rest[index]
        if tok == "--history":
            if index + 1 >= len(rest):
                _print_error("ERROR: `--history` requires a number.")
                return 2
            try:
                history_shown = int(rest[index + 1])
            except ValueError:
                _print_error(
                    f"ERROR: Invalid --history value: {rest[index + 1]!r}")
                return 2
            index += 2
            continue
        if tok.startswith("--history="):
            try:
                history_shown = int(tok.split("=", 1)[1])
            except ValueError:
                _print_error(
                    f"ERROR: Invalid --history value: {tok!r}")
                return 2
            index += 1
            continue
        cleaned.append(tok)
        index += 1
    rest = cleaned

    positionals = [tok for tok in rest if not tok.startswith("-")]
    if len(positionals) > 1:
        _print_error("ERROR: Usage: ck st [<project_name>] "
                     "[-l|-e|-g|--all]")
        return 2
    target = ck
    if positionals:
        name = positionals[0]
        root = ck.resolve_named_project(name)
        if root is None:
            _print_error(f"ERROR: Project '{name}' not found.")
            return 1
        if "-g" in rest or "--global" in rest:
            _print_error("ERROR: `ck st -g` renders the global "
                         "dashboard and takes no project name "
                         f"(got: {name}).")
            return 2
        # EXPLICIT TARGET: the named project becomes THE context, so
        # every view flag below operates on it — never on whatever
        # the current directory happens to resolve to.
        target = ContextKeeper(root=root)
    if "-l" in rest or "--list" in rest:
        # ``ck st -l`` IS ``ck list`` — the documented same view — so
        # it routes through the same command: outside every project
        # the nested-project discovery decides there, and the GLOBAL
        # registry tier never silently picks a task list for you.
        out, rc = target.list_tasks()
        if rc:
            _print_error(out)
            return rc
        print(out)
    elif "-e" in rest or "--edit" in rest:
        target.edit_plan()
    elif "-g" in rest or "--global" in rest:
        print(target.dashboard())
    elif "--all" in rest:
        warn = target._warn_if_unmigrated()
        if warn:
            print(ui.notice(ui.WARN, warn))
        print(target.status(history_shown=history_shown))
        _print_full_plan(target)
    else:
        warn = target._warn_if_unmigrated()
        if warn:
            print(ui.notice(ui.WARN, warn))
        print(target.status(history_shown=history_shown))
    return 0


def _run_desc(ck: ContextKeeper, rest: List[str]) -> int:
    """Run ``ck desc`` — show / set / clear a task's description.

    One implementation path for BOTH dispatch styles. ``rest`` after
    the command word: ``<ID> [text...]`` (show when no text follows),
    ``<ID> --stdin`` (multi-line value from STDIN) or
    ``<ID> --clear``. Returns 0 on success, 1 on errors (unknown
    task, unbound project, schema gate), 2 on usage errors.
    """
    if not rest:
        print("Usage: ck desc <ID> [text] [--stdin|--clear]")
        return 2
    task_id = _resolve_task_id(ck, rest[0])
    if task_id is None:
        _print_error(f"ERROR: Invalid task ID: {rest[0]!r}")
        return 2
    args = rest[1:]
    clear = "--clear" in args
    stdin_mode = "--stdin" in args
    text_tokens = [tok for tok in args if tok not in ("--clear",
                                                      "--stdin")]
    if clear and (stdin_mode or text_tokens):
        _print_error(
            "ERROR: `--clear` cannot be combined with a description "
            "value.")
        return 2
    try:
        if clear:
            ck.set_description(task_id, "")
            _notice(ui.OK, f"Description cleared on task #{task_id}.")
            return 0
        if stdin_mode:
            text = sys.stdin.read().strip("\n")
            if not text.strip():
                ck.set_description(task_id, "")
                _notice(ui.OK,
                        f"Description cleared on task #{task_id} "
                        "(empty STDIN).")
                return 0
        elif text_tokens:
            text = " ".join(text_tokens)
        else:
            description = ck.get_description(task_id)
            if description is None:
                _notice(ui.INFO,
                        f"No description on task #{task_id}.")
            else:
                print(description)
            return 0
        info = ck.set_description(task_id, text)
        _notice(ui.OK, f"Description set on task #{task_id}.")
        print(info["description"])
        return 0
    except KeyError:
        _print_error(f"ERROR: No task with id {task_id}")
        return 1
    except ValueError as e:
        _print_error(f"ERROR: {e}")
        return 1


def _run_undo(ck: ContextKeeper, *, assume_yes: bool = False) -> int:
    """Run ``ck undo`` — revert the last ``ck save`` checkpoint.

    Undoes BOTH halves of a save: the local Git commit (reset limited
    to the ck artifact paths) and the JOURNAL.md entry it appended
    (removed with a timestamped ``.bak`` sidecar). Fail-closed gates,
    in order: Git repo required; HEAD must exist; HEAD must not be
    pushed to any remote; the JOURNAL tail must match the commit
    subject (so a manual commit is never mistaken for a save). An
    interactive ``[y/N]`` confirmation names the exact target first;
    ``-y`` is accepted through the legacy flag layer only.
    Exit codes: 0 undone, 1 blocked (no repo / nothing to undo /
    pushed / mismatch), 2 usage/aborted.
    """
    import sys as _sys
    from . import git as gith
    from .core import _last_history_entry as _journal_tail
    from .parser import _atomic_write_text

    if not gith.is_git_repo(ck.root):
        _print_error(
            "ERROR: `ck undo` needs a Git repository "
            "(saves created one, or run `git init`).")
        return 1
    if gith.head_sha(ck.root) is None:
        _print_error(
            "ERROR: No commits yet — nothing to undo.")
        return 1
    subject = gith.last_commit_subject(ck.root)
    if subject is None:
        _print_error("ERROR: Could not read the last commit subject.")
        return 1
    pushed = gith.last_commit_pushed(ck.root)
    if pushed is None:
        _print_error(
            "ERROR: Cannot verify whether HEAD was pushed — refusing "
            "to undo (fail-closed).")
        return 1
    if pushed:
        _print_error(
            f'ERROR: The last commit "{subject}" is already pushed '
            "to a remote — undoing it would rewrite published "
            "history. Refusing.")
        return 1

    # JOURNAL pairing: the save appended an entry whose comment line
    # is embedded in the commit subject ("<title>: <comment>").
    journal_path = ck.journal_file
    journal_text = ""
    if journal_path is not None and journal_path.exists():
        journal_text = journal_path.read_text(encoding="utf-8")
    tail = _journal_tail(journal_text) if journal_text else ""
    comment = subject.split(": ", 1)[1] if ": " in subject else subject
    if not tail or comment not in tail:
        _print_error(
            "ERROR: The last commit does not match the journal tail — "
            "it was not created by the last `ck save` (or the journal "
            "has moved on). Refusing to undo a commit ck cannot pair "
            "with its own journal entry.")
        return 1

    entry_count = len(tail.strip().splitlines())
    if not assume_yes:
        if not _sys.stdin.isatty() or not _sys.stdout.isatty():
            _print_error(
                "ERROR: Refusing to undo without confirmation "
                "(non-interactive terminal). Re-run with -y.")
            return 2
        answer = input(
            f'Undo the last save "{subject}"? '
            f"This reverts the ck artifacts and drops the last "
            f"journal entry ({entry_count} lines, a .bak is kept). "
            "[y/N]: ")
        if answer.strip().lower() not in ("y", "yes"):
            print("Aborted — nothing changed.")
            return 2

    # 1) Journal: remove the last entry, keep a timestamped backup.
    from datetime import datetime as _dt
    stamp = _dt.now().strftime("%Y%m%d-%H%M%S")
    backup = journal_path.with_suffix(f".{stamp}.bak")
    backup.write_text(journal_text, encoding="utf-8")
    idx = journal_text.rfind(tail)
    trimmed = journal_text[:idx].rstrip("\n") + "\n"
    _atomic_write_text(journal_path, trimmed)

    # 2) Git: revert the save commit's effect on ck artifacts only.
    if not gith.revert_save_commit(ck.root):
        # Journal already trimmed; restore it so the two halves stay
        # consistent (fail-closed, no half-undone state).
        _atomic_write_text(journal_path, journal_text)
        _print_error(
            "ERROR: git reset failed — journal entry restored, "
            "nothing undone.")
        return 1
    print(f'[ok] Undone: "{subject}"')
    print(f"     Journal entry removed ({entry_count} lines; "
          f"backup: {backup.name}).")
    print("     ck artifacts reverted to the pre-save state "
          "(local only, nothing pushed).")
    return 0


def _run_diff(ck: ContextKeeper, *, stat: bool = False) -> int:
    """Run ``ck diff`` — plan changes since the last save commit.

    One implementation path for BOTH dispatch styles (argparse and
    legacy). Read-only: prints ``git diff HEAD`` restricted to the
    Context Keeper artifacts (``--stat`` for the compact summary).
    Exit codes: 0 clean or diff printed, 1 no Git repo / Git error.
    """
    from . import git as gith

    if not gith.is_git_repo(ck.root):
        _print_error(
            "ERROR: `ck diff` needs a Git repository. Initialize one "
            "with `ck save` (it offers to) or `git init`.")
        return 1
    result = (gith.diff_ck_stat(ck.root) if stat
              else gith.diff_ck(ck.root))
    if result.returncode not in (0, 1):
        _print_error(
            f"ERROR: git diff failed: {(result.stderr or '').strip()}")
        return 1
    out = (result.stdout or "").rstrip("\n")
    if not out:
        print("No changes since the last save commit "
              "(ck artifacts match HEAD).")
        return 0
    print(out)
    return 0


def _notify_due_lines(rows: list, *, scope: str) -> tuple[int, list]:
    """Render due/overdue rows; return (fired_count, lines).

    Shared by all notify scopes so the line format can never drift:
    ``[<status>] #<id> <title> (due <date>)[ [!] OVERDUE]``. Spaces
    prefix the line with the space name — a cron digest must say
    WHERE a deadline lives.
    """
    lines: list = []
    fired = 0
    for row in rows:
        if not (row["overdue"] or row["due_today"]):
            continue
        fired += 1
        overdue = " [!] OVERDUE" if row["overdue"] else ""
        where = f"{scope} " if scope else ""
        lines.append(
            f"[{where}{row['status']}] #{row['id']} {row['title']} "
            f"(due {row['due']}){overdue}")
    return fired, lines


def _run_notify(ck: ContextKeeper, rest: List[str]) -> int:
    """Run ``ck notify`` — deadline checks for cron (v0.13.5).

    One implementation path for BOTH dispatch styles. ``ck notify
    --check`` is QUIET: one line per ACTIVE task whose due date has
    arrived (today or past), no banner, no colour — pipe the output
    straight into a cron notifier. Exit codes: 0 nothing due, 1 at
    least one task is due/overdue, 2 usage or unbound-project errors.

    v0.14.7 scopes: ``--spaces`` checks every global space file (the
    plan is skipped), ``--all`` checks the project AND the spaces in
    one pass (one cron entry covers everything; project rows keep
    their unprefixed format, space rows are prefixed with the space
    name). The due-date logic is identical in every scope.
    """
    if "--check" not in rest:
        print("Usage: ck notify --check [--spaces|--all]")
        return 2
    unknown = [tok for tok in rest if tok != "--check"
               and tok not in ("--spaces", "--all")]
    if unknown:
        _print_error(
            "ERROR: ck notify accepts only --check, --spaces and --all "
            f"(got: {' '.join(unknown)}).")
        return 2
    check_spaces = "--spaces" in rest or "--all" in rest

    fired = 0
    out: list = []
    if "--spaces" not in rest or "--all" in rest:
        # Project scope (default, unchanged format).
        try:
            rows = ck.notify_check()
        except ValueError as e:
            _print_error(f"ERROR: {e}")
            return 2
        n, lines = _notify_due_lines(rows, scope="")
        fired += n
        out.extend(lines)
    if check_spaces:
        from . import spaces
        from .parser import parse_due
        from .core import _today
        from .models import TaskStatus
        today = _today()
        for name in spaces.space_order():
            if name == spaces.PROJECT_SPACE:
                continue
            try:
                mgr = spaces.SpaceManager(name)
            except ValueError:
                continue  # missing space file: nothing to check
            tl = mgr.load()
            for t in tl.tasks:
                if t.status == TaskStatus.DONE or not t.due:
                    continue
                parsed = parse_due(t.due)
                if parsed is None:
                    continue
                rows = [{
                    "id": t.id, "title": t.title,
                    "status": t.status.canonical_marker,
                    "due": t.due,
                    "overdue": parsed < today,
                    "due_today": parsed == today,
                }]
                n, lines = _notify_due_lines(rows, scope=name)
                fired += n
                out.extend(lines)
    for line in out:
        print(line)
    return 1 if fired else 0


def _run_export(ck: ContextKeeper, *, task_id: Optional[int] = None,
                with_errors: bool = False) -> int:
    """Run ``ck export`` — print the assembled context report.

    One implementation path for BOTH dispatch styles (argparse and
    legacy): the report goes to STDOUT verbatim (copy-paste clean,
    no ANSI styling), errors go through the standard ``ERROR:``
    channel with exit 1 (no project) / 2 (usage).
    """
    try:
        report = ck.export_report(task_id=task_id, with_errors=with_errors)
    except ValueError as e:
        _print_error(f"ERROR: {e}")
        return 1
    print(report)
    return 0


def _prompt_role_arg(rest: List[str]) -> Optional[str]:
    """Extract ``--role VALUE`` / ``--role=VALUE`` from legacy arguments."""
    for index, tok in enumerate(rest):
        if tok == "--role":
            return rest[index + 1] if index + 1 < len(rest) else ""
        if tok.startswith("--role="):
            return tok.split("=", 1)[1]
    return None


def _run_prompt(ck: ContextKeeper, *, role: Optional[str] = None,
                install: bool = False, force: bool = False) -> int:
    """Run ``ck prompt`` — print or install an AI system prompt.

    The default text is the payload ``ck init`` writes to
    ``.ck/prompt.md``; ``--role`` selects one of the embedded role
    prompts (architect / reviewer / maintainer). Printing needs no
    project root — the text is useful when pasting a system prompt into
    any assistant. ``--install`` writes the selected text to
    ``.ck/prompt.md`` and refuses to clobber a differing file unless
    ``--force`` is given, so a customized prompt is never lost by
    accident.
    """
    from . import prompts

    if role is not None and not role.strip():
        _print_error(
            "ERROR: `--role` requires a value (architect|reviewer|"
            "maintainer).")
        return 2
    try:
        text = prompts.role_prompt(role) if role else DEFAULT_PROMPT
    except ValueError as e:
        _print_error(f"ERROR: {e}")
        return 2
    if not install:
        sys.stdout.write(text if text.endswith("\n") else text + "\n")
        return 0
    target = ck.prompt_file
    # ``find_project_root`` returns the plain cwd for an UNINITIALIZED
    # directory, so ``prompt_file`` alone does not prove a project
    # exists: require the ``.ck/`` directory ``ck init`` creates.
    if target is None or ck.ck_path is None or not ck.ck_path.is_dir():
        _print_error(
            "ERROR: No active project found. Run 'ck init' in a "
            "project directory first.")
        return 1
    label = f".ck/prompt.md (role: {role})" if role else ".ck/prompt.md"
    try:
        if target.is_file():
            if target.read_text(encoding="utf-8") == text:
                _notice(ui.INFO, f"Already installed: {label}")
                return 0
            if not force:
                _print_error(
                    "ERROR: .ck/prompt.md already exists and differs "
                    "from the requested prompt.")
                print("    Re-run with --force to overwrite it, or run "
                      "`ck prompt --role <role>` to inspect the text "
                      "first.")
                return 2
        target.parent.mkdir(parents=True, exist_ok=True)
        from .core import _atomic_write_text
        _atomic_write_text(target, text)
    except OSError as e:
        _print_error(f"ERROR: Cannot write {target}: {e}")
        return 4
    _notice(ui.OK, f"Installed: {label}")
    return 0


def _run_ai_prompt(prompt: str, *, print_prompt: bool) -> int:
    """Shared tail of ``ck summarize`` / ``ck suggest``.

    ``--print-prompt`` is the offline escape hatch: print the exact
    prompt and exit 0 without touching the configured AI command.
    Otherwise the prompt is piped to ``CK_AI_CMD``. Exit codes:
    0 success, 2 missing/broken configuration, 1 command failure.
    """
    from . import ai

    if print_prompt:
        print(prompt)
        return 0
    try:
        answer = ai.run_prompt(prompt)
    except ai.AiNotConfigured as e:
        _print_error(f"ERROR: {e}")
        return 2
    except ai.AiError as e:
        _print_error(f"ERROR: {e}")
        return 1
    print(answer)
    return 0


def _run_summarize(ck: ContextKeeper, *, print_prompt: bool = False) -> int:
    """Run ``ck summarize`` (AI status digest on STDOUT)."""
    try:
        prompt = ck.ai_summary_prompt()
    except ValueError as e:
        _print_error(f"ERROR: {e}")
        return 1
    return _run_ai_prompt(prompt, print_prompt=print_prompt)


def _run_suggest(ck: ContextKeeper, *, note: bool = False,
                 print_prompt: bool = False) -> int:
    """Run ``ck suggest`` (AI-drafted commit message or process note)."""
    try:
        prompt = ck.ai_suggest_prompt(note=note)
    except ValueError as e:
        _print_error(f"ERROR: {e}")
        return 1
    return _run_ai_prompt(prompt, print_prompt=print_prompt)


def _legacy_dispatch(raw: List[str]) -> int:
    """Dispatch legacy positional invocations (preserves old UX)."""
    cmd, rest = raw[0], raw[1:]
    # `ck space …` validates its flags per ACTION inside
    # ``_run_space_mgmt`` (only ``delete`` accepts ``-y``), so the
    # command-level pre-pass is skipped here — otherwise it would
    # reject the flag (or accept it for the wrong action) before the
    # action-aware check ever runs. ``today`` similarly validates
    # ``migrate --name`` inside ``_run_today_command``.
    if cmd not in ("space", "today"):
        validated = _reject_unknown_flags(cmd, rest)
        if validated is None:
            return 2
        rest = validated
    # Inside a sandbox session, plain `ck` re-exports the active
    # project for every delegated subcommand (nested `ck` calls and
    # subprocesses banner against the same project without touching
    # the state file).
    if dev_context_active():
        active = active_sandbox_project()
        if active is not None:
            os.environ[SANDBOX_ACTIVE_ENV] = str(active)
    ck = ContextKeeper()
    notifiable = cmd in _NOTIFIER_COMMANDS
    try:
        if cmd == "init":
            ck.init(register="--register" in rest)
        elif cmd == "st":
            # Optional positional project name (`ck st <project_name>`)
            # + the documented view flags, all handled by the shared
            # runner so the argparse and legacy paths cannot drift.
            return _run_status(ck, rest)
        elif cmd == "dashboard":
            verbose = "-v" in rest or "--verbose" in rest
            print(ck.dashboard(verbose=verbose))
        elif cmd == "list":
            # Optional positional project name: `ck list <project_name>`
            # targets a registered project from ANY directory. With no
            # argument the core layer decides (inside a project ->
            # normal listing; outside -> explicit nested-project
            # discovery, never a silent arbitrary fallback).
            name = rest[0] if rest else None
            out, rc = ck.list_tasks(name)
            if rc:
                _print_error(out)
                return rc
            header = ck.list_context_banner(name)
            if header:
                print(header)
            print(out)
        elif cmd == "info":
            print(ck.info())
        elif cmd == "start":
            no_input = False
            assume_yes = False
            id_tokens: List[str] = []
            for tok in rest:
                if tok == "--no-input":
                    no_input = True
                elif tok in ("-y", "--yes"):
                    assume_yes = True
                else:
                    id_tokens.append(tok)
            if not id_tokens:
                print("Usage: ck start <ID>")
                return 2
            tid = _resolve_task_id(ck, id_tokens[0])
            if tid is None:
                _print_error(
                    f"ERROR: Invalid task ID: {id_tokens[0]!r}")
                return 2
            return _run_start_like(
                ck, "start", tid, no_input=no_input, assume_yes=assume_yes)
        elif cmd == "focus":
            no_input = False
            assume_yes = False
            id_tokens: List[str] = []
            for tok in rest:
                if tok == "--no-input":
                    no_input = True
                elif tok in ("-y", "--yes"):
                    assume_yes = True
                else:
                    id_tokens.append(tok)
            if not id_tokens:
                print("Usage: ck focus <ID>")
                return 2
            tid = _resolve_task_id(ck, id_tokens[0])
            if tid is None:
                _print_error(
                    f"ERROR: Invalid task ID: {id_tokens[0]!r}")
                return 2
            return _run_start_like(
                ck, "focus", tid, no_input=no_input, assume_yes=assume_yes)
        elif cmd == "migrate":
            spaces_only = "--spaces" in rest
            batch_all = "--all" in rest
            if spaces_only or batch_all:
                apply = "--apply" in rest or "-y" in rest or "--yes" in rest
                dry_run = "--dry-run" in rest
                if apply and dry_run:
                    _print_error(
                        "ERROR: `--apply` and `--dry-run` are mutually "
                        "exclusive.")
                    return 2
                return _run_batch_migrate(
                    apply=apply, spaces_only=spaces_only and not batch_all)
            apply = "--apply" in rest or "-y" in rest or "--yes" in rest
            dry_run = "--dry-run" in rest
            if apply and dry_run:
                _print_error(
                    "ERROR: `--apply` and `--dry-run` are mutually "
                    "exclusive.")
                return 2
            try:
                result = ck.migrate(dry_run=not apply)
            except ValueError as e:
                _print_error(f"ERROR: {e}")
                return 1
            except OSError as e:
                _print_error(f"ERROR: I/O error: {e}")
                return 4
            for line in result.messages:
                print(line)
            for line in result.errors:
                _print_error(line)
            if result.errors:
                return 1
            return 0
        elif cmd == "done":
            share = "--share" in rest
            rest = [tok for tok in rest if tok != "--share"]
            spec = rest[0] if rest else ""
            if not spec:
                # IMPLICIT FOCUS TARGET: `ck done` without arguments
                # completes the CURRENT FOCUS. Without a focus the
                # standard usage error applies (non-zero exit).
                focus_id = ck.current_focus_id()
                if focus_id is None:
                    print("Usage: ck done <ID|spec>")
                    return 2
                spec = str(focus_id)
            titles = _titles_for_spec(ck, spec) if share else []
            ids = ck.done(spec)
            _notice(ui.OK, f"Marked done: {', '.join(map(str, ids))}")
            if share:
                _share_done(ck, titles)
            if notifiable:
                _maybe_notify(ck)
        elif cmd == "plan":
            return _run_plan(ck)
        elif cmd == "link":
            return _run_link(rest)
        elif cmd in ("delete", "rm"):
            return _run_task_delete(cmd, rest)
        elif cmd == "add":
            if not rest:
                print("Usage: ck add <text>")
                return 2
            # ``--due YYYY-MM-DD`` is the ONLY flag: it must never
            # leak into the task title as literal text.
            due = ""
            share = False
            tokens: List[str] = []
            index = 0
            while index < len(rest):
                tok = rest[index]
                if tok == "--share":
                    share = True
                    index += 1
                    continue
                if tok == "--due":
                    if index + 1 >= len(rest):
                        print("Usage: ck add <text> --due YYYY-MM-DD")
                        return 2
                    due = rest[index + 1]
                    index += 2
                    continue
                tokens.append(tok)
                index += 1
            if not tokens:
                print("Usage: ck add <text>")
                return 2
            if due and parse_due(due) is None:
                _print_error(
                    "ERROR: Invalid --due date (YYYY-MM-DD expected): "
                    f"{due!r}")
                return 2
            text = " ".join(tokens)
            new_id = ck.add_task(text, due=due)
            echoed = text + (f" @due({due})" if due else "")
            _notice(ui.OK, f"Added task (id={new_id}): {echoed}")
            if share:
                _share_new_task(ck, text, due)
        elif cmd == "notify":
            return _run_notify(ck, rest)
        elif cmd == "move":
            if len(rest) < 2:
                print("Usage: ck move <ID> <position|top|bottom>")
                return 2
            rc = _run_reorder(ck, "move", rest)
            if rc:
                return rc
        elif cmd == "swap":
            if len(rest) < 2:
                print("Usage: ck swap <ID1> <ID2>")
                return 2
            rc = _run_reorder(ck, "swap", rest[:2])
            if rc:
                return rc
        elif cmd == "reorder":
            if not rest:
                print("Usage: ck reorder <ID1> <ID2> [<ID3> ...]")
                return 2
            rc = _run_reorder(ck, "reorder", rest)
            if rc:
                return rc
        elif cmd == "note":
            clear = "--clear" in rest
            show = "--list" in rest
            tokens = [t for t in rest if t not in ("--clear", "--list")]
            if clear and show:
                print("Usage: ck note <ID> <text> [--clear|--list]")
                return 2
            if not tokens:
                if show:
                    print(ck.notes())
                    return 0
                if clear:
                    active = ck.get_note()
                    if active is None:
                        _print_error(
                            "ERROR: No active task with process notes.")
                        return 2
                    info = ck.clear_notes(active["id"])
                    print(f"* Cleared {info['cleared']} note(s) for "
                          f"[{info['id']}]: {info['title']}")
                    return 0
                print("Usage: ck note <ID> <text>")
                return 2
            task_id = _resolve_task_id(ck, tokens[0]) if tokens else None
            if task_id is not None:
                if show:
                    print(ck.note_listing(task_id))
                    return 0
                if clear:
                    info = ck.clear_notes(task_id)
                    print(f"* Cleared {info['cleared']} note(s) for "
                          f"[{info['id']}]: {info['title']}")
                    return 0
                text = " ".join(tokens[1:])
                if not text:
                    _print_note_required("Usage: ck note <ID> <text>")
                    return 2
                info = ck.set_note(text, task_id=task_id)
            else:
                if show or clear:
                    print("Usage: ck note <ID> <text> [--clear|--list]")
                    return 2
                text = " ".join(tokens)
                info = ck.set_note(text)
            print(f"* Note saved for [{info['id']}]: {info['note']}")
        elif cmd == "notes":
            print(ck.notes())
        elif cmd == "desc":
            return _run_desc(ck, rest)
        elif cmd == "save":
            ck.save()
            if notifiable:
                _maybe_notify(ck)
        elif cmd == "diff":
            return _run_diff(ck, stat="--stat" in rest)
        elif cmd == "undo":
            return _run_undo(
                ck, assume_yes=("-y" in rest or "--yes" in rest))
        elif cmd == "edit":
            ck.edit_plan()
        elif cmd == "log":
            if "--all" in rest:
                print(ck.read_full_history())
            else:
                ck.edit_log()
        elif cmd == "prompt":
            return _run_prompt(
                ck, role=_prompt_role_arg(rest),
                install=("--install" in rest),
                force=("--force" in rest))
        elif cmd == "summarize":
            return _run_summarize(
                ck, print_prompt=("--print-prompt" in rest))
        elif cmd == "suggest":
            return _run_suggest(
                ck, note=("--note" in rest),
                print_prompt=("--print-prompt" in rest))
        elif cmd == "export":
            task_id: Optional[int] = None
            with_errors = False
            tokens = list(rest)
            index = 0
            while index < len(tokens):
                tok = tokens[index]
                if tok == "--task":
                    if index + 1 >= len(tokens):
                        _print_error("ERROR: `--task` requires a task ID.")
                        return 2
                    try:
                        task_id = int(tokens[index + 1])
                    except ValueError:
                        _print_error(
                            f"ERROR: Invalid task ID: {tokens[index + 1]!r}")
                        return 2
                    index += 2
                    continue
                if tok.startswith("--task="):
                    try:
                        task_id = int(tok.split("=", 1)[1])
                    except ValueError:
                        _print_error(
                            f"ERROR: Invalid task ID: {tok!r}")
                        return 2
                    index += 1
                    continue
                if tok == "--with-errors":
                    with_errors = True
                    index += 1
                    continue
                # _reject_unknown_flags already filtered the flag set;
                # anything reaching here is a stray positional.
                _print_error(
                    "ERROR: Usage: ck export [--task <ID>] "
                    "[--with-errors]")
                return 2
            return _run_export(ck, task_id=task_id,
                               with_errors=with_errors)
        elif cmd == "register":
            name = None
            path = None
            i = 0
            while i < len(rest):
                tok = rest[i]
                if tok in ("-n", "--name") and i + 1 < len(rest):
                    name = rest[i + 1]
                    i += 2
                elif tok == "--path" and i + 1 < len(rest):
                    path = rest[i + 1]
                    i += 2
                else:
                    i += 1
            target = Path(path).resolve() if path else None
            entry = ck.register(path=target, name=name)
            _notice(ui.OK, f"Registered: {entry.name} -> {entry.path}")
        elif cmd == "unregister":
            path = None
            name = None
            for i, tok in enumerate(rest):
                if tok == "--path" and i + 1 < len(rest):
                    path = rest[i + 1]
                elif not tok.startswith("-"):
                    name = tok
            target = Path(path).resolve() if path else None
            removed = ck.unregister(path=target, name=name)
            if removed:
                _notice(ui.OK, "Unregistered.")
            else:
                _notice(ui.INFO, "Not in registry.")
        elif cmd == "prune":
            pruned = ck.prune()
            if pruned:
                print(f"Pruned {len(pruned)} missing entries:")
                for p in pruned:
                    print(f"   * {p}")
                _notice(ui.OK, f"Summary: {len(pruned)} project(s) "
                          "purged from the global registry.")
            else:
                _notice(ui.OK, "Nothing to prune.")
        elif cmd in ("today", "week", "month", "year"):
            return _run_daily_command(cmd, rest)
        elif cmd in ("local", "remote"):
            return _run_space_command(cmd, rest)
        elif cmd == "space":
            return _run_space_mgmt(rest)
        elif cmd == "install":
            _install_user(dev="--dev" in rest or is_dev_entrypoint())
        elif cmd == "uninstall":
            _uninstall_user()
        elif cmd == "update":
            return _do_update(ck)
        elif cmd in ("dev", "ck-clean"):
            # `ck dev clean`, bare `ck dev` (hint), `ck ck-clean`.
            return _run_dev_command(rest[0] if cmd == "dev" and rest else
                                    ("clean" if cmd == "ck-clean" else None))
        elif cmd == "sandbox":
            # `ck sandbox setup` / `ck sandbox clean` (ck-dev entry).
            return _run_sandbox_command(rest[0] if rest else None)
        elif cmd == "exit":
            # Only the dev entrypoint owns `exit`; plain `ck exit` is
            # rejected earlier in main() before dispatch.
            return exit_sandbox()
        elif cmd == "help":
            print(render_help())
        else:
            print(f"Unknown command: {cmd!r}. Use `ck --help`.")
            return 2
        return 0
    except KeyError as e:
        _print_error(f"ERROR: {e}")
        return 2
    except ValueError as e:
        _print_error(f"ERROR: {e}")
        return 2
    except (LockTimeoutError, RegistryCorruptError) as e:
        _print_error(f"ERROR: {e}")
        return 3
    except EOFError:
        # Non-interactive stdin (piped / /dev/null / Ctrl-D) on an
        # interactive prompt — abort cleanly instead of a traceback.
        _print_error("ERROR: Non-interactive input: command aborted.")
        return 4
    except UnicodeDecodeError as e:
        _print_error(f"ERROR: Cannot decode file contents as UTF-8: {e}")
        return 4
    except OSError as e:
        _print_error(f"ERROR: I/O error: {e}")
        return 4


# ---------------------------------------------------------------------- #
# Out-of-project spaces (ck local / ck remote)
# ---------------------------------------------------------------------- #

def _run_daily_command(space: str, rest: List[str]) -> int:
    """Dispatch ``ck <daily> *`` — the daily/period journal surface.

    ``today`` (v0.12.0) plus the v0.14.0 period journals ``week`` /
    ``month`` / ``year`` share one lifecycle: ``init`` manages the
    journal itself (``migrate`` is the legacy-``today`` rename only),
    ``save`` / ``log`` are refused (a journal has no HISTORY.md), and
    every ordinary task action is delegated to the shared space engine
    AFTER the lazy period rollover. A bare ``ck <daily>`` is the
    documented shortcut for ``ck <daily> list`` (the flat view).
    """
    from . import spaces

    action = rest[0] if rest else "list"
    args = rest[1:]

    if action == "init":
        if args:
            _print_error(
                f"ERROR: `ck {space} init` takes no arguments.")
            return 2
        try:
            info = spaces.init_daily_space(space)
        except ValueError as e:
            _notice(ui.ERR, str(e))
            return 1
        if info["already"]:
            _notice(ui.OK, f"Already initialized for {info['date']}.")
        else:
            _notice(
                ui.OK,
                f"Initialized daily space '{space}' for {info['date']}.")
        return 0

    if action == "migrate":
        if space != "today":
            _print_error(
                f"ERROR: Unknown `ck {space}` action: 'migrate'\n"
                "   'migrate' renames the LEGACY 'today' space only.")
            return 2
        new_name = "todo"
        if args:
            if args[0] == "--name" and len(args) == 2:
                new_name = args[1]
            elif args[0].startswith("--name=") and len(args) == 1:
                new_name = args[0].split("=", 1)[1]
            else:
                print("Usage: ck today migrate [--name <new>]")
                return 2
        status = spaces.today_status()
        if status == "active":
            _notice(
                ui.ERR,
                "'today' is already a daily journal. Nothing to migrate.")
            return 1
        if status != "legacy":
            _notice(ui.ERR, "No legacy 'today' space to migrate.")
            return 1
        if (new_name == "today"
                or spaces._space_exists_anywhere(new_name)):
            _notice(ui.ERR, f"Space '{new_name}' already exists.")
            return 1
        _notice(ui.INFO, f"Renaming legacy 'today' → '{new_name}'.")
        try:
            spaces.rename_space("today", new_name)
        except ValueError as e:
            _notice(ui.ERR, str(e))
            return 1
        _notice(
            ui.OK,
            "Done. Run `ck today init` to create the daily journal.")
        return 0

    if action in ("save", "log"):
        _notice(
            ui.ERR, f"'{action}' is not available for daily spaces.")
        return 1

    if action not in _SPACE_ACTIONS:
        _print_error(
            f"ERROR: Unknown `ck {space}` action: {action!r}\n"
            f"   Usage: ck {space} [st|list|add|start|done|move|swap|"
            f"reorder|note|notes|edit|dashboard|init"
            + ("|migrate]" if space == "today" else "]"))
        return 2

    status = spaces.daily_status(space)
    if status == "none":
        _notice(
            ui.ERR,
            f"Daily space '{space}' is not initialized. "
            f"Run `ck {space} init`.")
        return 1
    if status == "active":
        rolled = spaces.maybe_rollover_daily(space)
        if rolled["missing"]:
            _notice(ui.WARN,
                    f"{space}.md was missing, recreated empty.")
        if rolled["rolled"]:
            _notice(
                ui.OK,
                f"Rolled over {rolled['old']} → {rolled['new']}: "
                f"removed {rolled['removed']} completed, "
                f"carried over {rolled['carried']}.")
    # A bare ``ck <daily>`` is the documented shortcut for the list view.
    return _run_space_command(space, rest or ["list"])


def _run_space_command(space: str, rest: List[str]) -> int:
    """Dispatch ``ck <space> <action>`` for ANY space.

    Works identically for the built-in defaults (``local`` /
    ``remote``) and every dynamic space discovered in
    ``~/.config/ck/spaces/``. Accepted actions:

    - ``add <text>``          — append a new open task;
    - ``list``                — pipe-friendly task listing. For a
                                 DAILY space this is a flat list
                                 under the dated header;
    - ``st`` / ``status``     — detailed status view (same
                                 layout as ``ck st``: header,
                                 progress, current focus, notes,
                                 work context). For a DAILY space
                                 this is an exact alias of ``list``.
                                 Accepts the same view flags as
                                 ``ck st``: ``-l`` (list), ``-e``
                                 (edit), ``-g`` (global dashboard);
    - ``done <ID|range>``     — mark task(s) done (bare form
                                 completes the space's CURRENT
                                 FOCUS, mirroring ``ck done``);
    - ``move <ID> <pos>``     — move an active task to a 1-based
                                 position (``top`` / ``bottom``);
    - ``swap <ID1> <ID2>``    — exchange two active tasks;
    - ``reorder <ID...>``     — set the relative order of active
                                 tasks (listed IDs first);
    - ``focus <ID>``          — focus a task, demoting any other
                                 focus (``0`` resets focus);
    - ``start <ID>``          — alias for ``focus <ID>``;
    - ``note <ID> <text>``    — attach a process note to a task;
    - ``notes``               — list every active process note
                                 (focused task + paused/unfocused
                                 tasks);
    - ``edit``                — open the space's Markdown file in
                                 the user's editor (resolved with
                                 the project's standard editor
                                 resolution logic);
    - ``dashboard``           — alias for ``ck dashboard``
                                 (``-v`` adds the detailed
                                 PREV/FOCUS/NEXT blocks).

    All mutations go through the centralized
    :class:`cklib.spaces.SpaceManager`, which re-uses the core
    Task/Plan parsing and editing engine on the space's Markdown
    file. Strictly explicit: there are no aliases (``-s`` / ``sm``
    / ``host`` / ``-m`` / ``virtual`` are deliberately unsupported
    unless a matching space file exists) and an unknown action is
    an error.
    """
    from . import spaces

    action = rest[0] if rest else ""
    # Flag validity is decided by the ACTION (see
    # ``_SPACE_ACTION_FLAGS``): `ck local st -l` is valid,
    # `ck local add -l` is not. Errors name the full invocation
    # (`ck local st`) so the fix is obvious.
    validated = _reject_unknown_flags(
        f"{space} {action}" if action else space, rest,
        allowed=_SPACE_ACTION_FLAGS.get(action, frozenset()))
    if validated is None:
        return 2
    rest = validated

    usage = (
        f"Usage: ck {space} "
        "<add <text>|list|st|status [-l|-e|-g]|done <ID|range>|"
        "move <ID> <pos|top|bottom>|swap <ID1> <ID2>|"
        "reorder <ID...>|focus <ID>|start <ID>|note <ID> <text>|notes|"
        "edit|dashboard [-v]>"
    )
    if not rest:
        # Daily spaces are flat journals: a bare invocation means
        # ``list``. Non-daily spaces keep their usage error.
        if space in spaces.DAILY_SPACES:
            rest = ["list"]
        else:
            print(usage)
            return 2
    action, args = rest[0], rest[1:]

    # `create` lets the `add` action materialize a brand-new
    # dynamic space lazily (the built-ins behave the same way);
    # every other action on a missing space file is a clean error.
    try:
        mgr = spaces.SpaceManager(space, create=(action == "add"))
    except ValueError as e:
        _print_error(f"ERROR: {e}")
        return 2

    if action == "add":
        if not args:
            print(f"Usage: ck {space} add <text>")
            return 2
        # ``--due YYYY-MM-DD`` is the ONLY flag: it must never leak
        # into the task title as literal text (project `ck add`
        # parity, v0.13.5).
        due = ""
        tokens: List[str] = []
        index = 0
        while index < len(args):
            tok = args[index]
            if tok == "--due":
                if index + 1 >= len(args):
                    print(f"Usage: ck {space} add <text> --due YYYY-MM-DD")
                    return 2
                due = args[index + 1]
                index += 2
                continue
            tokens.append(tok)
            index += 1
        if not tokens:
            print(f"Usage: ck {space} add <text>")
            return 2
        if due and parse_due(due) is None:
            _print_error(
                "ERROR: Invalid --due date (YYYY-MM-DD expected): "
                f"{due!r}")
            return 2
        text = " ".join(tokens)
        new_id = mgr.add_task(text, due=due)
        echoed = text + (f" @due({due})" if due else "")
        _notice(ui.OK,
                f"Added task to {space} space (id={new_id}): {echoed}")
        return 0

    if action == "list":
        if args:
            _print_error(f"ERROR: `ck {space} list` takes no arguments.")
            return 2
        print(mgr.list_tasks())
        return 0

    if action in ("st", "status"):
        # VIEW FLAGS: `ck <space> st -l/-e/-g` are exact synonyms of
        # `ck <space> list/edit/dashboard`, checked in the same order
        # as the project `ck st` dispatcher.
        if "-l" in args or "--list" in args:
            print(mgr.list_tasks())
            return 0
        if "-e" in args or "--edit" in args:
            mgr.edit()
            return 0
        if "-g" in args or "--global" in args:
            print(ContextKeeper().dashboard())
            return 0
        if args:
            _print_error(f"ERROR: `ck {space} st` takes no arguments.")
            return 2
        print(mgr.status())
        return 0

    if action == "dashboard":
        # `ck <space> dashboard` is a direct alias of the global
        # dashboard (the dashboard is global state, never
        # space-scoped — `-v` adds the detailed blocks).
        if [a for a in args if a not in ("-v", "--verbose")]:
            _print_error(
                f"ERROR: `ck {space} dashboard` takes no arguments.")
            return 2
        verbose = "-v" in args or "--verbose" in args
        print(ContextKeeper().dashboard(verbose=verbose))
        return 0

    if action == "notes":
        if args:
            _print_error(
                f"ERROR: `ck {space} notes` takes no arguments.")
            return 2
        print(mgr.notes())
        return 0

    if action == "edit":
        if args:
            _print_error(f"ERROR: `ck {space} edit` takes no arguments.")
            return 2
        mgr.edit()
        return 0

    if action == "done":
        spec = args[0] if args else ""
        if not spec:
            # IMPLICIT FOCUS TARGET: bare `ck <space> done` completes
            # the CURRENT FOCUS of the space (usage error without one).
            focus_id = mgr.current_focus_id()
            if focus_id is None:
                print(f"Usage: ck {space} done <ID|range|list>")
                return 2
            spec = str(focus_id)
        ids = mgr.done(spec)
        _notice(ui.OK, f"Marked done: {', '.join(map(str, ids))}")
        return 0

    if action in ("move", "swap", "reorder"):
        return _run_space_reorder(mgr, space, action, args)

    if action in ("focus", "start"):
        # `start` is an exact alias of `focus` (command parity
        # with the project-level `ck start <ID>`).
        if not args:
            print(f"Usage: ck {space} {action} <ID>")
            return 2
        tid = _resolve_task_id(mgr, args[0])
        if tid is None:
            _print_error(f"ERROR: Invalid task ID: {args[0]!r}")
            return 2
        # IDEMPOTENCY: re-focusing the already-focused task is a
        # clean no-op — no plan mutation.
        if tid > 0 and mgr.already_focused(tid):
            print(f"Task #{tid} is already focused.")
            return 0
        result = mgr.focus(tid)
        if result["task_id"] > 0:
            print(f"-> Focused [{result['task_id']}]: {result['title']}")
        else:
            _notice(ui.OK, "Focus reset.")
        if result.get("demoted_id") is not None:
            _notice(ui.INFO, f"Task #{result['demoted_id']} "
                             f"{result['demoted_title']} parked as [~] "
                             "(paused).")
        return 0

    if action == "note":
        clear = "--clear" in args
        show = "--list" in args
        tokens = [a for a in args if a not in ("--clear", "--list")]
        usage_note = f"Usage: ck {space} note <ID> <text> [--clear|--list]"
        if clear and show:
            print(usage_note)
            return 2
        if not tokens:
            if show:
                print(mgr.notes())
                return 0
            if clear:
                focus_id = mgr.current_focus_id()
                if focus_id is None:
                    _print_error(
                        f"ERROR: No focused task in space '{space}'.")
                    return 2
                info = mgr.clear_notes(focus_id)
                print(f"* Cleared {info['cleared']} note(s) for "
                      f"[{info['id']}]: {info['title']}")
                return 0
            print(usage_note)
            return 2
        try:
            tid = _resolve_task_id(mgr, tokens[0])
        except (KeyError, ValueError, OSError):
            tid = None
        if tid is None:
            _print_error(f"ERROR: Invalid task ID: {tokens[0]!r}")
            return 2
        if show:
            print(mgr.note_listing(tid))
            return 0
        if clear:
            info = mgr.clear_notes(tid)
            print(f"* Cleared {info['cleared']} note(s) for "
                  f"[{info['id']}]: {info['title']}")
            return 0
        text = " ".join(tokens[1:])
        if not text:
            _print_note_required(f"Usage: ck {space} note <ID> <text>")
            return 2
        info = mgr.set_note(tid, text)
        print(f"* Note saved for [{info['id']}]: {info['note']}")
        return 0

    _print_error(
        f"ERROR: Unknown `ck {space}` action: {action!r}\n   {usage}"
    )
    return 2


# ---------------------------------------------------------------------- #
# Shell completion (ck completion bash|zsh)
# ---------------------------------------------------------------------- #

def _run_completion(rest: List[str]) -> int:
    """Print a shell completion script, or dynamic completion names.

    ``ck completion bash`` / ``ck completion zsh`` write the script to
    STDOUT (so ``eval "$(ck completion zsh)"`` just works).

    ``ck completion --list-projects`` emits one registered project per
    line; ``--list-spaces`` emits the current space sequence (including
    the virtual ``project`` row) in persisted ``spaces_order``. Both
    are internal helpers the generated scripts call on TAB through a
    per-call ``_ck_bin`` resolver: an executable ``CK_BIN`` (exported
    by ``ck-dev``) wins, otherwise the ``ck`` on ``PATH`` is used; empty
    output when nothing exists, and NEVER a traceback or diagnostic —
    completion must not pollute the prompt. The project read is
    thread/process-safe (``*.lock``) via
    :func:`cklib.registry.list_projects`; the space read is a pure
    reconciliation of the persisted sequence.
    """
    from .completion import (
        SUPPORTED_SHELLS,
        list_project_names,
        list_space_names,
        script_for,
    )

    positions: List[str] = []
    for tok in rest:
        if tok == "--list-projects":
            for name in list_project_names():
                print(name)
            return 0
        if tok == "--list-spaces":
            for name in list_space_names():
                print(name)
            return 0
        if tok.startswith("-") and tok != "-":
            _print_error(
                f"ERROR: Unknown flag for `ck completion`: {tok}\n"
                "   Run `ck --help` for usage."
            )
            return 2
        positions.append(tok)

    if not positions:
        print(f"Usage: ck completion <{'|'.join(SUPPORTED_SHELLS)}>")
        return 2
    try:
        script = script_for(positions[0])
    except ValueError as e:
        _print_error(f"ERROR: {e}")
        return 2
    # sys.stdout.write (not print) so the script ends with exactly one
    # newline — it is parsed by the shell, not read by a human.
    sys.stdout.write(script)
    return 0


# ---------------------------------------------------------------------- #
# Dev-mode sandbox utilities (ck dev clean / ck-clean)
# ---------------------------------------------------------------------- #

def _run_dev_command(action: Optional[str]) -> int:
    """Dispatch ``ck dev <action>`` / ``ck-clean`` subcommands.

    - ``setup``: build the isolated mock environment in ``.sandbox/``
      (same as ``ck sandbox setup``).
    - ``clean``: safely remove ``.sandbox/`` (same as ``ck-clean``).

    Returns a process exit code. Unknown or missing actions print a
    usage hint to stdout and return 2 (no tracebacks, no side
    effects).
    """
    from .sandbox import clean_sandbox
    from .sandbox_setup import setup_sandbox

    if action == "setup":
        return 0 if setup_sandbox() else 1
    if action == "clean":
        return 0 if clean_sandbox() else 1
    if action == "emulate":
        return _run_emulate_command()
    if action is None:
        print("Usage: ck dev <setup|clean|emulate>")
        return 2
    print(
        f"Unknown dev action: {action!r}. "
        "Usage: ck dev <setup|clean|emulate>"
    )
    return 2


def _run_emulate_command() -> int:
    """Guarded entry for ``ck dev emulate`` (history stress emulator).

    SAFETY GUARD: the emulator writes ONLY under ``sandbox_root()``;
    it is refused unless a sandbox context is actually present —
    either an active dev session (``CK_SANDBOX``/``CK_DEV``) or an
    existing ``.sandbox/`` directory. Outside a sandbox the command
    terminates with a warning and exit code 1, creating nothing.
    """
    from .emulate import run_emulation
    from .sandbox import is_dev_mode, sandbox_root

    if not is_dev_mode() and not sandbox_root().is_dir():
        _notice(ui.INFO, "Not in sandbox mode — emulator aborted.")
        return 1
    return run_emulation()


def clean_sandbox_entrypoint() -> int:
    """Console-script entrypoint for ``ck-clean`` (pyproject)."""
    return _run_dev_command("clean")


# ---------------------------------------------------------------------- #
# Sandbox environment utilities (ck sandbox setup / clean)
# ---------------------------------------------------------------------- #

def _run_sandbox_command(action: Optional[str]) -> int:
    """Dispatch ``ck sandbox <action>`` subcommands.

    - ``setup``: build the isolated mock environment in ``.sandbox/``
      (bulk test data generation — registered/unregistered/missing
      projects, 100+ history entries, mock archives).
    - ``clean``: safely remove ``.sandbox/`` (same as ``ck-clean``).

    Returns a process exit code. Unknown or missing actions print a
    usage hint to stdout and return 2 (no tracebacks, no side
    effects — mirrors ``ck dev``).
    """
    from .sandbox import clean_sandbox
    from .sandbox_setup import setup_sandbox

    if action == "setup":
        return 0 if setup_sandbox() else 1
    if action == "clean":
        return 0 if clean_sandbox() else 1
    if action is None:
        print("Usage: ck sandbox <setup|clean>")
        return 2
    print(
        f"Unknown sandbox action: {action!r}. "
        "Usage: ck sandbox <setup|clean>"
    )
    return 2


# ---------------------------------------------------------------------- #
# Self-update (git pull --ff-only)
# ---------------------------------------------------------------------- #

def _do_update(ck: ContextKeeper) -> int:
    """Run ``ck update`` end-to-end and translate the result to exit code."""
    result = ck.update()
    if result.ok:
        _notice(ui.OK, f"{result.message}")
        # Static-snapshot refresh applies to the GIT flow only: a
        # standalone install was just refreshed (and re-linked) in
        # place by its own installer.
        if result.action == "updated":
            _refresh_installed_copy()
        return 0
    # Non-ok: the message is the user-facing diagnostic.
    _print_error(f"ERROR: {result.message}")
    return 1 if result.action != "abort" else 1


def _refresh_installed_copy() -> None:
    """Re-snapshot an existing production install after ``ck update``.

    Static-snapshot contract: production changes ONLY on an explicit
    ``ck install`` / ``ck update``. When nothing is installed the
    update stays a pure checkout pull — no surprise installation.
    Best-effort: a refresh failure keeps the update's success status.
    """
    target = _user_bin_dir() / "ck"
    if not (target.exists() or target.is_symlink()):
        return
    source = _resolve_install_source("ck")
    if source is None:
        _notice(ui.WARN, "An installed copy exists but no launcher "
                   "source was found; run `ck install` from the "
                   "checkout to refresh it.")
        return
    _notice(ui.INFO, "Refreshing installed production copy ...")
    _install_physical_copy(source, target)


# ---------------------------------------------------------------------- #
# User-level install (no sudo): physical binary copy in ~/.local/bin   #
# ---------------------------------------------------------------------- #

_DEV_SCRIPT_NAME = "ck-dev"


def _user_bin_dir() -> Path:
    """The user bin directory that owns the production ``ck`` copy.

    ``$USER_BIN`` overrides the default (``~/.local/bin``).
    """
    env = os.environ.get("USER_BIN", "").strip()
    if env:
        return Path(env).expanduser()
    return USER_INSTALL_PATH.parent


def _resolve_install_source(script_name: str) -> Optional[Path]:
    """Locate the repo script (``ck``) to physically install.

    Resolution order:

    1. ``$0`` when its basename matches ``script_name`` — handles
       ``./ck install`` and invocations through an existing symlink
       or the installed copy itself (``resolve()`` follows the link
       back to the real file).
    2. The script bundled next to the ``cklib`` package
       (``$REPO_ROOT/<script_name>``).

    Returns None when neither exists (e.g. a pip installation
    without a checkout): the caller reports a clean error.
    """
    if sys.argv:
        candidate = Path(sys.argv[0]).resolve()
        if candidate.name == script_name and candidate.exists():
            return candidate
    bundled = Path(__file__).resolve().parent.parent / script_name
    if bundled.exists():
        return bundled.resolve()
    return None


def _refuse_global_mutation_in_dev_mode(action: str) -> bool:
    """Print a clean refusal when dev mode targets the GLOBAL install.

    DEV-MODE GUARDRAIL (spec): dev-mode execution/testing must never
    touch, overwrite or mutate global system binaries
    (``~/.local/bin/ck``) or global state (``~/.config/ck/``).
    Returns True when a refusal was printed (caller must bail).
    """
    if not is_dev_mode():
        return False
    _notice(ui.WARN, f"Dev mode: `{action}` would mutate the global "
               f"installation ({USER_INSTALL_PATH}, "
               f"{SNAPSHOT_INSTALL_DIR}).")
    print(
        "    Sandbox sessions never touch global state — run this "
        "command outside dev mode (plain `ck` without CK_SANDBOX)."
    )
    return True


def _install_user(dev: bool = False) -> None:
    """Install production ``ck`` as a PHYSICAL copy (never a symlink).

    ``dev=False`` (default) performs the production install: the
    launcher is copied byte-for-byte to ``$USER_BIN/ck`` (0755) and
    the running ``cklib`` package is snapshotted to
    ``SNAPSHOT_INSTALL_DIR`` so the installed binary is a STANDALONE
    static snapshot — editing the checkout never changes its behavior
    until ``ck install`` / ``ck update`` explicitly re-runs.

    ``dev=True`` (``ck install --dev`` or the ``ck-dev`` entrypoint)
    is DEPRECATED: global dev entrypoints are purged. Dev mode runs
    strictly via local binary execution from the checkout (or sandbox
    environment): ``./ck-dev``. Nothing is installed.
    """
    if dev:
        _notice(ui.WARN, "Deprecated: `ck install --dev` no longer "
                   "creates ~/.local/bin/ck-dev.")
        print(
            "    Dev mode runs via local binary execution from the "
            "checkout: ./ck-dev <command>"
        )
        print("    (no global dev entrypoint is installed).")
        print("    Production install (physical copy): ./ck install")
        return
    if _refuse_global_mutation_in_dev_mode("install"):
        return
    source = _resolve_install_source("ck")
    if source is None:
        _print_error("ERROR: Cannot locate source: ck")
        return
    _install_physical_copy(source, _user_bin_dir() / "ck")


def _install_physical_copy(source: Path, target: Path) -> None:
    """Physically copy the launcher and snapshot ``cklib`` (production).

    Production isolation contract:

    - ``target`` becomes a REGULAR executable file (0755) — never a
      symlink — so production is a static snapshot decoupled from the
      checkout.
    - ANY existing entry at ``target`` (a symlink left by an older
      install, a stale copy) is force-removed first (``rm -f`` /
      ``unlink``): copying through a surviving symlink would write
      THROUGH it into the checkout and silently re-couple production
      to development sources.
    - The running ``cklib`` package is snapshotted to
      ``SNAPSHOT_INSTALL_DIR/cklib`` (bytecode caches excluded); the
      copied launcher resolves that snapshot when no ``cklib`` sits
      next to it (installed-snapshot fallback in the ``ck`` launcher).
    """
    target.parent.mkdir(parents=True, exist_ok=True)

    # Read the launcher payload BEFORE touching the target: the source
    # may BE the target (self-reinstall through the installed copy),
    # so the copy must not race its own removal.
    try:
        payload = source.read_bytes()
    except OSError as e:
        _print_error(f"ERROR: Cannot read launcher {source}: {e}")
        return

    # 1. Snapshot the running cklib package (static production copy).
    snapshot = SNAPSHOT_INSTALL_DIR
    try:
        if snapshot.is_dir():
            shutil.rmtree(snapshot)
        elif snapshot.exists() or snapshot.is_symlink():
            snapshot.unlink()
        snapshot.mkdir(parents=True)
        shutil.copytree(
            Path(__file__).resolve().parent,  # the running cklib/
            snapshot / "cklib",
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
        shutil.copy2(source, snapshot / source.name)
    except OSError as e:
        _print_error(
            f"ERROR: Could not write package snapshot {snapshot}: {e}"
        )
        return

    # 2. Force-remove any existing entry (symlink or file) at the
    #    target — never copy through a link.
    try:
        if target.is_symlink() or target.exists():
            target.unlink()
    except OSError as e:
        _print_error(f"ERROR: Could not remove existing {target}: {e}")
        return

    # 3. Write the physical copy (staged + atomic replace) as 0755.
    staged = target.with_name(target.name + ".new")
    try:
        staged.write_bytes(payload)
        staged.chmod(0o755)
        os.replace(staged, target)
    except OSError as e:
        _print_error(f"ERROR: Could not write {target}: {e}")
        try:
            staged.unlink(missing_ok=True)
        except OSError:
            pass
        return

    _notice(ui.OK, f"Installed (physical copy): {target}")
    _notice(ui.OK, f"Package snapshot: {snapshot / 'cklib'}")
    print(
        "Production is a static snapshot: re-run `ck install` (or "
        "`ck update`) after changing the checkout."
    )
    print("Run: ck --help")


def _uninstall_user() -> None:
    """Remove the user-level production install and dev leftovers.

    ``ck uninstall`` tears down the whole user installation:

    DEV-MODE GUARDRAIL: refuses (clean message, exit-code-free no-op)
    when dev mode is active — a sandbox session must never remove the
    global binary or the package snapshot.

    - ``$USER_BIN/ck`` — the physical copy written by ``ck install``
      (regular file), or a legacy symlink from older versions;
    - ``$USER_BIN/ck-dev`` — the legacy dev entrypoint created by the
      removed ``ck install --dev`` (purged when present);
    - the ``cklib`` package snapshot directory.

    Directories at the bin paths are refused (never deleted); missing
    paths are reported gracefully.
    DEV-MODE GUARDRAIL: refuses with a clean message (no mutation)
    when dev mode is active — a sandbox session must never remove the
    global binary or the package snapshot.
    """
    if _refuse_global_mutation_in_dev_mode("uninstall"):
        return
    bin_dir = _user_bin_dir()
    targets = (bin_dir / "ck", bin_dir / _DEV_SCRIPT_NAME)
    for target in targets:
        if not target.exists() and not target.is_symlink():
            _notice(ui.INFO, f"Not installed at {target}.")
            continue
        if target.is_dir() and not target.is_symlink():
            _notice(ui.WARN, f"{target} is a directory. Refusing to delete.")
            continue
        try:
            target.unlink()
            _notice(ui.OK, f"Removed: {target}")
        except OSError as e:
            _print_error(f"ERROR: Could not remove {target}: {e}")
    _remove_package_snapshot()


def _remove_package_snapshot() -> None:
    """Best-effort removal of the ``cklib`` snapshot directory."""
    snapshot = SNAPSHOT_INSTALL_DIR
    if not (snapshot / "cklib" / "__init__.py").is_file():
        return
    try:
        shutil.rmtree(snapshot)
        _notice(ui.OK, f"Removed package snapshot: {snapshot}")
    except OSError as e:
        _print_error(f"ERROR: Could not remove {snapshot}: {e}")


if __name__ == "__main__":
    sys.exit(main())
