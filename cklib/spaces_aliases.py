"""Space aliases (v0.14.4): short user-defined names for global spaces.

An alias is a binding ``alias -> canonical space name`` persisted in the
global ``state.json`` beside ``spaces_order`` (aliases are GLOBAL state
that outlives any one project, exactly like the space sequence).

Routing contract:

- ``ck <alias> <command>`` dispatches like ``ck <space> <command>``;
- ``ck delete <spec> -s <alias>`` (and ``ck rm …``) targets the alias'
  space;
- resolution happens ONLY at the two routing entry points in
  :mod:`cklib.cli` (dynamic space dispatch and the ``-s`` flag path),
  so listings, dashboards and completion keep showing real space
  names — aliases are routing sugar, never a second identity;
- chained aliases are followed with a hard step cap; a hand-edited
  cycle refuses instead of looping;
- lifecycle: aliases follow ``rename_space`` and are dropped when
  their space is deleted, so no binding ever dangles.

The CLI layer owns the command-collision check (``_COMMAND_HEADS`` /
``_LEGACY_CHOICES``); this module owns everything space-level.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from .spaces import (
    DAILY_SPACES,
    RESERVED_SPACE_NAMES,
    _global_state_read_path,
    _global_state_write_path,
    _is_safe_space_name,
    _space_exists_anywhere,
    _atomic_write_text,
    file_lock,
    is_builtin_space,
    is_space_history_name,
    is_valid_space,
)


def table_name() -> str:
    """The ``state.json`` key under which alias bindings are stored."""
    return "space_aliases"


MAX_CHAIN_STEPS = 16


def _read_table() -> dict:
    """Best-effort read of the alias table (never raises)."""
    try:
        data = json.loads(
            _global_state_read_path().read_text(encoding="utf-8"))
    except (OSError, ValueError, json.JSONDecodeError):
        return {}
    if not isinstance(data, dict):
        return {}
    raw = data.get(table_name())
    if not isinstance(raw, dict):
        return {}
    out: dict = {}
    for alias, target in raw.items():
        if not isinstance(alias, str) or not isinstance(target, str):
            continue
        if alias == target:
            continue
        if not _is_safe_space_name(alias):
            continue
        if not _is_safe_space_name(target):
            continue
        out[alias] = target
    return out


def _mutate_table(mutator) -> None:
    """Read-modify-write the alias table under the fail-closed lock.

    Same contract as ``spaces.write_space_order``: the whole state
    file is locked, the mutator updates the table in place, unrelated
    keys (``spaces_order``, daily dates, notifier timestamps) are
    preserved, and the replacement is atomic. Dev mode redirects the
    write into ``.sandbox/config/state.json``.
    """
    path = _global_state_write_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with file_lock(path):
        try:
            state = json.loads(
                _global_state_read_path().read_text(encoding="utf-8"))
        except (OSError, ValueError, json.JSONDecodeError):
            state = {}
        if not isinstance(state, dict):
            state = {}
        table = state.get(table_name())
        if not isinstance(table, dict):
            table = {}
        state[table_name()] = table
        mutator(table)
        _atomic_write_text(
            path, json.dumps(state, indent=2, ensure_ascii=False))


def resolve_space_alias(name: str) -> Optional[str]:
    """Follow the alias chain until a non-alias token remains.

    Returns the canonical space name, or ``None`` when ``name`` is
    not an alias (or the chain is cyclic — refusal, never a loop).
    A chain that ends on a deleted/renamed target is dropped at the
    final routing check in the CLI, never silently redirected.
    """
    aliases = _read_table()
    current = name
    seen: set = set()
    for _ in range(MAX_CHAIN_STEPS + 1):
        if current not in aliases:
            break
        if current in seen:
            return None  # hand-edited cycle: refuse instead of looping
        seen.add(current)
        current = aliases[current]
    else:
        # Step cap exhausted mid-chain: refuse instead of returning a
        # mid-chain alias as if it were canonical.
        return None
    return current if current != name else None


def list_space_aliases() -> dict:
    """The cleaned alias table for display (``ck space aliases``)."""
    return dict(sorted(_read_table().items()))


def set_space_alias(alias: str, target: str) -> None:
    """Bind ``alias`` -> ``target`` (see ``ck space alias``).

    Raises :class:`ValueError` with a user-facing message when the
    alias name is unsafe, a reserved space name, a real space file,
    or the target space does not exist. Command-head collisions are
    the CLI layer's responsibility (it owns the command tables).
    """
    if not alias:
        raise ValueError("Alias name is empty.")
    if is_space_history_name(alias):
        raise ValueError(
            f"Invalid alias name: {alias!r}. The '.HISTORY' suffix is "
            "reserved for a space's archived note history.")
    if not _is_safe_space_name(alias):
        raise ValueError(
            f"Invalid alias name: {alias!r}. Use letters, digits, "
            "'.', '_' and '-' only.")
    if alias.lower().endswith(".md"):
        raise ValueError(
            f"Invalid alias name: {alias!r}. The '.md' extension is "
            "added automatically — do not spell aliases with it.")
    if alias in RESERVED_SPACE_NAMES or is_builtin_space(alias):
        raise ValueError(f"Alias {alias!r} is a reserved space name.")
    from .spaces import registered_project_for
    if registered_project_for(alias) is not None:
        raise ValueError(
            f"Alias {alias!r} collides with a registered project — "
            "strict routing must keep resolving it to the project.")
    if _space_exists_anywhere(alias):
        raise ValueError(
            f"Alias {alias!r} collides with an existing space name.")
    if _space_exists_anywhere(alias):
        raise ValueError(
            f"Alias {alias!r} collides with an existing space name.")
    if not is_valid_space(target) and target not in _read_table():
        raise ValueError(
            f"Target space {target!r} does not exist. Create it with "
            f"`ck space create {target}` first.")
    if target in DAILY_SPACES:
        raise ValueError(
            f"Daily journals cannot take aliases: {target!r}.")
    existing = _read_table()
    if alias in existing and existing[alias] != target:
        raise ValueError(
            f"Alias {alias!r} already points at {existing[alias]!r}. "
            f"Remove it first with `ck space unalias {alias}`.")

    def _mutate(table: dict) -> None:
        table[alias] = target

    _mutate_table(_mutate)


def remove_space_alias(alias: str) -> bool:
    """Drop one alias binding; ``True`` when it existed.

    A missing alias is a clean CLI error; here it is a quiet
    ``False`` so callers can report either outcome honestly.
    """
    if alias not in _read_table():
        return False

    def _mutate(table: dict) -> None:
        table.pop(alias, None)

    _mutate_table(_mutate)
    return True


def remove_space_aliases_of(name: str) -> list[str]:
    """Drop every alias bound to ``name`` or named ``name``.

    Lifecycle hook for ``delete_space`` (invoked by the CLI after a
    successful delete): a deleted space leaves no dangling aliases
    behind — a stale binding must never silently resurrect when a
    NEW space later takes the same name. Returns the removed aliases.
    """
    aliases = _read_table()
    doomed = sorted(
        a for a, t in aliases.items() if a == name or t == name)
    if not doomed:
        return []

    def _mutate(table: dict) -> None:
        for a in doomed:
            table.pop(a, None)

    _mutate_table(_mutate)
    return doomed


def remap_space_aliases(old_name: str, new_name: str) -> dict:
    """Retarget aliases after ``rename_space`` (CLI lifecycle hook).

    Aliases FOLLOW the space: ``alias -> old`` becomes ``alias ->
    new``. (An alias NAMED like the old space cannot exist — alias
    names never collide with real space names at set time.)

    Returns ``{"retargeted": [...]}``.
    """
    aliases = _read_table()
    retargeted = sorted(a for a, t in aliases.items() if t == old_name)
    if not retargeted:
        return {"retargeted": []}

    def _mutate(table: dict) -> None:
        for a in retargeted:
            table[a] = new_name

    _mutate_table(_mutate)
    return {"retargeted": retargeted}
