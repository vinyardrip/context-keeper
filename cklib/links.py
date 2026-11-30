"""Cross-project and global-space links (v0.15.0).

A project's ``.ck/links.json`` names the OTHER contexts its work is
shared with: a registered project or a global space (``local`` /
``remote`` / ``today`` / any discovered space). The file was scaffolded
by ``ck init`` / ``ck migrate`` as ``{}`` since v0.13.0 but nothing ever
read it; this module makes it the single source of truth.

Storage format (a legacy empty ``{}`` and unknown keys are tolerated)::

    {
      "targets": [
        {"name": "remote", "kind": "space"},
        {"name": "api", "kind": "project"}
      ]
    }

Links are stored DIRECTED in each project's own file, but adding a
project link also writes the reciprocal entry on the target project, so
two projects linked once stay linked from both sides. Spaces are
stateless globals, so they receive tasks without carrying a link file.

Two opt-in operations consume the links:

- :func:`share_add` — mirror a new task into every linked target (the
  process-notes analogue of "писать в одном проекте, дописывается в
  связанные"). Exact-title duplicates are skipped.
- :func:`share_done` — complete the tasks whose titles match the
  locally completed ones in every linked target ("каскадное закрытие").

Both are BEST-EFFORT per target: one broken target reports an error row
but never rolls back the local mutation. The caller renders the result
list; this module stays render-free.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional

from . import config, registry, spaces
from .config import file_lock
from .models import TaskStatus
from .parser import _atomic_write_text

LINKS_FILENAME = config.LINKS_FILENAME
LINK_KINDS = ("space", "project")


class LinkError(ValueError):
    """A user-facing link problem (unknown target, unsafe name, …)."""


@dataclass(frozen=True)
class LinkTarget:
    """One linked context: a global space or a registered project."""

    name: str
    kind: str

    @property
    def spec(self) -> str:
        """Canonical ``<kind>:<name>`` spelling (disambiguates both)."""
        return f"{self.kind}:{self.name}"


# --------------------------------------------------------------------------- #
# Storage
# --------------------------------------------------------------------------- #

def links_file(project_root) -> Path:
    """Path of the project's ``.ck/links.json``."""
    return Path(project_root) / config.CK_DIR_NAME / LINKS_FILENAME


def load_links(project_root) -> list:
    """Read the project's links; a missing/corrupt file yields ``[]``.

    The read is deliberately forgiving: ``links.json`` is metadata, and
    a damaged file must never make a read-only command fail. Unknown
    entries and duplicate targets are dropped silently.
    """
    try:
        data = json.loads(links_file(project_root).read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeDecodeError):
        return []
    raw = data.get("targets") if isinstance(data, dict) else None
    if not isinstance(raw, list):
        return []
    out: list = []
    seen: set = set()
    for item in raw:
        if not isinstance(item, dict):
            continue
        name = item.get("name")
        kind = item.get("kind")
        if not isinstance(name, str) or kind not in LINK_KINDS:
            continue
        name = name.strip()
        if not name or (kind, name) in seen:
            continue
        seen.add((kind, name))
        out.append(LinkTarget(name, kind))
    return out


def save_links(project_root, targets: Iterable) -> None:
    """Atomically persist ``targets`` under the file's fail-closed lock."""
    path = links_file(project_root)
    payload = {
        "targets": [
            {"name": t.name, "kind": t.kind} for t in targets
        ]
    }
    with file_lock(path):
        _atomic_write_text(
            path, json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


# --------------------------------------------------------------------------- #
# Target resolution
# --------------------------------------------------------------------------- #

def _space_known(name: str) -> bool:
    """True for built-ins, existing space files and initializable journals."""
    return spaces.is_valid_space(name) or name in spaces.DAILY_SPACES


def _find_project(name: str):
    """Registered project by registry name, then by folder basename."""
    entries = registry.list_projects()
    for entry in entries:
        if entry.name == name:
            return entry
    for entry in entries:
        try:
            if Path(entry.path).name == name:
                return entry
        except (TypeError, ValueError):
            continue
    return None


def _require_initialized(entry) -> None:
    if not (Path(entry.path) / config.CK_DIR_NAME).is_dir():
        raise LinkError(
            f"Project {entry.name!r} has no .ck/ directory; "
            "run `ck init` there first.")


def resolve_target(token: str) -> LinkTarget:
    """Resolve a link operand to a :class:`LinkTarget`.

    Accepts a bare name (spaces win, then registered projects) or the
    explicit ``space:<name>`` / ``project:<name>`` spelling. Raises
    :class:`LinkError` with an actionable message for anything else, so
    a typo can never silently create a dangling link.
    """
    token = (token or "").strip()
    if not token:
        raise LinkError("Empty link target.")

    kind: Optional[str] = None
    lower = token.lower()
    for prefix in ("space:", "project:"):
        if lower.startswith(prefix):
            kind = prefix[:-1]
            token = token[len(prefix):].strip()
            break
    if not token:
        raise LinkError("Empty link target.")

    if kind == "space":
        if not _space_known(token):
            raise LinkError(
                f"Unknown space: {token!r}. "
                "Create it with `ck <space> add <text>` first.")
        return LinkTarget(token, "space")

    project = _find_project(token)
    if kind == "project":
        if project is None:
            raise LinkError(f"Unknown registered project: {token!r}.")
        _require_initialized(project)
        return LinkTarget(project.name, "project")

    if _space_known(token):
        return LinkTarget(token, "space")
    if project is not None:
        _require_initialized(project)
        return LinkTarget(project.name, "project")
    raise LinkError(
        f"Unknown link target: {token!r} (not a space or registered "
        "project). Use `space:<name>` / `project:<name>` to be explicit.")


def target_exists(target: LinkTarget) -> bool:
    """True while a stored target still resolves (for ``ck link``)."""
    if target.kind == "space":
        return _space_known(target.name)
    project = _find_project(target.name)
    return bool(
        project is not None
        and (Path(project.path) / config.CK_DIR_NAME).is_dir())


def project_label(project_root) -> str:
    """Display name of a project root: registry name, else folder name."""
    try:
        root = Path(project_root).resolve()
    except OSError:
        root = Path(project_root)
    try:
        for entry in registry.list_projects():
            try:
                if Path(entry.path).resolve() == root:
                    return entry.name
            except OSError:
                continue
    except Exception:
        pass
    return root.name


def project_root_for(target: LinkTarget) -> Optional[Path]:
    """Filesystem root of a ``project`` target (``None`` when missing)."""
    if target.kind != "project":
        return None
    project = _find_project(target.name)
    return Path(project.path) if project is not None else None


# --------------------------------------------------------------------------- #
# Link mutations
# --------------------------------------------------------------------------- #

def add_link(project_root, token: str) -> tuple:
    """Add one link; returns ``(target, added)``.

    The reciprocal entry is written on a PROJECT target (best-effort);
    a space target needs no reverse record. Raises :class:`LinkError`
    when the target is invalid or is the project itself.
    """
    target = resolve_target(token)
    root = Path(project_root)
    if target.kind == "project":
        target_root = project_root_for(target)
        if target_root is not None:
            try:
                same = target_root.resolve() == root.resolve()
            except OSError:
                same = target_root == root
            if same:
                raise LinkError("Cannot link a project to itself.")

    current = load_links(root)
    if target in current:
        _write_reciprocal(root, target)
        return target, False
    current.append(target)
    save_links(root, current)
    _write_reciprocal(root, target)
    return target, True


def remove_link(project_root, token: str) -> tuple:
    """Remove one link; returns ``(target, removed)``.

    Removal is forgiving: an unknown/now-broken target is looked up by
    its name only (no existence validation), because cleaning a stale
    link must work even after the target project/space is gone.
    """
    root = Path(project_root)
    wanted = _match_key(token)
    current = load_links(root)
    kept = [
        t for t in current
        if _match_key(t.name) != wanted and _match_key(t.spec) != wanted
    ]
    removed = len(kept) != len(current)
    if removed:
        save_links(root, kept)
        target = next(
            t for t in current
            if _match_key(t.name) == wanted or _match_key(t.spec) == wanted
        )
        _remove_reciprocal(root, target)
        return target, True
    # Still report the operand so the CLI can name what was not found.
    try:
        return resolve_target(token), False
    except LinkError:
        return LinkTarget(token, "project"), False


def _match_key(value: str) -> str:
    return (value or "").strip().lower()


def _write_reciprocal(root: Path, target: LinkTarget) -> None:
    """Best-effort reverse link on a project target (never raises)."""
    if target.kind != "project":
        return
    target_root = project_root_for(target)
    if target_root is None:
        return
    try:
        if target_root.resolve() == root.resolve():
            return
        reverse = LinkTarget(project_label(root), "project")
        current = load_links(target_root)
        if reverse in current:
            return
        # A project target missing from the registry under this label
        # would create an unresolvable reverse link; validate first.
        if _find_project(reverse.name) is None:
            return
        current.append(reverse)
        save_links(target_root, current)
    except Exception:
        # The primary link already succeeded; a reverse failure is not
        # worth failing the command over.
        return


def _remove_reciprocal(root: Path, target: LinkTarget) -> None:
    if target.kind != "project":
        return
    target_root = project_root_for(target)
    if target_root is None:
        return
    try:
        reverse_name = project_label(root)
        current = load_links(target_root)
        kept = [
            t for t in current
            if not (t.kind == "project" and t.name == reverse_name)
        ]
        if len(kept) != len(current):
            save_links(target_root, kept)
    except Exception:
        return


# --------------------------------------------------------------------------- #
# Shared tasks
# --------------------------------------------------------------------------- #

def _result(target: LinkTarget, status: str, **extra) -> dict:
    row = {"target": target, "status": status}
    row.update(extra)
    return row


def _space_tasks(target: LinkTarget):
    """Load a space's task list, honoring daily-journal initialization."""
    if target.name in spaces.DAILY_SPACES:
        status = spaces.daily_status(target.name)
        if status == "none":
            raise LinkError(
                f"Daily space {target.name!r} is not initialized. "
                f"Run `ck {target.name} init` first.")
        if status == "active":
            spaces.maybe_rollover_daily(target.name)
    return spaces.SpaceManager(target.name, create=True).load()


def share_add(project_root, text: str, due: str = "") -> list:
    """Mirror ONE new task into every linked target.

    Existing exact-title tasks are skipped (idempotent re-runs), and
    each target is independent: a failure is reported as a ``failed``
    row, never raised. Returns result rows for the CLI to render.
    """
    from .core import ContextKeeper

    rows: list = []
    for target in load_links(project_root):
        try:
            if target.kind == "space":
                tasks = _space_tasks(target)
                if _has_title(tasks, text):
                    rows.append(_result(target, "skipped"))
                    continue
                new_id = spaces.SpaceManager(
                    target.name, create=True).add_task(text, due=due)
                rows.append(_result(target, "added", id=new_id))
                continue

            root = project_root_for(target)
            if root is None or not target_exists(target):
                rows.append(_result(
                    target, "failed", detail="project is no longer registered"))
                continue
            keeper = ContextKeeper(root=root)
            if _has_title(keeper._load_plan(), text):
                rows.append(_result(target, "skipped"))
                continue
            new_id = keeper.add_task(text, due=due)
            rows.append(_result(target, "added", id=new_id))
        except Exception as e:  # noqa: BLE001 - per-target best effort
            rows.append(_result(target, "failed", detail=str(e) or repr(e)))
    return rows


def share_done(project_root, titles: Iterable[str]) -> list:
    """Cascade completed task titles into every linked target.

    Every target task whose title EXACTLY matches one of ``titles`` and
    is not already done is completed through the normal ``done`` engine
    (so history/notes semantics stay identical to a local completion).
    Returns one result row per linked target with the completed IDs.
    """
    from .core import ContextKeeper

    wanted = {t for t in titles if t}
    if not wanted:
        return []
    rows: list = []
    for target in load_links(project_root):
        try:
            if target.kind == "space":
                tasks = _space_tasks(target)
                ids = [
                    t.id for t in tasks.tasks
                    if t.title in wanted and t.status != TaskStatus.DONE
                ]
                if not ids:
                    rows.append(_result(target, "skipped"))
                    continue
                done_ids = spaces.SpaceManager(target.name).done(
                    ",".join(str(i) for i in ids))
                rows.append(_result(target, "done", ids=done_ids))
                continue

            root = project_root_for(target)
            if root is None or not target_exists(target):
                rows.append(_result(
                    target, "failed", detail="project is no longer registered"))
                continue
            keeper = ContextKeeper(root=root)
            tasks = keeper._load_plan()
            ids = [
                t.id for t in tasks.tasks
                if t.title in wanted and t.status != TaskStatus.DONE
            ]
            if not ids:
                rows.append(_result(target, "skipped"))
                continue
            done_ids = keeper.done(",".join(str(i) for i in ids))
            rows.append(_result(target, "done", ids=done_ids))
        except Exception as e:  # noqa: BLE001 - per-target best effort
            rows.append(_result(target, "failed", detail=str(e) or repr(e)))
    return rows


def _has_title(task_list, title: str) -> bool:
    return any(
        t.title == title and t.status != TaskStatus.DONE
        for t in task_list.tasks
    )


__all__ = [
    "LINKS_FILENAME",
    "LINK_KINDS",
    "LinkError",
    "LinkTarget",
    "links_file",
    "load_links",
    "save_links",
    "resolve_target",
    "target_exists",
    "project_label",
    "project_root_for",
    "add_link",
    "remove_link",
    "share_add",
    "share_done",
]
