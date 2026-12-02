# Changelog

All notable changes to Context Keeper are documented here. The format
follows [Keep a Changelog](https://keepachangelog.com/) and the project
uses [Semantic Versioning](https://semver.org/).

## [0.17.0] - 2026-12-02

### Added

- `ck prompt`: print an AI system prompt on STDOUT — the default
  engineer prompt (`ck init`'s `.ck/prompt.md` payload) or, with
  `--role architect|reviewer|maintainer`, one of the role prompts
  previously available only as Markdown files under
  `templates/prompts/`. Printing needs no project root, so the text
  can be pasted into any assistant's system prompt.
- `ck prompt --install` writes the selected text to `.ck/prompt.md`
  (atomic, idempotent). A file that differs from the requested prompt
  is left untouched unless `--force` is given, so a customized
  system prompt is never lost by accident.
- The role texts are embedded in `cklib/prompts.py`, not read from
  `templates/`: a production install snapshots only `cklib/`, so a
  template that lived only in the checkout would be missing from the
  installed binary. `tests/test_prompt_command.py` asserts both copies
  stay identical (17 tests, parity included).
- Help, shell completion and README (EN+RU) document the command.

## [0.16.1] - 2026-12-02

### Changed

- ROADMAP audit: eight stale open checkboxes are closed with the
  version that shipped each item — isolated dev mode (`ck-dev`,
  sandbox, fixtures since v0.3.0), AI-role prompt templates (v0.14.4),
  context export (v0.13.3), `ck diff` (v0.14.5), space aliases and the
  space-delete help syntax (v0.14.4), positional `ck add` IDs and the
  `focus` vs `start` semantics (v0.13.0). The `.ck/state.json` sync
  module is marked obsolete: `state.json` was removed by the v0.13.0
  PLAN/HISTORY split, and "skipped" tasks no longer exist — `[~]`
  paused covers them.

## [0.16.0] - 2026-11-30

### Added

- `ck plan`: an interactive plan session for the current project —
  the line-oriented task manager requested as "Interactive Plan". It
  renders a compact active-task list (marker, positional ID, stable
  UUID, focus star, due date, note count) and reads one command per
  line: `a <text>` (add), `s <ID|uuid>` (start; refuses to steal a
  focus), `f <ID|uuid>` (switch focus, parking the previous task),
  `d <ID|spec>` (complete — ranges/lists/UUIDs supported),
  `n <ID|uuid> <text>` (append a process note), `r`, `h` and `q`.
- Every mutation redraws the plan. User errors (unknown verb, invalid
  ID, empty title, focus conflict) are printed and the session keeps
  going; EOF / Ctrl-C exit with code 0. The `ck-plan> ` prompt is
  printed only on an interactive TTY, so piped scripts stay
  byte-clean. The session calls the same `ContextKeeper` operations
  as the individual commands, so the TUI cannot drift from the CLI,
  and it refuses an unmigrated project with a `ck migrate` hint.
- Help, shell completion (bash/zsh), README (EN+RU) and this changelog
  document the new command. Covered by `tests/test_plan_session.py`
  (14 tests).

## [0.15.0] - 2026-11-30

### Added

- `ck link` (alias `ck link list`): show the project's linked contexts —
  global spaces and registered projects — read from `.ck/links.json`,
  the file scaffolded empty since v0.13.0 but never consumed. Targets
  keep their stored order; ones that no longer resolve are marked
  `(missing)` instead of being silently dropped.
- `ck link add <space|project> [...]`: link the current project with
  spaces and/or registered projects. Bare names resolve to a space
  first, then to a registered project; `space:<name>` /
  `project:<name>` disambiguate. Every operand is validated before any
  write, self-links and uninitialized projects (`no .ck/`) are refused
  with exit 2, and project links write the reciprocal entry on the
  target project so both sides stay linked.
- `ck link rm <space|project> [...]`: remove links (idempotent — a
  missing link reports `Not linked`), dropping the reciprocal project
  entry too.
- `ck add <text> --share`: mirror the new task into every linked
  target (spaces and projects, `--due` included). Exact-title
  duplicates are skipped, and each target is best-effort: one broken
  target reports a warning without rolling back the local add.
- `ck done <spec> --share`: cascade exact-title completions into every
  linked target — project copies graduate into their own HISTORY.md,
  space copies keep the in-file `[x]` ledger, daily journals delete the
  row as usual. Titles are captured before the local completion.
- Help, shell completion (bash/zsh), README (EN+RU) and this changelog
  document the new commands. Covered by `tests/test_links.py`
  (14 tests).

### Changed

- Schema compatibility is now generation-based: a project stamped
  `0.13.x` / `0.14.x` keeps working after the `0.15.0` upgrade (the
  split layout is unchanged), while older or unparsable stamps still
  require `ck migrate`.

## [0.14.8] - 2026-11-30

### Added

- `ck summarize`: assemble the project context (PLAN, HISTORY, recent
  commits and a bounded working-tree summary) and ask an EXTERNAL AI
  command for a concise status digest covering focus, progress,
  blockers and one suggested next step.
- `ck suggest [--note]`: the same external-AI bridge, tuned for a
  single draft — a Conventional Commits message by default, or 1-3
  factual process-note sentences for the active task with `--note`.
  Answers go to STDOUT only and are never applied automatically.
- The AI bridge is provider-neutral and stores no credentials:
  `CK_AI_CMD` is a command that reads the prompt from STDIN and
  writes the answer to STDOUT (shlex-split, executed WITHOUT a
  shell); `CK_AI_TIMEOUT` overrides the 120-second deadline.
  `--print-prompt` prints the exact prompt and exits 0 without
  invoking the command, so the feature works offline and composes
  with any tool. Missing configuration exits 2; a missing binary,
  non-zero exit, timeout or empty answer exits 1 with a clean error.
- Help, shell completion (bash/zsh), README (EN+RU) and the CHANGELOG
  document the new commands. Covered by `tests/test_ai_summary.py`
  (19 tests).

## [0.14.7] - 2026-11-30

### Added

- `ck notify --check` scopes: `--spaces` scans every global space
  file instead of the active project (due/overdue rows prefixed with
  the space name — `[todo  ] #1 …` — so a cron digest says WHERE a
  deadline lives), and `--all` covers the project AND all spaces in
  one pass: a single cron entry, no per-project looping. Daily
  journals are checked like any space; missing space files are
  tolerated silently; completed tasks and future dates are excluded
  in every scope. The default unprefixed project format and the
  0/1/2 exit codes are unchanged. Covered by
  `tests/test_notify_spaces.py` (9 tests).

## [0.14.6] - 2026-11-30

### Added

- `ck undo`: revert the LAST `ck save` checkpoint — both halves of a
  save at once. The Git half moves the branch back (`reset --soft`)
  and restores the ck artifact paths from the pre-save tree
  (non-ck changes staged or committed alongside survive; a ROOT save
  commit is undone by dropping the HEAD reference and unstaging);
  the journal half removes the paired JOURNAL.md entry with a
  timestamped `.bak` sidecar. Fail-closed gates: Git repo required;
  HEAD must not be pushed to any remote (fail-closed when
  unverifiable); the commit subject must match the journal tail, so
  a manual commit is never mistaken for a save. Interactive
  `[y/N]` confirmation (non-interactive runs need `-y`). Covered by
  `tests/test_undo.py` (10 tests).

## [0.14.5] - 2026-11-30

### Added

- `ck diff [--stat]`: show Context Keeper artifact changes since the
  last save commit. Read-only `git diff HEAD` restricted to the ck
  artifacts (`.ck/PLAN.md`, `.ck/JOURNAL.md`, `.ck/HISTORY.md`,
  `.ck/prompt.md`, `.ck/README.md`, root `PLAN.md`, `ROADMAP.md`) —
  unrelated project files never leak into the output. `--stat` prints
  the compact summary; a clean tree prints `No changes since the last
  save commit`; outside a Git repository the command exits 1 with an
  actionable hint. One implementation path for both dispatch styles;
  covered by `tests/test_diff.py` (10 tests).

## [0.14.4] - 2026-11-28

### Added

- Role prompt templates (`templates/prompts/`): `architect.md`,
  `reviewer.md`, `maintainer.md` plus an index README — each embeds the
  same strict PLAN.md formatting rules as the default prompt and adds a
  role workflow on top.

### Fixed

- `ck st` no longer prints the auto-resolved `[>] Next` candidate twice
  when it carries a process note (duplicate title in `[>] Next` and
  `[~] Paused`). The note now renders under the Next line; the Paused
  block keeps listing noted open tasks EXCEPT the Next candidate.
  Spec test updated; a regression pins the noted-backlog rule for
  tasks BEHIND the Next candidate.
- Space aliases: `ck space alias <alias> <space>` binds a short
  user-defined name to an existing space, `ck space aliases` lists
  bindings, `ck space unalias <alias>` removes one. `ck <alias>
  <command>` routes exactly like `ck <space> <command>`, and
  `ck delete <spec> -s <alias>` targets the alias' space. Alias names
  are validated (safe characters, not a reserved/real space or a ck
  command, target must exist and not be a daily journal), stored in
  the global `state.json` beside `spaces_order`, follow
  `ck space rename`, and are removed with the target space's delete.
  Shell completion offers the new `alias` / `unalias` / `aliases`
  verbs. Aliases are routing sugar: listings, dashboards and
  completion keep showing canonical space names.
- Space task deletion syntax is now documented in `ck -h` (a dedicated
  `delete -s <space|alias>` row: single IDs, ranges `1-4`, lists
  `1 3 5`), the `ck delete` usage line, argparse help and the README
  command table.

## [0.14.3] - 2026-11-27

### Added

- Task deletion inside global spaces now accepts single IDs, numeric
  ranges (`2-4`) and lists, either space-separated (`1 3 5`) or
  comma-separated (`1,3,5`): `ck delete <spec> -s <space>` and the
  `ck rm` alias resolve every target first and refuse the whole
  operation if any ID is invalid or missing.
- Targets are deleted highest-ID-first, so positional re-indexing and
  the `<space>.HISTORY.md` note shifting cannot redirect a later
  deletion to the wrong task. The note sidecar is remapped after each
  removal, and the active project's `PLAN.md` / `.ck/state.json` stay
  untouched for cross-space deletions.
- Confirmation prompts, non-interactive refusals and result notices
  now name the target IDs/count and the target space (`project` for
  the active project). Whole-space removal remains the separate
  `ck space delete <name>` command.

### Tests

- `tests/test_delete.py`: space deletion coverage for ranges,
  comma/positional lists, re-indexing, note archiving and sidecar
  shifting, interactive and non-interactive messages, mixed invalid
  specs, and ranges containing missing IDs; the full `pytest` suite
  is green.

## [0.14.2] - 2026-11-27

### Fixed

- `ck space list` no longer injects the active project as an extra row:
  the view now renders only real spaces (built-ins, discovered space
  files and initialized journals), independent of the current
  directory. The project-specific footer (“highlighted project” /
  “No project in this directory”) is gone with the row.
- Legacy `spaces_order` data that still contains the `project` sentinel
  keeps loading: the renderer skips it and leaves the stored sequence
  byte-identical, while `ck space move` / `swap` / `reorder` / `rename`
  / `delete` continue to accept and preserve existing orders.

### Tests

- Regression coverage for `ck space list` inside and outside a
  project, with and without persisted `spaces_order` entries, plus the
  updated table/rendering and space-mutation expectations.

## [0.14.1] - 2026-11-27

### Added

- Task reordering inside global spaces and daily/period journals:
  `ck <space> move <ID> <pos|top|bottom>`, `ck <space> swap <ID1>
  <ID2>` and `ck <space> reorder <ID...>` now work for `local`,
  `remote`, custom spaces and the `today` / `week` / `month` / `year`
  journals. Operands accept positional IDs or stable task UUIDs.
- Reordering uses the shared `TaskList` slot engine: only active tasks
  move, completed `[x]` tasks are refused with exit 1, IDs re-index
  1..N, and stable UUIDs, inline notes and descriptions stay bound to
  their task. The `<space>.json` note sidecar is remapped to the
  post-reorder positions; writes remain atomic under the file lock.
- `reorder` prints the multi-line summary and then re-renders the
  refreshed space listing; `move` / `swap` keep a single-line
  confirmation. A daily journal rolls over lazily before the command,
  exactly like every other `ck today *` action.
- Bash/Zsh completion and help now advertise `move` / `swap` /
  `reorder` for spaces; README (EN+RU), ROADMAP and CHANGELOG are
  updated.

### Tests

- `tests/test_space_reorder.py`: unit and CLI coverage for non-daily
  and daily spaces, top/bottom targets, completed-task refusal,
  invalid/out-of-range IDs, note/UUID preservation and
  `ck today move 5 6`.

## [0.14.0] - 2026-11-25

### Added

- Stable task UUIDs as first-class addresses: `ck done`, `ck delete`,
  `ck start`, `ck focus`, `ck note`, `ck desc` and the space-routed
  `focus` / `start` / `note` variants accept the 8-character base36
  task UUID anywhere a positional ID works, including mixed specs
  (`a1b2c3d4,3-4`), ranges (`2-4`) and lists (`1,3,5`).
- Copy-paste-safe UUID suffixes in `ck list` / `ck st` / `ck notes`
  (`[#a1b2c3d4]`); legacy tasks without a UUID render without the
  suffix.
- TTY-only context banner in `ck list`:
  `[i] project: <name> — <path> (<N> open)`. Piped and redirected
  stdout stays byte-identical, so the `grep` / `cut` contract is
  unchanged; discovery and unknown-project branches print no banner.
- No-context `ck list` fallback: outside every project with no nested
  discovery matches, up to 10 registered projects are listed under
  `Registered projects:` (then a pointer to `ck dashboard`). Every
  printed name is addressable via `ck list <project_name>` from any
  directory.
- `ck done` mirrors completions into the project `ROADMAP.md`: rows
  marked `- [ ]` / `- [>]` / `- [~]` whose title exactly matches a
  completed task flip to `- [x]`. Best-effort — a missing file is a
  no-op and I/O errors never break the `done` result.

### Changed

- `ck delete` accepts full task specs (ranges, lists, UUIDs, mixed
  specs) with a single confirmation and deletes highest-ID-first,
  closing the sequential-reindex bug class.
- Package version unified to `0.14.0` across `pyproject.toml`,
  `cklib.config.VERSION`, `cklib.__version__`, README and ROADMAP.
- Storage schema remains the 0.13 split layout: 0.13.x projects are
  read and written without a migration.

### Fixed

- `ck add` / `ck done` / `ck list` documentation and help now describe
  spec-based addressing consistently (`<ID|spec>`).
- Repository hygiene: `*.egg-info/`, `uv.lock`, Python caches and
  virtualenv artifacts are ignored.

## [0.13.5] - 2026-11-16

### Added

- Multiline task descriptions (`ck desc <ID>` show / set / `--stdin` /
  `--clear`), stored inline in `PLAN.md` as indented `> text` lines.
- Task due dates (`--due YYYY-MM-DD`) with the `@due(...)` marker,
  overdue highlighting in `ck st`, and the quiet `ck notify --check`
  cron entry point (exit 0 / 1 / 2).

## [0.13.4] - 2026-11-16

### Added

- Period journals `week` / `month` / `year` beside `today`: dated
  headers, lazy period rollover, reserved names, and the same
  lifecycle guards as the daily journal.

## [0.13.3] - 2026-11-15

### Added

- `ck export` assembles PLAN.md + HISTORY.md + recent Git log into one
  Markdown document on stdout; `--task <ID>` narrows it to one task and
  `--with-errors` appends recent error logs.
