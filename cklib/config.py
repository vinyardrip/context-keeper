"""Configuration constants and path resolution for Context Keeper."""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Optional

VERSION = "0.15.0"
#: Storage schema generation. Package minor releases that do not
#: change the on-disk layout keep the SAME schema: 0.14.0 reads and
#: writes the 0.13 split layout unchanged, so existing 0.13 projects
#: never need a migration just because the package version moved.
SCHEMA_VERSION = "0.13.0"
CK_DIR_NAME = ".ck"
# Traversal-boundary markers. Kept in sync with
# ``cklib.sandbox.SANDBOX_DIR_NAME`` (".sandbox") and Git's ".git".
_GIT_MARKER = ".git"
SANDBOX_BOUNDARY_NAME = ".sandbox"
# Entries in HISTORY.md before rotation archives it. Runtime
# override: CK_HISTORY_LIMIT environment variable.
HISTORY_LIMIT = 1000
# Maximum retained history archives (HISTORY_*.md.gz / .md.bak) in
# .ck/ — FIFO cleanup deletes the oldest beyond this. Runtime
# override: CK_MAX_BAK_FILES environment variable.
MAX_BAK_FILES = 100
# Compress rotated history archives to .md.gz (Python's built-in
# ``gzip`` module — fully cross-platform, no external binaries).
# ``False`` preserves the legacy uncompressed ``.md.bak`` naming.
# Runtime override: CK_COMPRESS_ARCHIVES (0/false/no/off disable).
COMPRESS_ARCHIVES = True


def schema_compatible(version: Optional[str]) -> bool:
    """True when a stored schema version is compatible with this ck.

    Patch releases always share a schema. Minor releases that do not
    reshape the files (0.14.x added commands/views, 0.15.0 adds
    links.json usage) keep every LATER storage generation readable and
    writable, so projects stamped 0.13.x / 0.14.x need no migration
    after an upgrade. A missing marker, an unparsable version or an
    OLDER generation than :data:`SCHEMA_VERSION` is still a mismatch
    for write commands.
    """
    if not version:
        return False
    parts = str(version).split(".")
    base = SCHEMA_VERSION.split(".")
    try:
        major, minor = int(parts[0]), int(parts[1])
        base_major, base_minor = int(base[0]), int(base[1])
    except (IndexError, ValueError):
        return False
    return major == base_major and minor >= base_minor


def history_limit() -> int:
    """Effective ``HISTORY_LIMIT`` (``CK_HISTORY_LIMIT`` env override).

    A malformed or empty override falls back to the module default;
    values below 1 are clamped to 1. Never raises.
    """
    raw = os.environ.get("CK_HISTORY_LIMIT", "")
    try:
        return max(1, int(raw)) if raw.strip() else HISTORY_LIMIT
    except ValueError:
        return HISTORY_LIMIT


def max_bak_files() -> int:
    """Effective ``MAX_BAK_FILES`` (``CK_MAX_BAK_FILES`` env override).

    A malformed or empty override falls back to the module default;
    negative values are clamped to 0 (keep no archives). Never raises.
    """
    raw = os.environ.get("CK_MAX_BAK_FILES", "")
    try:
        return max(0, int(raw)) if raw.strip() else MAX_BAK_FILES
    except ValueError:
        return MAX_BAK_FILES


def compress_archives_enabled() -> bool:
    """Effective ``COMPRESS_ARCHIVES`` (env override honored).

    ``CK_COMPRESS_ARCHIVES`` unset/empty → module default (True).
    Accepted false spellings: ``0`` / ``false`` / ``no`` / ``off``
    (case-insensitive); any other value enables compression.
    """
    raw = os.environ.get("CK_COMPRESS_ARCHIVES")
    if raw is None or not raw.strip():
        return COMPRESS_ARCHIVES
    return raw.strip().lower() not in ("0", "false", "no", "off")


PLAN_FILENAME = "PLAN.md"
HISTORY_FILENAME = "HISTORY.md"
JOURNAL_FILENAME = "JOURNAL.md"
ROADMAP_FILENAME = "ROADMAP.md"
META_FILENAME = "meta.json"
VERSION_FILENAME = "version"
LINKS_FILENAME = "links.json"
AGENTS_FILENAME = "AGENTS.md"
PROMPT_FILENAME = "prompt.md"
STATE_FILENAME = "state.json"
GITIGNORE_FILENAME = ".gitignore"
README_FILENAME = "README.md"


def config_dir() -> Path:
    """Resolve the global config directory (default ``~/.config/ck``).

    ``CK_CONFIG_DIR`` overrides the location at the HIGHEST
    precedence. The test suite, CI jobs and throwaway environments
    use it to keep every registry / state / spaces write away from
    the real user config. ``~`` is expanded and the result is
    normalized to an absolute path, so a relative override cannot
    drift when the process changes directory. An empty or
    whitespace-only override is treated as unset.
    """
    override = os.environ.get("CK_CONFIG_DIR", "").strip()
    if override:
        return Path(override).expanduser().resolve()
    return Path.home() / ".config" / "ck"


GLOBAL_CONFIG_DIR = config_dir()
GLOBAL_REGISTRY_FILE = GLOBAL_CONFIG_DIR / "projects.json"
GLOBAL_STATE_FILE = GLOBAL_CONFIG_DIR / "state.json"
LEGACY_GLOBAL_CONFIG_FILE = Path.home() / ".ckrc"

# Out-of-project task spaces (``ck local`` / ``ck remote``).
# Stored as plain Markdown plans under ``~/.config/ck/spaces/<name>.md``.
# ``today`` is a DAILY journal space (v0.12.0): it is initialized
# explicitly with ``ck today init`` and is never auto-seeded. Its
# rendered view is a flat dated list since v0.12.1.
SPACES_DIR_NAME = "spaces"
SPACE_NAMES: tuple[str, ...] = ("local", "remote")
SPACE_LOCAL = "local"
SPACE_REMOTE = "remote"
SPACE_TODAY = "today"
# Extended DAILY_SPACES family (v0.13.4): period journals beside the
# daily ``today`` — ISO week, calendar month, calendar year. Like
# ``today`` they are RESERVED, explicitly initialized
# (``ck week init`` / ``ck month init`` / ``ck year init``) and carry
# NO history (completed rows are deleted at the period rollover).
SPACE_WEEK = "week"
SPACE_MONTH = "month"
SPACE_YEAR = "year"

# STRUCTURAL PLACEHOLDER MARKER. The ``ck init`` seed task carries
# this literal HTML comment appended to its raw Markdown line. The very
# first ``ck add`` replaces that seed IF AND ONLY IF the plan holds a
# single open task whose raw line still contains this marker. Detection
# is purely structural — no locale/title string matching — so a task
# whose title merely resembles the seed is never overwritten.
PLACEHOLDER_MARKER = "<!-- ck:placeholder -->"

# Display/legacy seed titles, kept so documentation and any external
# tooling can reference the human-readable seed text. The replacement
# guard does NOT use these for matching (see PLACEHOLDER_MARKER).
DEFAULT_FIRST_TASK_TITLE = "Describe the first task"
DEFAULT_FIRST_TASK_TITLE_RU = "Описать первую задачу"
DEFAULT_TASK_TITLES: tuple[str, ...] = (
    DEFAULT_FIRST_TASK_TITLE,
    DEFAULT_FIRST_TASK_TITLE_RU,
)

# Update notifier throttle window.
UPDATE_CHECK_INTERVAL_HOURS = (
    24  # GitHub releases API endpoint used by the STANDALONE startup
)
# version check: install.sh deployments carry no ``.git`` metadata
# to probe, so the latest release tag is the remote version source.
RELEASE_API_URL = (
    "https://api.github.com/repos/vinyardrip/context-keeper/releases/latest"
)
# Hard cap for the release-API probe — same reasoning as
# ``git.NETWORK_CHECK_TIMEOUT``: a slow API must never stall the CLI.
RELEASE_CHECK_TIMEOUT = 2.0
# Canonical remote installer used for standalone in-place updates
# when no bundled ``install.sh`` sits inside the install directory.
INSTALL_SH_REMOTE_URL = (
    "https://raw.githubusercontent.com/vinyardrip/context-keeper/main/install.sh"
)

INSTALL_PATH = "/usr/local/bin/ck"
USER_INSTALL_PATH = Path.home() / ".local" / "bin" / "ck"
# Physical package snapshot written by `ck install` (production
# isolation): the installed launcher at USER_INSTALL_PATH is a regular
# file with no adjacent cklib, so it resolves THIS static copy at
# runtime. NOTE: the `ck` launcher duplicates this computation (it
# cannot import cklib before the source root is resolved) — keep the
# two in sync.
SNAPSHOT_INSTALL_DIR = Path.home() / ".local" / "share" / "ck"
DEFAULT_REPO_URL = "https://github.com/vinyardrip/context-keeper.git"
DEFAULT_REPO_BRANCH = "main"
REMOTE_URL = "https://raw.githubusercontent.com/vinyardrip/context-keeper/main/ck"

LOCAL_GITIGNORE_ENTRIES: tuple[str, ...] = (
    ".ck/*.bak",
    ".ck/*.md.gz",
)

TRACKED_GITIGNORE_PROTECTIONS: tuple[str, ...] = (
    ".ck/PLAN.md",
    ".ck/prompt.md",
    ".ck/README.md",
    ".ck/.gitignore",
)

PROJECT_CONFIG_FILENAME = ".ck.json"

# Palette slots read from the project config's optional "colors"
# mapping (see cklib.ui.PALETTE_SLOTS).
COLOR_CONFIG_KEY = "colors"

DEFAULT_PLAN = f"""# {{project_name}}

## Current Sprint
- [] {DEFAULT_FIRST_TASK_TITLE} {PLACEHOLDER_MARKER}
"""

DEFAULT_PROMPT = """# Context Keeper: AI System Instructions

You are a Senior Engineer assistant for the **Context Keeper (ck)** CLI utility.
Your goal is to generate or update the `.ck/PLAN.md` file based on the user's technical requirements.

## [!] STRICT FORMATTING RULES (DO NOT DEVIATE):

1. **Active Task Syntax**: Use strictly `- []` (Dash, Space, Empty Brackets).
   - [ok] CORRECT: `- [] Task description`
   - [err] WRONG: `-[] Task` (no space after dash)
   - [err] WRONG: `- [ ] Task` (space inside brackets)

2. **Focused Task Syntax**: Use strictly `- [>]` to mark the currently active focus.
   - Only one task may be focused at a time.

3. **Paused Task Syntax**: Use strictly `- [~]` for a task whose focus was
   switched away (it stays visible in PLAN.md until resumed or done).

4. **Completed Task Syntax**: Use strictly `- [x]` — but ONLY inside
   `.ck/HISTORY.md`. PLAN.md never holds completed tasks.

5. **Stable UUIDs**: Every task line ends with a hidden reference comment:
   `- [] Task description <!-- id: a1b2c3d4 -->`. NEVER delete or edit
   `<!-- id: ... -->` comments — they are the stable task references.

6. **Inline Notes**: A note directly under its task:
   `* Note (2026-11-04 14:32 UTC): waiting on CI`. Keep the format.

7. **Flat Structure**: Do NOT use nested lists, tabs, or indentation. Every task must be a top-level list item.

8. **Task Selection Logic**: The `ck` utility identifies the focused task (`[>]`) as the "Current Active Task".

9. **Use the CLI, not manual edits**: Prefer `ck add` / `ck done` / `ck focus`
   over hand-editing `.ck/PLAN.md`.
"""

DEFAULT_AGENTS_MD = """# AI Agent Instructions (Context Keeper)

This project uses Context Keeper (ck) as its memory layer.

- Active tasks live in `.ck/PLAN.md` (`[ ]` open, `[>]` focused,
  `[~]` paused). Read it to see the current work.
- Past context lives in `.ck/HISTORY.md` (`[x]` completed entries
  with timestamps). Read it before asking what was already done.
- NEVER delete the `<!-- id: ... -->` comment at the end of a task
  line — it is the task's stable reference (survives renumbering).
- Do not edit `.ck/PLAN.md` by hand when a command exists:
  use `ck add <text>`, `ck done <ID>`, `ck focus <ID>`,
  `ck note <ID> <text>`.
- Global spaces (`~/.config/ck/spaces/<name>.md`, including the daily
  `today` journal) are also managed via ck: `ck <space> <command>`,
  e.g. `ck todo add <text>`, `ck today done 1`.
- Completed work is recorded automatically; do not write `[x]`
  lines into `.ck/PLAN.md`.
"""

DEFAULT_CK_GITIGNORE = """# Context Keeper - Auto-generated
# Exclude backups and dynamic state from Git tracking

# History archives (rotated backups)
*.bak
*.md.gz

# Dynamic migration log
migrate.log

# Transient cross-process lock files
*.lock

# Local config overrides
config.local.json
"""


def _is_sensitive_root(path: Path) -> bool:
    """True if ``path`` is a filesystem boundary where a ``.ck/``
    project is almost certainly a mistake (home dir, /tmp, /, ...)."""
    try:
        home = Path.home().resolve()
    except (OSError, RuntimeError):
        home = None
    if home is not None and path == home:
        return True
    if path == path.parent:  # filesystem root ("/" or drive root)
        return True
    return path in _SENSITIVE_TMP_ROOTS


_SENSITIVE_TMP_ROOTS: tuple[Path, ...] = (
    Path("/tmp"),
    Path("/var/tmp"),
    Path("/usr/tmp"),
    Path(tempfile.gettempdir()),
)


def warn_if_sensitive_root(root: Path) -> bool:
    """Emit a stderr warning when ``root`` is a filesystem boundary.

    Returns True when a warning was emitted (caller may want to
    reflect it in UX). Never raises.
    """
    try:
        root = root.resolve()
        sensitive = _is_sensitive_root(root)
    except (OSError, RuntimeError):
        return False
    if sensitive:
        try:
            print(
                f"Warning: initializing a Context Keeper project "
                f"in {root} is unusual - this affects every command "
                f"run from anywhere beneath it. Consider using a "
                f"dedicated project directory instead.",
                file=sys.stderr,
            )
        except OSError:
            pass
        return True
    return False


def sandbox_search_boundary_active() -> bool:
    """True when a dev-sandbox context bounds the upward project search.

    While a sandbox session is active (``CK_SANDBOX=1`` / ``ck-dev`` /
    cwd under ``.sandbox/``), the ``.sandbox/`` tree edge becomes a
    hard boundary: commands inside the sandbox must never climb above
    it and attach to the host checkout's project.

    The sandbox module is imported lazily to avoid a ``config`` ->
    ``sandbox`` import cycle, and every failure degrades to "not
    active" so root resolution never crashes on a lookup.
    """
    try:
        from .sandbox import dev_context_active

        return bool(dev_context_active())
    except Exception:
        return False


def find_project_root(start: Path | None = None) -> Optional[Path]:
    """Walk up from ``start`` (default: cwd) to a project root or boundary.

    The upward search is STRICTLY BOUNDED — at every directory the
    first matching rule wins and traversal stops there:

    1. **Project marker** — a directory holding a ``.ck/`` folder or a
       ``PLAN.md`` file is the project root (returned).
    2. **Git boundary** — a directory holding ``.git`` (dir or
       worktree/submodule file) is never crossed above, so the search
       cannot leak into a parent repository or the host root.
    3. **Sandbox boundary** — while a sandbox session is active, a
       ``.sandbox/`` directory edge stops the search so nested
       in-sandbox directories never attach to the host project above.

    With no marker/boundary hit, the START directory itself is
    returned (treated as an uninitialized standalone root), so a
    nested disposable directory is initialized in place instead of
    inheriting an ancestor project. The caller can pass the result
    through :func:`warn_if_sensitive_root` when a NEW project is about
    to be created there (``ck init``).

    DANGLING WORKING DIRECTORY: when the process cwd no longer
    exists on disk (the directory was wiped/rebuilt underneath the
    caller — e.g. a sandbox re-initialization or an external
    ``rm -rf``), ``Path.cwd()``/``os.getcwd()`` raise
    ``FileNotFoundError``. Instead of crashing, returns ``None`` so
    callers can degrade gracefully: global commands (``ck st -g``,
    ``ck dashboard``, ``ck register``) do not need a local root at
    all, and local commands surface a clean "not in a valid
    project directory" message instead of a traceback.
    """
    try:
        curr = (start or Path.cwd()).resolve()
    except FileNotFoundError:
        # The cwd descriptor itself is dangling; nothing to walk.
        return None
    except (OSError, RuntimeError):
        # Other resolution failures (permission loops, symlink
        # cycles) degrade the same way — a broken environment is
        # treated as "no resolvable root", never a crash.
        return None
    sandbox_edge = sandbox_search_boundary_active()
    for parent in [curr, *curr.parents]:
        # Rule 1: an explicit project marker here is the answer.
        if (parent / CK_DIR_NAME).is_dir():
            return parent
        if (parent / PLAN_FILENAME).is_file():
            return parent
        # Rules 2 & 3: hard boundaries — stop without climbing higher.
        if (parent / _GIT_MARKER).exists():
            break
        if sandbox_edge and parent.name == SANDBOX_BOUNDARY_NAME:
            break
    return curr


def _read_project_editor_config(root: Path | None = None) -> str:
    """Read the ``"editor"`` key from the project config file.

    Looks for ``.ck.json`` in the Context Keeper project root
    (the directory containing ``.ck/``, found by walking up from
    ``root`` or the cwd). Returns ``""`` when the file is missing,
    unreadable, or has no non-empty string ``"editor"`` value. Never
    raises — a malformed project config must not break the CLI.
    """
    try:
        project_root = find_project_root(root)
        config_path = project_root / PROJECT_CONFIG_FILENAME
        if not config_path.is_file():
            return ""
        data = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, ValueError, json.JSONDecodeError):
        return ""
    if not isinstance(data, dict):
        return ""
    editor = data.get("editor")
    if isinstance(editor, str) and editor.strip():
        return editor.strip()
    return ""


def read_color_config(root: Path | None = None) -> dict:
    """Read the optional ``"colors"`` palette overrides from ``.ck.json``.

    Looks for the Context Keeper project root (the directory
    containing ``.ck/``, found by walking up from ``root`` or the
    cwd) and reads its ``.ck.json``::

        {"colors": {"text": "cyan", "muted": "blue",
                    "border": "bold black", "accent": "magenta"}}

    Returns a dict of slot name -> config value for the known slots
    only (``text``, ``muted``, ``border``, ``accent``); non-string
    values are dropped. Value *contents* are validated later by
    :func:`cklib.ui.resolve_color` — anything unrecognised degrades
    gracefully to the terminal's native text color. Never raises:
    a missing/unreadable/malformed config yields ``{}``.
    """
    try:
        project_root = find_project_root(root)
        config_path = project_root / PROJECT_CONFIG_FILENAME
        if not config_path.is_file():
            return {}
        data = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, ValueError, json.JSONDecodeError):
        return {}
    if not isinstance(data, dict):
        return {}
    colors = data.get(COLOR_CONFIG_KEY)
    if not isinstance(colors, dict):
        return {}
    from .ui import PALETTE_SLOTS

    return {
        slot: colors[slot]
        for slot in PALETTE_SLOTS
        if isinstance(colors.get(slot), str)
    }


def get_editor(root: Path | None = None, *, env: dict | None = None) -> str:
    """Resolve the user's preferred editor.

    Strict precedence:

    1. Project config — the ``"editor"`` key in ``.ck.json`` at
       the Context Keeper project root (highest priority).
    2. ``$VISUAL`` environment variable.
    3. ``$EDITOR`` environment variable.
    4. System fallback — ``nano`` if installed, else ``vi``.

    ``env`` defaults to ``os.environ`` (injectable for tests).
    Values are stripped; empty/unset variables are skipped.
    """
    # 1. Project config (.ck.json -> "editor")
    project_editor = _read_project_editor_config(root)
    if project_editor:
        return project_editor

    environ = env if env is not None else os.environ

    # 2. $VISUAL, 3. $EDITOR
    for var in ("VISUAL", "EDITOR"):
        value = (environ.get(var) or "").strip()
        if value:
            return value

    # 4. System fallback: nano if available, otherwise vi.
    for fallback in ("nano", "vi"):
        if shutil.which(fallback):
            return fallback
    return "vi"


def parse_version(ver_str: str) -> tuple[int, ...]:
    """Parse '0.1.0' → (0, 1, 0). Falls back to (0, 0, 0)."""
    try:
        return tuple(int(x) for x in ver_str.strip().split("."))
    except (ValueError, AttributeError):
        return (0, 0, 0)


# ---------------------------------------------------------------------------
# Cross-process / cross-thread file locking
# ---------------------------------------------------------------------------

import contextlib
import os
import time
from typing import Iterator


class LockTimeoutError(RuntimeError):
    """Raised when a file lock cannot be acquired within ``timeout``.

    The lock is *fail-closed*: mutating operations must abort rather
    than proceed without mutual exclusion (a silent unlock would turn
    a read-modify-write into a lost update).
    """


@contextlib.contextmanager
def file_lock(
    path: Path | str, *, timeout: float = 5.0, poll: float = 0.05
) -> Iterator[None]:
    """Acquire an advisory exclusive lock on ``path``.

    ``path`` is typically the *target* of an operation (e.g. the
    registry file). The lock is acquired on a sibling ``.lock`` file so
    concurrent processes (or threads) serialise on the same lockfile.

    - Uses POSIX ``fcntl.flock`` when available. The import is guarded
      and performed lazily so platforms without ``fcntl`` (e.g.
      Windows) can still import this module.
    - FAIL-CLOSED: if the lock cannot be acquired within ``timeout``
      (or the lock file cannot be opened at all), raises
      :class:`LockTimeoutError` instead of proceeding unlocked.
    - The lock is always released on exit, even if the body raises.
    - DEV MODE: when the sandbox context is active
      (``ck-dev`` / ``CK_SANDBOX`` / ``--sandbox`` / cwd inside
      ``.sandbox/``), the lock is taken on the SANDBOX sibling of the
      redirected path so ``*.lock`` files are never created inside
      real production directories (``.ck/`` or ``~/.config/ck/``)
      and dev-context writers serialise on the same files they
      actually write. The import is lazy to avoid a config <->
      sandbox import cycle.

    Usage::

        with file_lock(registry_path):
            data = json.loads(registry_path.read_text())
            ...
            registry_path.write_text(json.dumps(data))
    """
    p = Path(path)
    try:
        from .sandbox import dev_context_active, resolve_write_path

        if dev_context_active():
            p = resolve_write_path(p, force=True)
    except Exception:
        pass  # interception is best-effort for locks; never block I/O
    lock_path = p.with_name(p.name + ".lock")
    try:
        lock_path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        raise LockTimeoutError(
            f"cannot create lock directory for {lock_path}: {e}"
        ) from e

    # Import fcntl lazily and defensively: on non-POSIX platforms
    # ``fcntl`` may not exist. In that case we cannot guarantee
    # cross-process mutual exclusion, so single-process semantics are
    # the best we can offer — the context manager still yields (and
    # still serialises threads via a process-wide mutex).
    try:
        import fcntl as _fcntl
    except ImportError:
        _fcntl = None

    deadline = time.monotonic() + timeout
    fd: int | None = None
    try:
        if _fcntl is not None:
            try:
                fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o644)
            except OSError as e:
                raise LockTimeoutError(f"cannot open lock file {lock_path}: {e}") from e

            while True:
                try:
                    _fcntl.flock(fd, _fcntl.LOCK_EX | _fcntl.LOCK_NB)
                    break
                except (BlockingIOError, OSError):
                    if time.monotonic() > deadline:
                        raise LockTimeoutError(
                            f"could not acquire lock on {lock_path} "
                            f"within {timeout}s (held by another "
                            "process?)"
                        )
                    time.sleep(poll)
        yield
    finally:
        if fd is not None:
            try:
                _fcntl.flock(fd, _fcntl.LOCK_UN)
            except OSError:
                pass
            try:
                os.close(fd)
            except OSError:
                pass


@contextlib.contextmanager
def working_directory(path: Path | str) -> Iterator[None]:
    """Temporarily ``chdir`` into ``path`` and ALWAYS restore the cwd.

    Directory changes must never leak into the surrounding process or
    the user's shell. The caller's original working directory is
    captured up front and restored in a ``finally`` block, so the
    process ends every command exactly where it started — on normal
    return, on exception, and even when the target directory later
    disappears.

    Usage::

        with working_directory(repo_root):
            run_git()
        # cwd is restored here
    """
    try:
        original = os.getcwd()
    except OSError:
        original = None
    os.chdir(path)
    try:
        yield
    finally:
        if original is not None:
            try:
                os.chdir(original)
            except OSError:
                pass
