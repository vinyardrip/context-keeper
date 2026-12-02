# Context Keeper (ck) 🧠
Minimalist Unix-way "external memory" for developers
Минималистичная «внешняя память» разработчика в стиле Unix

[![version](https://img.shields.io/badge/version-0.17.0-blue)]()
[![python](https://img.shields.io/badge/python-3.8%2B-blue)]()
[![platform](https://img.shields.io/badge/platform-linux%20%7C%20macOS-lightgrey)]()
[![license](https://img.shields.io/badge/license-MIT-green)]()

---

**English · Русский**

---

# 🇬🇧 English

CLI bridge between your brain, AI agents, and Git. Persistently saves the current task context and project history in plain Markdown files.

## Table of Contents
- 🧊 Concept
- ✨ Features
- 📋 Requirements
- 📦 Installation
- 📂 Project Structure
- 🛠 Commands
- ck save Workflow
- AI Workflow
- 🔧 Core Mechanics
- 🧪 Developer Environment & Isolated Sandbox
- 🗺 Roadmap

---

## 🧊 Concept
Context Keeper (ck) acts as a bridge between your brain, AI agents, and Git, persistently saving the current task context and project history in plain Markdown files. It follows the Unix philosophy: do one thing well, use plain text, and compose with other tools.

---

## ✨ Features
- Plain Text Storage: All data stored in human-readable Markdown files — no databases, no lock-in
- Git Integration: Local commits only — `ck` never pushes, clones, or touches remotes without an explicit `ck update` (fast-forward pull)
- Auto-Archiving: Automatic rotation of history files when reaching the configurable HISTORY_LIMIT, with gzip-compressed `.md.gz` archives (COMPRESS_ARCHIVES) and FIFO retention via MAX_BAK_FILES
- Strict Parsing: Task statuses `- [ ]` (open) / `- [>]` (focused) / `[~]` (paused) / `- [x]` (completed); PLAN.md holds ACTIVE tasks only — completed rows graduate into `.ck/HISTORY.md`, and every task carries a stable `<!-- id: uuid -->` reference that survives re-indexing (legacy `- []` input is accepted and canonicalized on write)
- Stable task addresses: `ck list` / `ck st` / `ck notes` suffix every task with its copy-paste-safe UUID (`[#a1b2c3d4]`); `ck done` / `ck delete` / `ck start` / `ck focus` / `ck note` / `ck desc` accept that UUID anywhere a positional ID works, including mixed specs (`a1b2c3d4,3-4`), ranges (`2-4`) and lists (`1,3,5`); legacy tasks without a UUID render without the suffix
- Context-aware `ck list`: on a terminal it opens with `[i] project: <name> — <path> (<N> open)`, while piped/redirected output stays byte-identical; outside every project it lists up to 10 registered projects (then points at `ck dashboard`), each addressable as `ck list <project_name>` from any directory
- ROADMAP mirroring: `ck done` flips a matching `- [ ]` / `- [>]` / `- [~]` line in the project `ROADMAP.md` to `- [x]` — exact title match only, best-effort (a missing file or an I/O error never breaks `done`)
- Linked contexts: `ck link add <space|project>` stores targets in `.ck/links.json` (project links are bidirectional); `ck add --share` mirrors the new task into every linked target and `ck done --share` cascades exact-title completions — one fix written once reaches the linked hosting space / sibling project
- Interactive plan session: `ck plan` renders the active plan and runs add / start / focus / done / note from one prompt, re-rendering after every mutation; errors keep the session alive, EOF/Ctrl-C exit cleanly, and the prompt appears only on a TTY
- AI-Ready: Optimized context preservation for AI workflows
- AI Drafts: `ck summarize` asks an external AI command (`CK_AI_CMD`, prompt on STDIN / answer on STDOUT) for a short status digest; `ck suggest` drafts a Conventional Commits message and `ck suggest --note` a process note for the active task — `--print-prompt` prints the exact prompt without calling a model, and ck stores no credentials
- AI Role Prompts: `ck prompt [--role architect|reviewer|maintainer]` prints the default engineer prompt or a role prompt to STDOUT; `--install` writes the selected text to `.ck/prompt.md` (idempotent, `--force` overwrites a customized file, printing needs no project) — the texts ship inside the package, so production installs carry them too
- Self-Contained: Templates embedded in the package
- Self-Installer: ck install / ck uninstall (user-level physical copy — a regular executable file, never a symlink; no sudo)
- Self-Updater: ck update (git fetch + `pull --ff-only` for checkouts; in-place `install.sh` refresh for standalone installs, preserving `.ck/`; refuses on dirty work tree)
- CLI Task Management: ck add <text>, ck start <ID>, ck done <ID|range|list>
- Process Notes: `ck note <ID> <text>` appends a timestamped scratchpad entry to a task (never overwrites) — stored INLINE beneath its task, shown in `ck st`, graduated into HISTORY.md with the task on `ck done`, and preserved when a focus switch parks the task as `[~]`; `--list` shows one task's notes, `--clear` removes them
- Task Descriptions: `ck desc <ID> [text]` attaches a multiline description to a task — stored INLINE beneath its task as indented `> text` lines, shown in `ck st` / `ck list` / `ck export --task`, replaced whole on every set (`--stdin` for multiline, `--clear` removes)
- Deadlines & Notifications: `ck add <text> --due YYYY-MM-DD` stamps a deadline into the task line; `ck st` highlights overdue tasks (`[!] OVERDUE <date>`), and `ck notify --check` is a quiet cron check (one line per due task, exit 0 clean / 1 when due) with `--spaces` / `--all` scopes covering global spaces in the same run
- Global Registry: Cross-project dashboard (ck dashboard) backed by `~/.config/ck/projects.json`; registration is explicit
- Fail-Closed Locking: Cross-process file locking guards registry, PLAN.md, HISTORY.md, JOURNAL.md and global state.json writes
- Full Plan View: ck st --all
- Dev Sandbox: `ck-dev` runs any command against real project data read-only, redirecting all writes into a git-ignored `.sandbox/` (`ck-clean` resets it); global spaces are strictly isolated under `.sandbox/config/spaces/`; `ck-dev sandbox setup` builds a disposable mock environment with bulk test data; entry keeps `ROADMAP.md -> .ck/PLAN.md` safely symlinked
- Shell Completion: `ck completion bash|zsh` for commands, flags, registered projects and global spaces (Zsh shows the menu on the FIRST `<TAB>` at every position, pins `ck<TAB>` to `ck` without filename fallback, and honors an executable `CK_BIN`)

---

## 📋 Requirements
- Python 3.8+
- Git (optional — ck save gracefully skips commits without it)
- curl + tar (only for the one-line installer)
- fzf, jq (optional integrations)

---

## 📦 Installation

### One-line install (recommended)
```bash
curl -sSL https://raw.githubusercontent.com/vinyardrip/context-keeper/main/install.sh | bash
```
Downloads the `main` source as a **stream** straight into `~/.local/share/context-keeper` (no temporary `.tar.gz`, no cloned `.git`) and links `~/.local/bin/ck` at the launcher — no sudo. If `~/.local/bin` is not on your `$PATH`, the installer prints the exact command to add it (bash / zsh / `fish_add_path`). Re-running the installer updates the code in place and preserves your runtime data (`.ck/`).

### Developer Setup / Manual Installation
```bash
git clone https://github.com/vinyardrip/context-keeper.git
cd context-keeper
./ck init      # optional: try it out
./ck install   # physical copy to ~/.local/bin/ck + cklib snapshot
```

### Running in Dev Mode (`./ck-dev`)

Never install a dev build globally — run the checkout's wrapper directly:

```bash
./ck-dev                  # enter the interactive sandbox session (exit → type 'exit')
./ck-dev <command>        # run a single command in sandbox mode
./ck-dev sandbox setup    # build the disposable mock environment (.sandbox/)
./ck-clean                # purge .sandbox/ afterwards
```

On every entry the wrapper also keeps the project's internal roadmap safely linked — one canonical file, two well-known names, zero copies:

```bash
ln -sf "$(pwd)/ROADMAP.md" "$(pwd)/.ck/PLAN.md"
```

`ROADMAP.md` (repo root) is the real file; `.ck/PLAN.md` is a symlink to it. If only a real `.ck/PLAN.md` exists, it is promoted (renamed, content preserved) to `ROADMAP.md` once and the link is created back. Nothing is moved on session exit and a divergent real `.ck/PLAN.md` is never overwritten.

> Production isolation: `ck install` writes a **physical copy** of the launcher to `~/.local/bin/ck` (regular executable file, 0755 — never a symlink) and snapshots the `cklib/` package to `~/.local/share/ck/cklib`. The installed command is a static snapshot: editing this checkout does not change `~/.local/bin/ck` until you explicitly re-run `ck install` (or `ck update`).
> The one-line installer instead symlinks `~/.local/bin/ck` at the launcher under `~/.local/share/context-keeper` — `ck update` refreshes that tree in place (re-running `install.sh`, `.ck/` preserved), no manual re-installation needed.
> Note: `ck` is a thin wrapper over the `cklib/` package — install from the repository (or via `pip install .`), not as a standalone single file.

### Verify
```bash
ck -v    # → ck version 0.17.0
```

---

## 📂 Project Structure
```bash
.ck/
├── version                (schema marker — write commands refuse pre-0.13 projects)
├── meta.json              (project metadata)
├── links.json             (cross-project/space targets used by `ck link`)
├── AGENTS.md              (AI agent instructions)
├── PLAN.md                (active tasks only: [ ] / [>] / [~], inline * Note lines)
├── HISTORY.md             (completed tasks ledger: - [x] <ts>: <title> <!-- id: uuid -->)
├── JOURNAL.md             (ck save checkpoints)
├── prompt.md
├── README.md
├── .gitignore
├── HISTORY_*.md.gz        (compressed rotation archives — default)
└── HISTORY_*.md.bak       (legacy uncompressed archives)
```

---

## 🛠 Commands

> **Quick reference:** run `ck -h` for grouped help (same commands as
> the table below, condensed and grouped by intent). Run `ck help
> <command>` (or `ck <command> --help`) for per-command detail.

| COMMAND | DESCRIPTION |
|--------|------------|
| ck init | Initialize the project locally (.ck/ structure and gitignore rules); does not touch the global registry |
| ck init --register | Initialize locally and register the project in `~/.config/ck/projects.json` |
| ck migrate [--apply] | One-time upgrade of a pre-0.13 project (the `.ck/state.json` monolith) to the split layout. Default is a DRY-RUN preview (`Dry run: nothing written. Re-run with --apply.`); `--apply` backs the whole `.ck/` up to `.ck_backup_<version>/`, moves completed `[x]` rows into HISTORY.md, stamps every task with a stable UUID, inlines the legacy `state.json` notes beneath their tasks, creates `JOURNAL.md` / `version` / `meta.json` / `links.json` / `AGENTS.md` and deletes `state.json`. Write commands on an unmigrated project refuse with `Run `ck migrate` to upgrade it, then retry.` |
| ck migrate --spaces [--apply] | Batch-upgrade ALL global spaces in `~/.config/ck/spaces/` to the v0.13 inline-note format (same engine as the project migration). Default is a DRY-RUN plan (`Spaces migration plan for <dir> (schema -> v0.13):` with one `- <name>: …` line per space); `--apply` copies the spaces directory to `~/.config/ck/spaces_backup_0.13.3/` first, then per REGULAR space: completed `[x]` rows move into `<name>.HISTORY.md` as dated `<!-- id: uuid -->` ledger entries (sidecar notes travel beneath), every remaining task is stamped with a UUID, and the `<name>.json` note sidecar is inlined beneath its tasks and deleted. DAILY spaces (`today.md`) keep NO history: their completed rows are deleted permanently, exactly like the midnight rollover |
| ck migrate --all [--apply] | The `--spaces` migration PLUS every project registered in `~/.config/ck/projects.json` (spaces first, then the projects in registry order). Prints a per-project summary — `[ok] Project <name>: migrated`, `[!] Project <name>: already at v0.13.0`, `[!] Project <name>: path missing, skipped (<path>)` — and one failing project never aborts the batch (the walk continues, exit 1 only when something failed). An empty registry answers `No registered projects; nothing to migrate.` |
| ck plan | Interactive plan session (v0.16.0): renders a compact active-task list (marker, ID, stable UUID, focus star, due dates, note counts) and reads one command per line — `a <text>`, `s <ID\|uuid>`, `f <ID\|uuid>` (switch focus; parks the previous one), `d <ID\|spec>` (ranges/lists/UUIDs), `n <ID\|uuid> <text>`, `r`, `h`, `q`. Every mutation redraws; user errors (unknown verb/ID, empty text, focus conflict) are printed and the session continues; EOF/Ctrl-C exit 0. The prompt is TTY-only, so piped input stays byte-clean. Requires a migrated project |
| ck add \<text\> | Add a new open task (inserted before `## Completed`). `--due YYYY-MM-DD` stamps a deadline into the line as a trailing `@due(YYYY-MM-DD)` marker (see [Deadlines](#deadlines--notifications-due-notify-check)); an invalid or impossible date is a clean usage error (exit 2). On a freshly initialized plan holding only the untouched `ck init` seed task (`Describe the first task` / `Описать первую задачу`), the seed is replaced in place instead of appending a second entry. `--share` also mirrors the task into every target set by `ck link` |
| ck move \<ID\> \<pos\|top\|bottom\> | Move a PENDING/ACTIVE task (`[ ]` / `[>]`) to a 1-based position among the active tasks, or to the first/last slot. The other active tasks shift to close the gap; titles, status markers and the focus are left untouched |
| ck swap \<ID1\> \<ID2\> | Exchange the positions of two active tasks |
| ck reorder \<ID1\> \<ID2\> ... | Set the relative order of the active tasks. Listed IDs move ahead of the unlisted ones, which keep their relative order — so `ck reorder 3 1` simply means "3 before 1". The confirmation is multi-line (applied IDs, then the resulting order with their post-reorder positions) and is followed by the auto-rendered sprint view — the exact `ck list` output for that project |
| _(reordering a completed task)_ | **Refused.** A completed (`[x]`) task is history and is never reordered: the entire operation aborts with exit code 1 and `[err] Cannot move completed task #<id>. Only pending/active tasks can be reordered.` |
| ck start \<ID\> | Focus a task (`- [>]`) when NO focus is held — this also RESUMES a paused (`[~]`) task; `ck start 0` resets focus to `[ ]` (never paused). `<ID>` is a positional number or a stable UUID. Refuses while another task holds focus (exit 1): `ERROR: Task #<old> is already focused. Use: ck focus <ID> to pause it and switch.` |
| ck focus \<ID\> | Switch focus: the current `[>]` is parked as `[~]` (paused — its notes travel with it; a noteless switch prompts to capture context first, non-interactive runs get a soft hint) and the target becomes focused; `ck focus 0` resets focus to `[ ]`. Accepts a positional ID or a stable UUID |
| ck done \<ID\|spec\> | Complete task(s) — the row is REMOVED from PLAN.md and graduates into `.ck/HISTORY.md` as a dated `- [x] <ts>: <title> <!-- id: uuid -->` ledger entry (its inline notes travel beneath it); the remaining IDs re-index. Accepts positional IDs, stable UUIDs, ranges and lists: `3`, `2-4`, `1,3,5`, `a1b2c3d4`, `a1b2c3d4,3-4`; bare `ck done` completes the CURRENT FOCUS (usage error without one). Matching `ROADMAP.md` checkboxes flip to `[x]` (see [ROADMAP mirroring](#roadmap-mirroring-ck-done)); `--share` also completes exact-title copies in every linked target |
| ck delete \<ID\|spec\> [-s \<space\>] / ck rm \<ID\|spec\> | Permanently remove one or more tasks and re-index the remaining task IDs 1..N. Accepts the same specs as `ck done` (`2-4`, `1,3,5`, `a1b2c3d4`, mixed `a1b2c3d4,3-4`); multiple targets are listed first and confirmed ONCE, then deleted highest-ID-first so positional shifts cannot delete the wrong task. The default target is the active project (`project`); `-s` / `--space <name>` targets a global space instead, mutating only that space file and leaving the project's `PLAN.md` untouched. Prints `Task #<ID>: <title>` for every target and asks `Permanently delete task #<ID> from space '<space>'? [y/N]` (or `Permanently delete N task(s) …`); `-f` / `--force` skips the prompt — a non-interactive run without `-f` refuses (exit 2). After the confirmation the REFRESHED listing (post re-index) is printed, so the next `ck done N` always points at what you just saw. Notes are archived to the target's `HISTORY.md`; a targeted space archives to `~/.config/ck/spaces/<space>.HISTORY.md`. Whole spaces are removed with the separate `ck space delete <name>`; `-s` also accepts a space alias (see `ck space alias`) |
| ck note \<ID\> \<text\> | **Append** a timestamped process note to the task (never overwrite). `ck note <text>` keeps the active-task shortcut. `<ID>` is a positional number or a stable UUID. `ck note <ID> --list` prints that task's notes with timestamps; `ck note <ID> --clear` removes all of them. Shown in `ck st`; every entry is archived to HISTORY.md by `ck done` |
| ck desc \<ID\> [text] | Show or set the task's multiline **description** (stored INLINE beneath its task as indented `> text` lines; see [Task Descriptions](#task-descriptions-ck-desc)). `<ID>` is a positional number or a stable UUID. Omit the text to show it; `--stdin` reads a multiline value from STDIN (an empty value clears); `--clear` removes the block; `--clear` cannot be combined with a text value. `ck st`, `ck list` and `ck export --task` surface it when present — plans without descriptions keep byte-identical output |
| ck notify --check | Deadline check for cron (quiet): prints one line per ACTIVE task whose due date has arrived (due today or overdue), sorted by date — `[ ] #2 Fix the bug (due 2026-11-01) [!] OVERDUE`. Exit 0 when nothing is due, 1 when at least one task is due, 2 on usage errors. Pipe it into any notifier; see [Deadlines](#deadlines--notifications-due-notify-check) |
| ck edit | Open PLAN.md in your editor (see [Editor Resolution](#editor-resolution)) |
| ck save | Checkpoint workflow (does **not** complete the task): append an optional note body + short summary to `.ck/JOURNAL.md`, then optionally create a **local** Git commit. Completion stays a separate `ck done <ID>` action |
| ck log | Open HISTORY.md in your editor (see [Editor Resolution](#editor-resolution)) |
| ck log --all | View the full history: every rotation archive (`.md.gz` decompressed / legacy `.md.bak`, oldest first) concatenated with the current HISTORY.md |
| ck export | Assemble the AI context report on STDOUT: PLAN.md + HISTORY.md + `git log -n 5 --oneline` as ONE clean Markdown document (plain text, no ANSI) — copy-paste it straight into an AI chat. See [AI Workflow](#ai-workflow) |
| ck summarize [--print-prompt] | Ask the external AI command (`CK_AI_CMD`) for a short project status digest (focus, progress, blockers, one suggested next step) built from the same context as `ck export` plus a bounded working-tree summary. `--print-prompt` prints the exact prompt and exits 0 without calling the command. Missing configuration exits 2; command failures exit 1. See [AI Drafts](#ai-drafts-ck-summarize--ck-suggest) |
| ck suggest [--note] [--print-prompt] | Ask the external AI command for ONE draft: a Conventional Commits message by default, or a 1-3 sentence process note for the active task with `--note`. The answer goes to STDOUT only and is never applied automatically; one surrounding Markdown fence is unwrapped. `--print-prompt` is the offline escape hatch. See [AI Drafts](#ai-drafts-ck-summarize--ck-suggest) |
| ck prompt [--role architect\|reviewer\|maintainer] [--install] [--force] | Print an AI system prompt on STDOUT: the default engineer prompt (the exact `.ck/prompt.md` payload) or a role prompt. `--install` writes the selected text to `.ck/prompt.md` — idempotent, and a differing (customized) file is left untouched unless `--force` is given. Printing needs no project; `--install` requires one. See [Role prompts](#role-prompts-ck-prompt) |
| ck diff [--stat] | Show Context Keeper artifact changes since the last save commit: `git diff HEAD` restricted to `.ck/PLAN.md`, `.ck/JOURNAL.md`, `.ck/HISTORY.md`, `.ck/prompt.md`, `.ck/README.md`, root `PLAN.md` and `ROADMAP.md` (v0.14.5). Unrelated project files never leak into the output; `--stat` prints the compact summary. Clean state prints `No changes since the last save commit`; outside a Git repository — exit 1 with a hint (initialize via `ck save` or `git init`). Read-only, both argparse and legacy dispatch share one path |
| ck undo | Undo the LAST `ck save` checkpoint (v0.14.6): reverts the save commit's effect on the ck artifacts only (non-ck changes survive) and drops its JOURNAL.md entry (a timestamped `.bak` keeps the old journal). Fail-closed gates: Git repo required, HEAD must not be pushed to any remote, and the commit subject must match the journal tail (a manual commit is never mistaken for a save); interactive `[y/N]` confirmation names the exact target, `-y` bypasses it for automation. Exit 1 on any blocked gate |
| ck export --task \<ID\> | Export a single task: its line, status and process notes. The ID is looked up in PLAN.md first (the numbering `ck list` prints), then positionally in HISTORY.md (1 = the oldest completed entry). Unknown ID → exit 1 |
| ck export --with-errors | Append a `## Recent Errors` section: tails of the most recently modified `*.log` / `*.err` files found in `airlock/` and `tests/` under the project root (up to 3 files, last 40 lines each); a muted note is printed when there is nothing to capture. Flags combine: `ck export --task 7 --with-errors` |
| ck st | Status overview: a top focus line `-> CURRENT FOCUS: [#<id>] <title>` (with its description and note), then the WORK CONTEXT block — `[>] Focus`, `[~] Paused` (tasks parked by `ck focus`, notes attached), `[x] History (last 3)` (the latest HISTORY.md ledger entries; `ck st --history N` widens it), and a highlighted bottom banner `>> Backlog: N task(s) remaining`. Every active task row ends with its stable `[#a1b2c3d4]` address. Tasks with a deadline show a muted `(due <date>)`; overdue ones a bold `[!] OVERDUE <date>` |
| ck notes | List all active process notes: `[>] Active Focus:` plus `[!] Unfocused / Paused Context:` with every entry of each task's note, in append order (`[i] No active process notes found.` when none). Task rows carry the same `[#a1b2c3d4]` stable address |
| ck st -l / --list | Print the task list to STDOUT. Inside a project this is identical to `ck list`; outside one it follows the `ck st` hierarchy (global-registry fallback), whereas `ck list` deliberately never guesses — see [ck list Outside a Project](#ck-list-outside-a-project) |
| ck st -e / --edit | Open PLAN.md in your editor (same as `ck edit`) |
| ck st -g / --global | Cross-project dashboard (same as `ck dashboard`) |
| ck st --all | Full status incl. full PLAN.md |
| ck -l / --list | Top-level shorthand for `ck st -l` (list tasks) |
| ck -e / --edit | Top-level shorthand for `ck st -e` (edit plan) |
| ck -g / --global | Top-level shorthand for `ck st -g` (global dashboard) |
| ck list | Print the task list to STDOUT (pipe-friendly). Every task row carries its stable `[#a1b2c3d4]` address; tasks carrying a deadline suffix the greppable `@due(YYYY-MM-DD)` marker. On a terminal the listing opens with `[i] project: <name> — <path> (<N> open)`; piped/redirected output is byte-identical to the pre-banner format. Accepts an optional project name: `ck list <project_name>` lists that REGISTERED project from any directory (an unknown name exits 1 with `ERROR: Project '<name>' not found.`). With no argument outside every project it never guesses — one nested project is listed with its name in the header (`## Current Sprint (alpha)`), several produce the list of available nested projects plus the `ck list <project_name>` hint, and with none it lists up to 10 registered projects (then points at `ck dashboard`) |
| ck dashboard | Cross-project dashboard (compact table: Project \| Focus Task \| Progress \| Last Active) |
| ck dashboard -v / --verbose | Detailed view: one card per project **and** per space, framed by thin `─` dividers (no side rails, so long titles never wrap), each carrying the progress line and the full `<< PREV` / `[>] FOCUS` / `>> NEXT` triad plus its process notes |
| ck link [list] / add \<space\|project\> / rm \<space\|project\> | Cross-context links stored in the project's `.ck/links.json` (v0.15.0). `ck link` lists the targets and marks ones that no longer resolve as `(missing)`; `add` links a global space or a registered project (bare names resolve to a space first, `space:` / `project:` disambiguate; every operand is validated before any write, self-links and projects without `.ck/` are refused with exit 2) and links between projects are reciprocal; `rm` removes a link (idempotent). `ck add --share` mirrors a new task into every linked target and `ck done --share` cascades exact-title completions; both are per-target best-effort |
| ck register [-n NAME] [--path PATH] | Add a project to the global registry |
| ck unregister [--path PATH \| NAME] | Remove a project from the registry |
| ck prune | Purge registry entries whose folders no longer exist; reports each purged path and a summary count |
| ck space list / ls | Space management view: every discovered global space (dynamically scanned from `~/.config/ck/spaces/*.md`, including empty ones), and nothing else — the active project is a directory context, not a space, so no project row is injected. Rows follow the persisted `spaces_order` sequence; a legacy `project` entry is skipped when rendering and left untouched on disk. Rendered as a thin box-drawing table (`┌─┬┐ │ ├─┼┤ └─┴┘`) with quiet hairline borders |
| ck space create \<name\> / new | Create a new space from the default template (`## Current Sprint` / `## Completed`); rejects unsafe, reserved (`list`/`create`/`rename`/`delete`/`project`/`local`/`remote`/`today`) and taken names |
| ck space alias \<alias\> \<space\> / unalias \<alias\> / aliases | Space aliases (v0.14.4): a short user-defined name for an existing space. `ck <alias> <command>` behaves exactly like `ck <space> <command>`, and `ck delete <spec> -s <alias>` targets the alias' space. The alias name must be a safe space name that is not already a space, a reserved name, or a ck command; the target must be an existing non-daily space. Aliases are stored in `~/.config/ck/state.json` beside `spaces_order`, follow `ck space rename`, and are dropped with `ck space delete` of their target; `ck space aliases` lists them, `ck space unalias <alias>` removes one. Aliases never appear in listings/dashboards/completion — routing sugar only, the canonical space name stays the identity |
| ck space rename \<old\> \<new\> / mv | Rename a space, carrying its `.json` note sidecar and `.HISTORY.md` archive along so no process notes or audit history are lost; a persisted position is carried over to the new name |
| ck space move \<name\> \<position\> | Move a space to a 1-based position in the persisted `spaces_order` sequence. The legacy `project` sentinel is still a valid target so pre-v0.14.2 orders keep working. The order is stored in `~/.config/ck/state.json` and drives both `ck space list` and the dashboard's `SPACES` table |
| ck space swap \<name1\> \<name2\> | Exchange the positions of two spaces (any two entries of the sequence, including `project`) |
| ck space reorder | Normalize/re-index the persisted sequence against the spaces that currently exist: stale names are dropped, new spaces appended, duplicates collapsed, and the `project` sentinel keeps its slot. Prints the numbered result |
| ck space delete \<name\> [-f] | Permanently delete a space **and** its note sidecar / `.HISTORY.md`, then drop it from the persisted order. The target is validated **first** (a missing space reports `ERROR:` with exit 1 immediately — no stdin read, no prompt; invalid input exits 2), and an existing space asks `Permanently delete …? [y/N]` on a terminal and refuses without confirmation when non-interactive; `-f` / `--force` (or `-y` / `--yes`) skips the prompt. The virtual `project` space and the built-in `local` / `remote` can never be deleted; the daily `today` journal is deletable (`ck space delete today` also clears `today_date`). No `rm` alias — the verb is spelled out, and task deletion stays the separate top-level `ck delete <ID>` |
| ck local add \<text\> | Add a task to the workstation space (`~/.config/ck/spaces/local.md`; `local`/`remote` are auto-initialized at startup — an existing space file is never overwritten). `--due YYYY-MM-DD` works exactly like the project command |
| ck local list | List workstation space tasks in the project `ck list` layout (`##` section headers, `[ ]`/`[>]`/`[x]` markers), with attached process notes rendered as `* Note:` lines under their tasks |
| ck local st / ck local status | Detailed workstation space status view — same layout as `ck st` (header bar, progress, CURRENT FOCUS with its process note, WORK CONTEXT: `[>] Focus` / `[~] Paused` / `[x] History (last 3)` / `>> Backlog`) |
| ck local st -l / --list | Space task listing (synonym of `ck local list`) |
| ck local st -e / --edit | Open the space file in the editor (synonym of `ck local edit`) |
| ck local st -g / --global | Global dashboard (synonym of `ck local dashboard`) |
| ck local done \<ID\|range\|list\> | Mark workstation space task(s) done (`- [x]`); bare `ck local done` completes the space's CURRENT FOCUS (usage error without one) |
| ck local focus \<ID\> | Focus a workstation space task (`- [>]`), demoting any other focus; `ck local focus 0` resets focus |
| ck local start \<ID\> | Alias for `ck local focus <ID>` |
| ck local move \<ID\> \<pos\|top\|bottom\> | Move a pending/active (`[ ]` / `[>]`) workstation space task to a 1-based position among the active tasks, or to the first/last slot. Completed (`[x]`) tasks are refused (exit 1) and the file is left byte-identical; positional IDs re-index after the move, while stable UUIDs and inline notes/descriptions travel with their task |
| ck local swap \<ID1\> \<ID2\> | Exchange the positions of two active workstation space tasks (completed tasks refused) |
| ck local reorder \<ID1\> \<ID2\> ... | Set the relative order of active workstation space tasks: listed IDs move first, unlisted ones keep their relative order. Prints the multi-line confirmation and then the refreshed space listing. Same engine as `ck reorder`, and UUIDs are accepted anywhere a positional ID works |
| ck local note \<ID\> \<text\> | **Append** a timestamped process note to a workstation space task (stored in `~/.config/ck/spaces/local.json`); `--list` / `--clear` work exactly like the project command |
| ck local notes | List every active process note of the space — the focused task's notes under `[>] Active Focus:` and every entry bound to open, unfocused tasks under `[!] Unfocused / Paused Context:` (`[i] No active process notes found.` when none); same format as the project `ck notes` |
| ck local edit | Open the workstation space file (`~/.config/ck/spaces/local.md`) in the editor resolved by the standard logic (`.ck.json` `editor` key → `$VISUAL` → `$EDITOR` → nano/vi) |
| ck local dashboard | Alias for `ck dashboard`; `-v` adds the detailed PREV/FOCUS/NEXT blocks (spaces included) |
| ck remote add \<text\> | Add a task to the infrastructure space (`~/.config/ck/spaces/remote.md`) |
| ck remote list | List infrastructure space tasks in the project `ck list` layout, with attached process notes rendered under their tasks |
| ck remote st / ck remote status | Detailed infrastructure space status view (same layout as `ck st`, same `-l` / `-e` / `-g` flags) |
| ck remote done \<ID\|range\|list\> | Mark infrastructure space task(s) done (bare form completes the space's CURRENT FOCUS) |
| ck remote focus \<ID\> | Focus an infrastructure space task (`0` resets focus) |
| ck remote start \<ID\> | Alias for `ck remote focus <ID>` |
| ck remote move / swap / reorder | Task reordering inside the infrastructure space — identical semantics, messages and exit codes to `ck local move` / `swap` / `reorder` (completed tasks refused; `reorder` re-renders the space listing) |
| ck remote note \<ID> \<text\> | **Append** a timestamped process note to an infrastructure space task (stored in `~/.config/ck/spaces/remote.json`); `--list` / `--clear` work exactly like the project command |
| ck remote notes | List every active process note of the infrastructure space, all entries in order |
| ck remote edit | Open the infrastructure space file (`~/.config/ck/spaces/remote.md`) in the editor |
| ck remote dashboard | Alias for `ck dashboard` |
| ck today init | Initialize the daily journal: create `~/.config/ck/spaces/today.md` from the empty template, set `today_date` in `~/.config/ck/state.json`, and append `today` to `spaces_order`. Idempotent (`[ok] Already initialized for YYYY-MM-DD.`); refuses a legacy `today.md` with a migration hint |
| ck today migrate [--name \<new\>] | Rename a pre-0.12.0 regular `today` space (default target: `todo`), carrying its note sidecar and HISTORY archive; then run `ck today init` to create the daily journal |
| ck today [\<command\>] | Daily journal tasks (`~/.config/ck/spaces/today.md`): `add`, `list` (default), `st`, `done`, `focus`/`start`, `move` / `swap` / `reorder`, `delete`, `note`, `notes`, `edit`, `dashboard`. `list` / `st` / bare `today` are byte-identical flat dated views. At the start of the first `ck today *` command of a new local day, completed `[x]` tasks are deleted (no `HISTORY.md`) and open/focused tasks stay; `save` / `log` are refused |
| ck week / month / year [\<command\>] | Period journals (v0.13.4) — the `DAILY_SPACES` family beside `today`: same lifecycle, longer periods. `ck week init` creates `spaces/week.md` + the `week_date` key (same for `month` / `year`), a bare `ck week` is the flat dated list (`## Current Sprint (2026-W47)`; `month` renders the locale month name — `(2026-11, November)`, `year` the bare stamp — `(2026)`). Rollover fires lazily on ISO-week / calendar-month / calendar-year change (ISO week-year: the New Year week keeps one identity). `done` deletes completed rows (no HISTORY), `save` / `log` are refused, `migrate` is a today-only legacy verb, and the journals are reserved names (never `ck space create week`, never renamable while active) |
| ck \<space\> \<command\> | Dynamic space routing: ANY space file placed in `~/.config/ck/spaces/<name>.md` is automatically routable with the same commands (`add` / `list` / `st` / `done` / `focus` / `start` / `move` / `swap` / `reorder` / `note` / `notes` / `edit` / `dashboard`), rendered uniformly in the `SPACES (GLOBAL CONTEXTS)` dashboard table |

**`ck <name>` routes only to spaces.** A registered project is never a dynamic space, even if its name matches. Running `ck <project-name> <command>` prints `[err] '<name>' is a registered project, not a space.` and exits 1 — no `.lock`, no `[ok]`, no silent loss. To operate on a project from another directory, either `cd` into it, or use `ck list <name>` for a read-only view.

**Why strict, not magical.** A file manager or TUI with a project sidebar (e.g. a terminal workspace with a left-hand project tree) already gives one-keystroke project switching. Making `ck <name>` silently resolve to a project would duplicate that with a second, invisible rule — and would collide the moment a real space and a project share a name. Strict routing keeps `<name>` predictable: it is always a space, never a project.

> **Dev-mode path isolation.** While a sandbox session is active
> (`ck-dev` / `CK_SANDBOX=1` / `CK_DEV=1` / cwd under `.sandbox/`), every
> `~/.config/ck/spaces/...` path and the space order in
> `~/.config/ck/state.json` are replaced by `.sandbox/config/spaces/...` and
> `.sandbox/config/state.json`. Host spaces are never read, discovered or
> written; the sandbox starts with its own `local` / `remote` scaffolds
> (the daily `today` journal is initialized explicitly inside the sandbox).

The `ck dashboard` / `ck -g` output always opens with a unified
`SPACES (GLOBAL CONTEXTS)` table (`Space | Focus Task | Progress | Last
Active`) covering the `local` and `remote` spaces plus every custom
space file discovered in `~/.config/ck/spaces/`, rendered above the
Git projects table through the **same table engine** — there is exactly
one grid renderer in `ck`, and `GLOBAL DASHBOARD`, `SPACES (GLOBAL
CONTEXTS)` and `ck space list` all call it with one shared cell builder.

They render at **exactly the same width** — 80 columns, with the column
seams at identical offsets — because every column has a fixed width
(`name` 25, `focus` 17, `progress` 9, `last` 16) rather than a
content-derived one. The two tables therefore differ only in their title
and in the label of the first column, no matter what they contain. Each
row is two lines: `Space` name + contracted path, `[N] [>]` + task
title, `<done>/<total>` + `(<pct>%)`. Content wider than its column is
cut with a trailing `...` rather than widening the grid.

In `GLOBAL DASHBOARD` the first column is the project's **directory
name**, with the contracted path beneath it as a secondary line — a
label passed to `ck register -n` never replaces the folder name, so a
generic container entry such as `.../.sandbox/projects` cannot be
mistaken for a project called `projects`. Names render bold for visual
hierarchy; every space name is bold magenta. With
`ck dashboard -v` every space additionally gets its own bordered card
(`MY SPACES`) with the progress line and the full `<< PREV` / `[>] FOCUS`
/ `>> NEXT` context triad plus its process notes — the same verbose
treatment registered projects get, and the compact table is not repeated
above the cards.
| ck completion bash\|zsh | Print the matching shell completion script to STDOUT: `eval "$(ck completion zsh)"`. Completions cover the core commands and the registered project names; in Zsh every global space (`ck <TAB>`, `ck <space> <TAB>`) (`~/.config/ck/projects.json`); space names for `ck space move|swap|rename|delete` follow the persisted `spaces_order`. Zsh shows the menu on the FIRST `<TAB>` at every multi-match position, `ck st <project> <TAB>` / `ck st -l <TAB>` offer the unused flags, and protected contexts are filtered (`project` for rename/delete, `local` / `remote` for delete, the first `swap` operand). A per-call `_ck_bin` resolver prefers an executable `CK_BIN` (a `ck-dev` session exports its local launcher) and falls back to the `ck` on `PATH`; top-level completion never falls back to filenames. A missing, empty or unreadable source simply yields no names (never a traceback) |
| ck info | Installation diagnostics (version, branch, paths, `launcher_path`) plus an accurate `install_mode`: `symlink (one-liner tree)`, `physical copy` after `ck install`, or `standalone/dev launcher` for a direct checkout |
| ck install | Copy ck to ~/.local/bin/ck (physical executable file, no symlink) + cklib snapshot to ~/.local/share/ck; no sudo |
| ck uninstall | Remove ~/.local/bin/ck, the cklib snapshot and any legacy ~/.local/bin/ck-dev |
| ck update | Self-update via git fetch + pull --ff-only (refuses if dirty); standalone installs refresh in place via `install.sh` (`.ck/` preserved) |
| ck-dev \<command\> | Run any command in isolated sandbox mode (writes → `.sandbox/`) |
| ck-dev (bare) | Enter sandbox mode: warning banner (dynamically sized, with the resolved active binary), Global Dashboard, then an interactive session subshell |
| ck dev setup | Build an isolated mock environment in `.sandbox/` (bulk test data) |
| ck dev emulate | Interactive history-rotation stress emulator (sandbox only): 3 generate → rotate cycles in `.sandbox/projects/sandbox_stress` with tiny limits, then prints how to inspect via `ck log --all` |
| ck dev clean / ck sandbox clean | Remove the `.sandbox/` directory |
| ck-dev sandbox setup | Build an isolated mock environment in `.sandbox/` (bulk test data) |
| ck-dev sandbox clean | Purge the `.sandbox/` dev environment |
| ck-clean / ck dev clean / ck sandbox clean | Purge the `.sandbox/` dev environment |
| ck -h | Help |
| ck -v | Version |

### Space Ordering

Space order is a **global** sequence — spaces exist outside any one project —
persisted in `~/.config/ck/state.json` under `spaces_order` (atomic write under
a fail-closed lock). It drives both `ck space list` and the dashboard's
`SPACES (GLOBAL CONTEXTS)` table, so the two can never disagree.

Persisted orders may still contain the legacy **`project`** sentinel from
earlier releases. It remains a valid `ck space move` / `swap` target so old
state files keep working, but it is **not a space** and is therefore never
rendered: `ck space list` and both dashboards skip it, showing only real
spaces. It can never be created, renamed or deleted.

```text
$ ck space move work 1
[ok] Moved space 'work' -> position 1

$ ck space swap local remote
[ok] Swapped spaces 'local' <-> 'remote'

$ ck space reorder
[ok] Normalized space order:
       1. work
       2. project
       3. remote
       4. local
       5. blog
```

`ck space reorder` reconciles the stored sequence with reality: names whose
files are gone are dropped, newly discovered spaces are appended, duplicates
collapse, and the `project` sentinel keeps its slot (or is restored to the
front if a hand-edited state file omitted it). Positions are 1-based and
include the `project` row. Invalid positions and missing spaces are clean
errors (exit 2 / exit 1 respectively) and never persist a partial order.

> **Task vs. space mutation.** `ck move` / `swap` / `reorder` reorder **tasks**
> inside the current `PLAN.md`; `ck space move` / `swap` / `reorder` reorder the
> **global spaces** and never touch a plan. Likewise `ck delete <ID>` deletes a
> task, while `ck space delete <name>` deletes a whole space and its notes.

### Daily & Period Journals (`today`, `week`, `month`, `year`)

**Daily journal — `today`.** `today` is a reserved daily space. It is not
created automatically; initialize it explicitly:

```bash
ck today init
```

**Output.** `ck today`, `ck today st`, and `ck today list` are byte-identical
for daily spaces: a flat task list with a dated header
(`## Current Sprint (2026-11-04, Среда)`; the weekday is locale-aware, so an
English locale renders `Wednesday`). There is no progress bar, no
`CURRENT FOCUS`, no `WORK CONTEXT`, no Skipped / Backlog block — a daily
journal is just a list. Notes are shown inline under each task. Non-daily
spaces (`todo`, `local`, `remote`, custom) keep the full status view for `st`.
The date lives only in `~/.config/ck/state.json` as `today_date`; the Markdown
file itself keeps the plain `## Current Sprint` header.

**Rollover.** At the start of the first `ck today *` command of a new local
day, the journal rolls over: completed (`[x]`) tasks are **deleted** (there is
no `HISTORY.md` for `today`), while open (`[ ]`) and focused (`[>]`) tasks stay
in place with no ID churn. Notes attached to deleted tasks are dropped;
notes on surviving tasks follow the positional re-indexing. The date boundary
is local midnight (`datetime.now().date()`). Rollover is lazy — it happens on
your first `ck today` command of the day, not at 00:00 exactly. If
`today.md` was removed manually while `today_date` is still set, the next
command recreates it empty and warns first.

**Migration from pre-0.12.0.** If a regular space named `today` existed before
0.12.0, `ck today init` refuses. Run `ck today migrate` (renames it to `todo`
by default; `--name <new>` picks another target) and then `ck today init`.
`ck space rename today <new>` also still works for that legacy file.

**Restrictions.** `ck today save` and `ck today log` are refused (the daily
journal has no history). Every other task and space command works as usual
(`add`, `list`, `st`, `done`, `delete`, `move`, `swap`, `reorder`, `note`,
`notes`, `edit`, `dashboard`). `today` cannot be renamed while it is an active
daily journal; use `ck space delete today` to remove it entirely (this also
clears `today_date`).

**Period journals — `week` / `month` / `year` (v0.13.4).** The same
lifecycle extended to longer periods: each is a reserved
`DAILY_SPACES` member, explicitly initialized and rolled over lazily.

```bash
ck week init      # → spaces/week.md + week_date = 2026-W47
ck month init     # → spaces/month.md + month_date = 2026-11
ck year init      # → spaces/year.md  + year_date  = 2026
```

- **Headers.** `week` renders the ISO stamp — `## Current Sprint
  (2026-W47)`; `month` adds the locale month name — `(2026-11,
  November)`; `year` the bare stamp — `(2026)`. `today` keeps its
  locale weekday.
- **Rollover.** `week` resets when the ISO week changes (the ISO
  week-YEAR is used, so the week spanning New Year keeps one
  identity: Jan 1 2027 belongs to `2026-W53`); `month` on
  calendar-month change; `year` on New Year. Semantics are identical
  to the midnight rollover: completed rows deleted (no HISTORY),
  open/focused tasks carried with re-indexed IDs, notes remapped,
  missing files recreated with a warning.
- **Reserved names.** `ck space create week` refuses (`'week' is
  reserved. Run \`ck week init\`.`); an ACTIVE period journal cannot
  be renamed (its `<name>_date` state key would orphan) —
  `ck space delete week -f` removes it and clears the key.
  `migrate` is the legacy-`today` verb only.

### Shell Completion

`ck completion bash` / `ck completion zsh` print a completion script to
STDOUT — nothing is written to disk — so it can be loaded per session or
added to your shell config:

```bash
# Bash (~/.bashrc)
eval "$(ck completion bash)"

# Zsh (~/.zshrc, after `autoload -Uz compinit && compinit`)
eval "$(ck completion zsh)"
```

The scripts complete the core navigation commands and the **registered
project names** from `~/.config/ck/projects.json`; in Zsh every **global
space** from the persisted `spaces_order` is completed too. The Zsh matrix
below shows what the **first `<TAB>`** offers — there is no prefix-then-menu
step and no bare `-` insertion before the flag list.

| Input | First `<TAB>` shows |
| --- | --- |
| `ck <TAB>` | all commands **+ all spaces** (with descriptions) + registered projects |
| `ck st <TAB>` | registered projects |
| `ck st <project> <TAB>` | `--all`, `--edit`, `--global`, `--list` |
| `ck st -<TAB>` | the same flag list |
| `ck st -l <TAB>` | `--all`, `--edit`, `--global` (`--list` filtered out) |
| `ck list <TAB>` | registered projects |
| `ck <space> <TAB>` | `add`, `list`, `st`, `status`, `done`, `focus`, `start`, `note`, `notes`, `edit`, `dashboard` |
| `ck space <TAB>` | `list`, `create`, `rename`, `move`, `swap`, `reorder`, `delete` |
| `ck space move <TAB>` | existing spaces, including `project` |
| `ck space swap <TAB>` | existing spaces, including `project`; the second operand excludes the first |
| `ck space rename <TAB>` | existing spaces minus `project` |
| `ck space delete <TAB>` | existing spaces minus the protected `project`, `local`, `remote` |
| `ck local <TAB>` | the same space actions (`ck remote` and every custom space too) |
| `ck completion <TAB>` | `bash`, `zsh` |
| `ck register <TAB>` | `--name`, `--path` + registered projects |
| `ck<TAB>` | only `ck` — never `ck-clean`, `ck-dev`, `cklib`, `cksum` |
| `zzz<TAB>`, `<TAB>` at an empty prompt, `git <TAB>` | the ordinary command / git completion (never hijacked) |
| `ck foo <TAB>` | nothing — no filename fallback |

`ck st` treats the project as its **only positional**: with no argument yet it
suggests projects, while `ck st <project> <TAB>` and `ck st -l <TAB>` keep
offering the flags that are still unused. `ck <space> <TAB>` is routed
dynamically: `local`, `remote` and every custom space share one action
vocabulary, so a space added with `ck space create` completes immediately.

Space completion follows the **persisted `spaces_order`** from
`~/.config/ck/state.json`. The legacy `project` sentinel is surfaced only for
`move` / `swap` (it is never rendered by `ck space list`) and filtered from
`rename` / `delete`; `delete` also hides the protected built-ins
(`local` / `remote`). A missing, empty or unreadable state file or registry
degrades to plain command completion — no traceback, no noise in the prompt.

**The virtual `project` space.** `project` is not a space file: it stands for
the current directory-based project. Completion offers it exactly where it is
a valid target — `ck <TAB>` and `ck space move` / `ck space swap` — so it can
be positioned in the global space order like any other entry. It is
intentionally absent from `ck space rename` and `ck space delete` (the
virtual row can never be renamed or deleted) and from `ck space create`
(which takes a new name); `ck space reorder` takes no operand. Because
`project` is a sentinel rather than a file, `ck project …` routes to a space
that does not exist and fails instead of switching projects — address a
project by name from any directory instead (`ck list <project>`,
`ck st <project>`).

**`status` is a space-only alias.** `ck <space> status` is a synonym for
`ck <space> st`, and `ck <space> start` is a synonym for `ck <space> focus`.
There is no top-level `ck status` — use `ck st`. The top-level
`ck start <ID>` focuses a task in the active project, exactly what
`<space> start` does inside its own space.

Both scripts resolve the helper per TAB press through a small `_ck_bin`
function: a non-empty **executable `CK_BIN`** wins (a `ck-dev` session exports
the checkout's local launcher), otherwise the script falls back to the `ck`
found on `PATH`. A stale `CK_BIN` left by a removed checkout therefore
degrades to the installed binary instead of breaking completion; this protects
against `mise` or a re-exported `PATH` resolving a different `ck`. After
`ck update` re-installs the launcher, re-source the line (or open a new shell)
to pick up the latest script.

> **Fixture routing guard.** Paths under `.sandbox/` are disposable dev
> fixtures, so `ck register` rejects them in production (dev sessions still
> register them into the sandbox registry copy). Project completion also hides
> any `.sandbox/` entries left in an older registry, so a TAB press can never
> route `ck st` / `ck list` into mock data.

### Initialization & Registration

`ck init` is strictly local by default. It creates the `.ck/` project
structure and updates the project `.gitignore`, but it does **not** create or
modify `~/.config/ck/projects.json`.

Use `ck init --register` when the project should be initialized and tracked in
the global registry in one step. An already initialized project can be added
to the registry at any time with the standalone command `ck register` (use
`--path PATH` and/or `-n NAME` when needed).

Production registration validates the target: a path under any `.sandbox/`
tree is rejected with a clean error (exit 2) instead of being written to
`~/.config/ck/projects.json`. Dev sessions are exempt because their registry
writes land in the sandbox copy.

### Global Registry Hygiene

`ck dashboard` keeps registered projects visible even when a
project directory has been deleted or moved. Such entries are labeled
`[MISSING]`, and the output ends with an actionable tip:

```text
[i] Found X missing project(s). Run 'ck prune' to cleanup.
```

Run `ck prune` to remove those orphaned entries from
`~/.config/ck/projects.json`. The command prints every purged project path
and a summary count, so the registry cleanup is auditable.

### `ck list` Outside a Project

On a terminal, `ck list` inside a project opens with one muted context line so
the reader always knows which plan the rows belong to:

```text
$ ck list
[i] project: alpha — /home/me/work/alpha (1 open)
## Current Sprint
[ ] 1. ship the migration [#a1b2c3d4]
[>] 2. write the release notes [#b2c3d4e5]
```

The banner is **TTY-only**: when stdout is piped or redirected it is not
printed at all, so the listing stays byte-for-byte identical for `grep`, `cut`
and scripts. Discovery and unknown-project branches never print it.

Outside every project `ck list` never guesses. It does **not** silently
adopt the most recently active entry from the global registry — instead it
names what it found:

```text
$ cd ~/work            # holds registered projects alpha and beta
$ ck list
[!] Current directory is not a context-keeper project.

Available nested projects:
  - alpha
  - beta

To view tasks, navigate to a project directory or run: ck list <project_name>
```

A single nested project needs no choice, so its tasks are printed with the
project named in the section header:

```text
$ ck list
## Current Sprint (alpha)
[ ] 1. ship the migration
[>] 2. write the release notes
```

`ck list <project_name>` targets a registered project explicitly and works
from any directory; an unknown name is an error (exit code 1), never an empty
listing:

```text
$ ck list nope
ERROR: Project 'nope' not found.
```

When the registry knows about nothing nested under the current directory, `ck list`
also **scans the filesystem** (child and grandchild directories, depth ≤ 2) for
folders that physically carry a `PLAN.md`. Unregistered projects found that way are
listed *and* addressable by name, so the notice is always actionable — an empty
sandbox or a never-registered folder of projects still shows you what is there.
Hidden directories, dependency trees (`node_modules`, `venv`, …) and symlinked
directories are skipped.

When the current directory has no nested project but the **global registry**
knows other projects, the notice no longer dead-ends on "(none registered
here)" — it lists them under `Registered projects:` (up to 10 names; beyond
that it points at `ck dashboard`). Every name printed there is addressable
from any directory:

```text
$ ck list
[!] Current directory is not a context-keeper project.

Available nested projects:
  (none registered here)

Registered projects:
  - alpha
  - beta

To view tasks, navigate to a project directory or run: ck list <project_name>

$ ck list alpha          # works from anywhere
```

### `ck st` Outside a Project

`ck st` follows the very same discovery rules — it never silently adopts the most
recently active registry entry either:

- exactly **one** project nested under the current directory → its status is
  rendered, annotated with `<- <path>` so you can see which project was picked;
- **several** nested projects → the same choice notice, listing every option and
  pointing at `ck st <project_name>` / `ck list <project_name>`;
- **none** → the standard global fallback (most recently active registered
  project) or the explicit `No active project found` state — a clean exit, never
  a traceback.

`ck st <project_name>` targets a project explicitly from any directory, exactly
like `ck list <project_name>`; an unknown name exits 1 with
`ERROR: Project '<name>' not found.` The view flags then apply to the *named*
project: `ck st alpha -l` lists alpha's tasks, `ck st alpha --all` prints alpha's
status plus its full `PLAN.md`. `ck st -g` is the cross-project dashboard, so it
takes no project name (pairing them is a usage error).

`ck st --all` only ever prints the plan of the project the status block above it
actually shows — an ambiguous directory never pairs the discovery notice with
some other project's plan.

---

## Task Reordering

Reordering reshuffles **pending work** — the `[ ]` and `[>]` tasks — and nothing
else. Titles, status markers, headers, prose and the `## Completed` block are all
preserved; the focus marker travels with its task.

```text
$ ck list
## Current Sprint
[ ] 1. write the migration
[ ] 2. review the PR
[>] 3. ship the release
```

```text
$ ck move 3 1
[ok] Moved task #3 -> position 1

$ ck list
## Current Sprint
[>] 1. ship the release
[ ] 2. write the migration
[ ] 3. review the PR
```

Task IDs are **positional** (assigned 1..N in document order), so the number beside
a task changes when it moves — `#3` above became `#1`. The confirmation line always
echoes the ID you typed and the position it landed in.

`top` and `bottom` are accepted as aliases for the first and last active slot:

```text
$ ck move 1 bottom
[ok] Moved task #1 -> position 3
```

Swap two tasks' positions:

```text
$ ck swap 1 2
[ok] Swapped task #1 <-> task #2
```

Or set a whole relative order at once. Listed IDs move ahead of the unlisted ones,
which keep their relative order — so you never have to retype the entire list:

```text
$ ck reorder 2 1
[ok] Reordered active tasks: 2, 1
     New order:
       1. write the migration
       2. review the PR
       3. ship the release

## Current Sprint
[ ] 1. write the migration
[ ] 2. review the PR
[>] 3. ship the release
```

The confirmation is deliberately multi-line: the first line echoes the IDs you
applied, the indented block underneath is the order now stored in `PLAN.md`.
IDs are **positional**, so they are re-numbered after the move — the summary
shows the IDs as they exist *after* the reorder.

Because the file just changed, `ck reorder` immediately re-renders the sprint
view (byte-for-byte the `ck list` output for that project) so you see the result
without running a second command. `ck move` and `ck swap` keep their
single-line confirmation and do **not** auto-render.

### Completed tasks are never reordered

A completed (`[x]`) task records history, and its position is part of that record.
Targeting one aborts the **entire** operation — the file is left byte-identical,
so a command can never half-apply:

```text
$ ck move 4 1
[err] Cannot move completed task #4. Only pending/active tasks can be reordered.

$ echo $?
1
```

Exit codes: `0` success · `1` attempted to reorder a completed task · `2` usage
error (unknown task ID, out-of-range position, non-numeric ID, missing argument).

### Reordering inside spaces and daily journals

The same three verbs work inside every space and journal — `ck local`, `ck
remote`, any custom space, and the daily/period journals `today`, `week`,
`month`, `year`:

```text
$ ck local move 3 1
[ok] Moved task #3 -> position 1

$ ck today swap 1 2
[ok] Swapped task #1 <-> task #2

$ ck week reorder 2 1
[ok] Reordered active tasks: 2, 1
     New order:
       1. write the migration
       2. review the PR
```

The semantics are identical to the project commands: only active tasks move,
completed (`[x]`) tasks are refused with exit 1, positional IDs re-index, and
stable UUIDs, inline notes and descriptions follow their task. `reorder`
re-renders the refreshed space listing after the summary; `move` and `swap`
keep a single-line confirmation. In a daily journal the lazy rollover runs
first, exactly as it does for every other `ck today *` command.

---

## Stable Task IDs (UUID addressing)

Every task carries an 8-character base36 UUID in a hidden
`<!-- id: a1b2c3d4 -->` comment, written once by `ck add` (or stamped by
`ck migrate`) and never regenerated by re-indexing, reordering or deletion.
`ck list`, `ck st` and `ck notes` render it as a copy-paste-safe suffix:

```text
$ ck list
## Current Sprint
[ ] 1. ship the migration [#a1b2c3d4]
[>] 2. write the release notes [#b2c3d4e5]
```

Every ID-taking command accepts the UUID anywhere a positional number works —
`ck done`, `ck delete`, `ck start`, `ck focus`, `ck note`, `ck desc`, and the
space-routed `focus` / `start` / `note` variants. Specs may mix UUIDs with
numbers, ranges and lists:

```bash
ck done a1b2c3d4          # one stable address
ck done a1b2c3d4,3-4      # UUID + range in one spec
ck delete 2-4             # range
ck delete 1,3,5           # list
ck delete a1b2c3d4,2-3    # mixed; ONE confirmation, highest ID deleted first
```

Positional IDs still work and remain what `ck list` prints for navigation;
the UUID is the handle that survives the next mutation. Legacy hand-written
tasks without a UUID render **without** the suffix and keep working through
their positional IDs.

---

## Task Deletion

`ck delete <ID|spec>` (alias: `ck rm <ID|spec>`) permanently removes one or
more tasks from the active project's `PLAN.md` by default. Headers, prose and
every other task are preserved.

```text
$ ck delete 2
Task #2: review the PR
Permanently delete task #2 from space 'project'? [y/N]: y
[ok] Deleted task #2: review the PR from space 'project' (2 task(s) remaining, IDs re-indexed).
```

A spec removes several tasks with a **single** confirmation; deletion runs
highest-ID-first, so the positional shift can never hit the wrong row:

```text
$ ck delete 2-3,5
Task #2: review the PR
Task #3: rotate the API token
Task #5: archive the sprint
Permanently delete 3 task(s) from space 'project'? [y/N]: y
[ok] Deleted 3 task(s) from space 'project' (4 task(s) remaining, IDs re-indexed).
```

Use `-s` / `--space <name>` to target a global space explicitly:

```text
$ ck delete 3 --space work -f
Task #3: rotate the API token
[ok] Deleted task #3: rotate the API token from space 'work' (4 task(s) remaining, IDs re-indexed).
[info] Archived 1 process note(s) to HISTORY.md of space 'work'.
```

A cross-space deletion is isolated: it rewrites only
`~/.config/ck/spaces/<name>.md`, its `.json` note sidecar and its
`<name>.HISTORY.md`. The active project's `PLAN.md` is
never modified or switched. With `-s` omitted the command defaults
strictly to the active `project` context; it never guesses a space from the
working directory.

Task IDs are **positional**, so deleting one closes the numeric gap
immediately: the remaining tasks are renumbered 1..N in document order — no
broken sequences, no duplicate IDs. Process notes bound to the deleted task
(the active note or a paused one) are archived into the target's `HISTORY.md`
instead of being dropped, and the note IDs in the target's state shift with
the re-index so remaining notes stay bound to the right tasks.

- `-f` / `--force` skips the confirmation prompt for automation.
- Without `-f`, a non-interactive session (piped stdin/stdout) **refuses**
rather than deleting blind (exit 2).
- Task IDs are positional numbers or stable UUIDs; full specs (`2-4`,
`1,3,5`, `a1b2c3d4,3-4`) are accepted. `ck delete work` is a clean error
that points at `ck space delete work` instead of guessing.
- An unknown `--space` target is a clean not-found error (exit 1); unsafe
names are rejected as usage errors (exit 2).

Exit codes: `0` deleted · `1` space not found · `2` aborted, unknown/invalid
ID or spec, invalid space name, missing argument.

> **Task vs. space deletion.** `ck delete <ID> [-s <space>]` removes one
> task; it never removes a global space. Deleting a whole space and its note
> sidecar is the deliberately spelled-out `ck space delete <name> [-f]`
> command (no short alias).

---

## ROADMAP mirroring (`ck done`)

Projects often keep a hand-maintained `ROADMAP.md` checklist beside the plan.
`ck done` keeps it in sync: every `- [ ]` / `- [>]` / `- [~]` line whose title
**exactly** matches a completed task title flips to `- [x]`.

```text
ROADMAP.md before              after `ck done` of "Ship the release"
- [ ] Ship the release    →    - [x] Ship the release
- [ ] Ship the release candidate   (untouched — different title)
- [>] Polish the UI                (untouched — not completed)
```

The mirror is deliberately conservative and **best-effort**: exact title match
only (annotated done rows such as `(v0.13.5)` are never rewritten), a missing
`ROADMAP.md` is a no-op, and any I/O or encoding error is swallowed so it can
never break the `done` result or exit code.

---

## ck save Workflow
`ck save` records a **checkpoint**; it does not complete the active task.
Task completion remains the explicit `ck done <ID>` action (which graduates
the task — notes included — into HISTORY.md).

1. Show the current active task and state plainly that it stays open.
2. **Step 1 — local journal (no Git):** enter an optional note body (inline
   or via your editor), then a short summary; a dated entry is appended to
   `.ck/JOURNAL.md`.
3. **Step 2 — optional local Git commit:** choose a commit message and
   confirm. Only the Context Keeper artifacts are staged; `ck` never pushes.
   If Git is unavailable or you decline, the journal entry stays saved.
4. Auto-archive JOURNAL.md when the limit is reached (gapless rotation,
   original preserved as a compressed `.md.gz` archive by default).

---

## <a name="ai-workflow"></a>AI Workflow

`ck export` assembles everything an AI assistant needs to know about the
current project into ONE clean Markdown document on STDOUT — paste it
straight into an AI chat (opencode, Claude, …), an issue body or a
hand-off note.

```bash
ck export
```

Output sections (fixed order, plain text — no ANSI codes, safe to pipe):

1. `# CK Context Export: <project>` — header with a generation stamp;
2. `## Plan (PLAN.md)` — the current plan verbatim: open / focused /
   paused tasks, inline notes, stable `<!-- id: ... -->` references;
3. `## History (HISTORY.md)` — the completed-task ledger;
4. `## Recent Commits` — `git log -n 5 --oneline` of the project root
   (a muted note when the directory is not a git repository).

```bash
ck export > context.md        # save for later / attach as a file
ck export | clip              # or pipe it straight into the clipboard
```

### Focus one task

```bash
ck export --task 7
```

Prints ONLY task #7: its status, line and process notes. The ID is
looked up in PLAN.md first (the same numbering `ck list` prints); when
the plan has no such ID the lookup falls back positionally to
HISTORY.md (1 = the oldest completed entry), so finished work can be
exported by the same handle. An unknown ID exits 1.

### Include recent error logs

```bash
ck export --with-errors
```

Appends a `## Recent Errors` section: the tails of the most recently
modified `*.log` / `*.err` files found in `airlock/` and `tests/`
under the project root (up to 3 files, last 40 lines each, newest
first, each wrapped in a fenced text block). When the folders hold no
logs, the section prints a muted note instead of disappearing.

Flags combine: `ck export --task 7 --with-errors`.

### AI Drafts (`ck summarize` / `ck suggest`)

`ck` can hand the same context to an external AI command. It never calls a
provider API itself and never stores credentials: point `CK_AI_CMD` at any
command that reads a prompt from STDIN and writes the answer to STDOUT.

```bash
export CK_AI_CMD='llm -m gpt-4o-mini'   # or your own wrapper script
ck summarize                             # short status digest
ck suggest                               # Conventional Commits message draft
ck suggest --note                        # process-note draft for the active task
```

`ck summarize` covers focus, progress, blockers and one suggested next step.
`ck suggest` drafts a commit message from the plan, history, recent commits and
the current working-tree summary; `--note` narrows the context to the active
task and asks for 1-3 factual sentences. Answers go to STDOUT unchanged (one
surrounding Markdown fence is unwrapped), so they compose with your normal
tools:

```bash
ck suggest | git commit -F -
ck note 3 "$(ck suggest --note)"
```

Drafts are suggestions, never applied automatically: review before using.
Without a configured command, `--print-prompt` prints the exact prompt and
exits 0 — pipe it to any tool or use it to inspect the context:

```bash
ck summarize --print-prompt | your-ai-tool
```

`CK_AI_TIMEOUT` overrides the 120-second command deadline. `CK_AI_CMD` is split
with shell-like quoting but executed **without a shell**, so pipes, redirects
and `$VARIABLES` are not expanded — put those in a wrapper script. The prompt
contains the full plan/history context (and a bounded working-tree diff), so
only configure a command you trust with that data.

### Role prompts (`ck prompt`)

`ck prompt` prints the AI system prompt for the current project without
touching the network. No `--role` prints the default engineer prompt — the
exact text `ck init` writes to `.ck/prompt.md`; `--role architect|reviewer|\
maintainer` prints one of the embedded role prompts (also readable under
`templates/prompts/`):

```bash
ck prompt --role reviewer            # print it to STDOUT
ck prompt --role reviewer --install  # write it to .ck/prompt.md
```

`--install` is idempotent and refuses to clobber a `.ck/prompt.md` that
differs from the requested text — re-run with `--force` once you have seen
the current file. Printing works outside a project, so the text pastes
straight into any assistant's system prompt; `--install` needs a project
(`ck init`). The role texts ship inside the package, so they exist in a
production install where `templates/` does not.

---

## Process Notes & Unfocused / Paused Context (`[~]`)

A **process note** (`ck note <ID> <text>`) is a lightweight scratchpad attached to
a task. Every call **appends** a new timestamped entry — it never overwrites an
earlier note. Notes live INLINE in `.ck/PLAN.md`, directly beneath the task
they belong to (`* Note (2026-11-04 14:32 UTC): text`), and spaces keep their
`~/.config/ck/spaces/<name>.json` sidecar. The note lifecycle:

- **Append** — `ck note <ID> <text>` adds a note entry to that task;
  `ck note <text>` keeps the active-task shortcut (focused task, else first open
  task). `ck note <ID> --list` prints the task's notes with timestamps;
  `ck note <ID> --clear` removes all of them.
- **Display** — `ck st` shows one `* Note:` line per entry under the task that
  owns it, and `ck dashboard -v` shows them per project (including for
  registered projects viewed from another directory). With two or more entries
  each line carries an `(HH:MM UTC)` marker so the sequence is readable.
- **Complete** — `ck done <ID>` graduates the whole task into `HISTORY.md`:
  every note entry travels beneath the `- [x]` ledger line in append order,
  one `* Note (<ts> UTC)` line per note. Notes are user data: they graduate
  into history, they are never silently dropped.

**Note timestamps.** `ck note <ID> --list`, `ck st`, and `ck notes`
render timestamps uniformly as `HH:MM UTC` for today's notes, and
`YYYY-MM-DD HH:MM UTC` for older ones. HISTORY.md entries stamp every
inline note with its full `(YYYY-MM-DD HH:MM UTC)` marker.

**Storage and migration.** Since v0.13.0 notes are stored INLINE in
`PLAN.md` as indented `* Note (<ts> UTC): <text>` lines bound to their
task node — there is no per-project `state.json` anymore. Legacy
pre-0.13 projects (notes inside the `.ck/state.json` monolith) are
upgraded by `ck migrate --apply`, which inlines every note beneath its
task (after backing the whole `.ck/` up). Read-only commands never
rewrite the plan.

**Global spaces and migration.** Spaces use the same inline-note
format — their sidecar lives at `~/.config/ck/spaces/<name>.json`.
Whole fleets of spaces and projects can be upgraded in one pass:

```bash
ck migrate --spaces --apply   # every space in ~/.config/ck/spaces/
ck migrate --all --apply      # spaces + every registered project
```

`--spaces` moves each completed `[x]` row into `<name>.HISTORY.md`
(dated ledger entry + UUID, notes travel beneath), stamps the remaining
tasks with UUIDs, and inlines the `<name>.json` sidecar beneath its
tasks before deleting it — after backing the whole spaces directory up
to `~/.config/ck/spaces_backup_0.13.3/`. Daily spaces (`today.md`)
keep no history, so their completed rows are deleted permanently,
matching the midnight rollover. `--all` continues with every project in
`~/.config/ck/projects.json`, printing a per-project `[ok]` / `[!]`
summary; projects already at v0.13.0 are skipped and one failing
project never aborts the batch. Both commands dry-run by default —
add `--apply` to write.

### Switching focus

Focus is switched with `ck focus <NEW_ID>`: the current `[>]` is parked as
`[~]` (paused) and the target becomes the new focus. The task that loses
focus is handled according to whether it carries a note:

- **With a note** — the task stays in PLAN.md with the `[~]` marker and its
  scratchpad attached (never orphaned under the new focus). In `ck st` it
  appears in the dedicated `[~] Paused` block:

  ```text
   -> WORK CONTEXT:
      [>] Focus:
         - [#3] write docs
      [~] Paused:
         - [2] implement API mapping [#b2c3d4e5]
           * Note: paused mid-refactor — mapping layer half done
      [x] History (last 3):
         (none completed)
      >> Backlog: 2 tasks remaining
  ```

  The switch itself reports the parking:

  ```text
  -> Focused [3]: write docs
  [i] Task [2] implement API mapping parked as [~] — paused (notes preserved; graduate into HISTORY.md on `ck done`).
  ```

- **Without a note** — before the switch completes, an interactive TTY session
  offers to capture the context first:

  ```text
  $ ck focus 3
  Task #2 lost focus. Add a process note? [y/N]: y
  Note text: paused mid-refactor — mapping layer half done
  * Note saved for [2]: paused mid-refactor — mapping layer half done
  -> Focused [3]: write docs
  ```

  Answering `N` (or just pressing Enter) proceeds with the switch and emits the
  soft hint instead:

  ```text
  -> Focused [3]: write docs
  [!] Task #2 parked as [~] without a note. Attach one via `ck note <ID> <text>`.
  ```

  Non-interactive sessions (CI, pipes, scripts — stdin or stdout not a TTY)
  never prompt and always get the soft hint. Flags: `--no-input` skips the
  prompt unconditionally; `-y` / `--yes` assumes "yes" and asks only for the
  note text.

  (Switching back with `ck focus 2` parks the new focus as `[~]` and restores
  the note of the resumed task; completing it with `ck done 2` graduates it —
  note included — into HISTORY.md.)

- **Idempotency** — `ck focus <ID>` / `ck start <ID>` on the already-focused
  task is a clean no-op: it prints `Task #<ID> is already focused.`, never
  prompts for a note, and does not re-assign focus.

- **start never steals focus** — `ck start <ID>` while another task holds
  `[>]` aborts with exit 1 before any change:

  ```text
  $ ck start 3
  ERROR: Task #2 is already focused. Use: ck focus 3 to pause it and switch.
  ```

  With NO focus held, `ck start <ID>` focuses the target — this is how a
  paused (`[~]`) task is resumed. `ck start 0` / `ck focus 0` RESET focus:
  the task returns to open (`[ ]`), never parked as paused
  (`Task #N lost focus — returned to open (not paused).`).

Every task parked as `[~]` — with or without a note — stays listed under
**`[~] Paused`** in `ck st` and `ck dashboard -v` until it is re-focused
(`ck focus <ID>`, or `ck start <ID>` with no other focus) or completed
(`ck done`). A paused task's note stays bound to it across further focus
switches and graduates into HISTORY.md with it.

### Status layout (`ck st`)

`ck st` renders a strict, PURE-ASCII WORK CONTEXT block. Sections appear in
this order:

1. **`[>] Focus`** — the explicitly focused task (`ck start` / `ck focus`).
   When nothing is focused the slot is labelled **`[>] Next`** instead and
   shows the first open task (display only, `PLAN.md` is never mutated).
2. **`[~] Paused`** — tasks parked by a `ck focus` switch, each with its
   bound process notes; renders `(none)` when nothing is paused.
3. **`[x] History (last 3)`** — the latest completed tasks from HISTORY.md
   (`- [x] <ts>: <title>`); `ck st --history N` widens the view to the last
   N entries.
4. **`>> Backlog`** — the highlighted BOTTOM BANNER of the block: a single
   count line (`N task(s) remaining`, singular when `N = 1`) for the TOTAL
   active workload — open + focused + paused, completed excluded. It is
   deliberately NOT reduced by the tasks shown in Focus or Paused — those
   sections name individual tasks, the banner counts the overall remaining
   workload. Rendered with an orange/amber background highlight (inverted,
   bold black-on-amber) so it visually pops as the last line of WORK CONTEXT.

An explicit focus is also duplicated at the top of the card as
`-> CURRENT FOCUS: [#<id>] <title>` (with its note). When no task is focused
but pending work remains, `ck st` prints a read-only hint banner —
`[!] No active focus set. Run 'ck start <ID>'` — and points at `[>] Next`.
It never auto-focuses or writes to `PLAN.md`.

### Viewing notes: `ck notes`

`ck notes` lists every active process note in the project in two sections —
the focused task's notes and each paused task's bound notes (paused entries
without a note are shown with a `(no note)` marker so the paused context stays
fully visible). All entries of a task are listed in append order:

```text
$ ck notes
[>] Active Focus:
   - [3] write docs [#a1b2c3d4]
     * Note: outline the CLI section
     * Note (14:32 UTC): add migration examples
[!] Unfocused / Paused Context:
   - [2] implement API mapping [#b2c3d4e5]
     * Note: paused mid-refactor — mapping layer half done
   - [4] refactor parser [#c3d4e5f6]
     (no note)
```

`ck note <ID> --list` narrows the same view to ONE task with full timestamps:

```text
$ ck note 3 --list
[3] write docs
   * Note (2026-11-03 14:31 UTC): outline the CLI section
   * Note (2026-11-03 14:32 UTC): add migration examples
```

When nothing carries a note: `[i] No active process notes found.`

---

## Task Descriptions (`ck desc`)

A **process note** is an append-only scratchpad; a **description** is the
task's editable statement of WHAT it is and HOW to approach it. It lives
INLINE in `PLAN.md` as indented `> text` lines directly beneath the task
bullet — plain text, git-diffable, no sidecar files:

```
- [ ] Ship release <!-- id: a1b2c3d4 -->
  > Cut 0.14.0 when the notify tests are green
  > Bump config/pyproject/README in one commit
  * Note (2026-11-16 10:00 UTC): waiting on CI
```

```text
$ ck desc 2                      # show (prints the stored text verbatim)
$ ck desc 2 build the thing      # set (replaces the whole value)
$ echo "step one
step two" | ck desc 2 --stdin    # multiline from STDIN (blank lines kept)
$ ck desc 2 --clear              # remove the block
```

Rules:

- **Show** — `ck desc <ID>` prints `No description on task #<ID>.` and
  exits 0 when the task has none;
- **Set** — the value is replaced WHOLE on every call (unlike the
  append-only notes); text tokens are joined with single spaces;
- **Clear** — `--clear` cannot be combined with a text value (exit 2);
- **Rendering** — `ck st` shows the description in the CURRENT FOCUS
  block, `ck list` and `ck export --task` render the `> text` lines
  beneath their task; a description-less plan keeps byte-identical
  output everywhere;
- **Ownership** — only indented `>` lines directly beneath a task
  bullet (or its note/description block) attach to it. Column-0
  blockquotes and `>` lines after unrelated prose stay unowned prose,
  so hand-written Markdown keeps its meaning;
- **Round-trip** — descriptions survive every parse/render cycle
  byte-exactly, including CRLF files and either note/description order.

---

## <a name="deadlines--notifications-due-notify-check"></a>Deadlines & Notifications (`--due`, `ck notify --check`)

A task can carry a **deadline**: a strict calendar date stamped INTO the
task line itself as a trailing `@due(YYYY-MM-DD)` marker. The AST keeps
the clean title plus the date; the marker is re-emitted before the
`<!-- id: ... -->` comment, so plans round-trip byte-exactly:

```
- [ ] Fix the bug @due(2026-11-01) <!-- id: e5f6a7b8 -->
```

```text
$ ck add "Fix the bug" --due 2026-11-01
$ ck todo add "Restore backups" --due 2026-12-01   # spaces, same flag
```

- **Validation** — both the shape (`YYYY-MM-DD`) and the calendar are
  checked: `2026-02-30` and `tomorrow` are clean usage errors (exit 2).
  A `@due(...)` written by hand with an impossible date stays plain
  title text — user content is never silently eaten;
- **`ck st`** — every view (CURRENT FOCUS, `[>] Focus`, `[>] Next`,
  `[~] Paused`) marks a past date with a bold `[!] OVERDUE <date>` and
  a today/future date with a muted `(due <date>)`. `ck list` suffixes
  the marker itself;
- **`ck notify --check`** — the cron entry point. QUIET: no banner, no
  color, one line per ACTIVE task whose due date has arrived (due
  today or overdue), sorted by date; completed tasks are excluded.
  Exit codes: `0` nothing due, `1` at least one task is due, `2` usage
  or unbound-project errors;

Cron example — check every morning at 08:00 and surface anything due
through `notify-send` (Linux) or `osascript` (macOS):

```bash
# crontab -e : deadline check at 08:00
0 8 * * * (cd /home/user/projects/my-project && ck notify --check) | \
  xargs -r -I{} notify-send "ck deadline" "{}"
# exit 0 = nothing due (empty output -> xargs -r sends nothing)
```

`--check` targets the ACTIVE project: run it from the project
directory (as above), or loop over several projects in one entry:

```bash
0 8 * * * for p in /home/user/projects/alpha /home/user/projects/beta; do
    (cd "$p" && ck notify --check) | \
      xargs -r -I{} notify-send "ck deadline: $p" "{}"
  done

# v0.14.7: one entry for the project AND every global space
0 8 * * * (cd /path/to/project && ck notify --check --all) | \
  xargs -r -I{} notify-send "ck deadline" "{}"
```

---

## Colors

Status badges are colored **by default** and keep their color when the output is
piped or redirected to a file: `[!]` bold yellow, `[i]` cyan, `[ok]` bold green,
`[err]` and `ERROR:` bold red.

A notice colors its **entire line**: the badge and the sentence that follows are
one styled run, closed by a single reset at the end of the line.

```text
[!] PLAN.md not found.          <- whole line bold yellow, not just "[!]"
[i] Run 'ck init' in a project. <- whole line cyan
```

This is the same engine for root-level commands and for the hints printed under
the dashboard tables, so a notice looks identical wherever it appears. Because
styling occupies zero terminal columns, coloring the full line never reflows the
table above it.

Every message color comes from one table, so the palette cannot drift between a
badge and a banner:

| Role | Color | Used by |
|---|---|---|
| `warn` | bold yellow `\033[1;33m` | `[!]` badges, the `[!] SANDBOX MODE ACTIVE` banner, focus hints |
| `info` | cyan `\033[36m` | `[i]` badges and hints |
| `ok` | bold green `\033[1;32m` | `[ok]` badges, success confirmations |
| `err` | bold red `\033[1;31m` | `[err]` badges, `ERROR:`, hard failures |
| project | bold magenta `\033[1;35m` | project names in `GLOBAL DASHBOARD` |

Each is emitted as a **single combined SGR run**, never as a split `1m` + `33m`
pair — a split pair can leave the trailing text inheriting bold-but-uncolored
state on some terminals.

Project names use bold magenta precisely so they can never be mistaken for a cyan
`[i]` hint. Space names in `SPACES` keep their own styling, and the active project
row was removed from `ck space list`; every listed name is bold magenta.

The sandbox banner is drawn by the same framing primitive as every other banner:

```text
┌─────────────────────────────────────────────────────┐
│ [!] SANDBOX MODE ACTIVE                             │
│ Active binary: /home/user/.local/bin/ck             │
│ Type 'exit' or press Ctrl+D to return to production │
└─────────────────────────────────────────────────────┘
```

The frame is measured in terminal **columns** on the plain text and styled
afterwards, so a long path widens the box instead of wrapping, and no escape
sequence can ever shift a border.

`NO_COLOR` is the only opt-out:

```bash
NO_COLOR=1 ck st          # plain text, no escapes
ck dashboard > log.txt    # badges stay colored inside the file
```

`ck -h` uses the same color scheme as status badges; `NO_COLOR=1` disables it.
Piped output is always plain.

---

## <a name="editor-resolution"></a>⌨️ Editor Resolution

`ck edit`, `ck log`, and the `e=editor` note option in `ck save` launch an external editor. The editor is resolved by strict precedence — the first match wins:

1. **Project config** — the `"editor"` key in `.ck.json` at the project root (the directory containing `.ck/`)
2. **`$VISUAL`** environment variable
3. **`$EDITOR`** environment variable
4. **System fallback** — `nano` if installed, otherwise `vi`

### Configure per-project (highest priority)
Create `.ck.json` next to the `.ck/` directory:
```json
{
  "editor": "code --wait"
}
```
The value may include arguments (it is passed to the shell-launched editor command). A malformed or unreadable `.ck.json` is ignored gracefully.

### Configure globally
```bash
export VISUAL="vim"   # wins over EDITOR
export EDITOR="nano"  # used when VISUAL is unset
```

> `$VISUAL` takes precedence over `$EDITOR` because that is the classic Unix convention: `VISUAL` designates a full-screen editor, `EDITOR` a line editor fallback.

---

## 🔧 Core Mechanics

### Task Syntax
The parser accepts both canonical CommonMark and the legacy no-space form; the writer always emits canonical:

```
- [ ] open task      (canonical, accepted)
- [] open task       (legacy input — canonicalized to `- [ ]` on write)
- [>] focused task   (exactly one focus is enforced on write)
- [~] paused task    (parked by `ck focus`; resumes with `ck start` / `ck focus`)
- [x] done task      (lives in HISTORY.md — never written into PLAN.md)
- [ ] task with deadline @due(2026-12-01)   (trailing marker; see Deadlines)
```

Every task line carries a stable `<!-- id: 8-char-uuid -->` comment, written once and never regenerated (re-indexing, reordering and section edits all preserve it). Process notes render as indented `* Note (<ts> UTC): <text>` lines directly beneath their task; a multiline description renders as indented `> text` lines beneath it (see [Task Descriptions](#task-descriptions-ck-desc)).

### Auto-Archive
When `HISTORY.md` or `JOURNAL.md` reaches `HISTORY_LIMIT` entries it is rotated into a timestamped archive and a fresh file is started. Rotation is crash-safe: the new content is staged before the old file is renamed.

| Parameter | Default | Meaning |
|-----------|---------|---------|
| `HISTORY_LIMIT` | `1000` | Entry count in `HISTORY.md` that triggers rotation |
| `MAX_BAK_FILES` | `100` | Maximum retained archives; the oldest are purged FIFO after each rotation |
| `COMPRESS_ARCHIVES` | `True` | Rotate into gzip-compressed `HISTORY_<date>_<time>.md.gz` (Python's built-in `gzip` module — fully cross-platform, no external binaries) instead of legacy `HISTORY_<date>_<time>.md.bak` |

`ck log --all` shows the combined history: every archive (`.md.gz` transparently decompressed and legacy `.md.bak`, oldest first) followed by the current `HISTORY.md`. A corrupted archive is skipped with a warning instead of breaking the view.

### Data Integrity & Concurrency
- All writes are atomic (temp file + rename) — readers never see torn files
- Registry, PLAN.md, HISTORY.md, JOURNAL.md and global state.json mutations serialize on `*.lock` files via `fcntl.flock`
- Locking is **fail-closed**: if a lock cannot be acquired within 5s the operation aborts with a clear error instead of proceeding without protection
- A corrupt registry (`projects.json`) is never silently wiped: it is moved to a timestamped `.bak` before a fresh registry is created
- The renderer never overwrites non-task lines (headers/prose are preserved on every mutation)

### Environment Variables

| Variable | Effect |
|----------|--------|
| `CK_SANDBOX` | `1` activates sandbox routing (`ck-dev` sets it for the session; `CK_DEV=1` and `--sandbox` are equivalents) |
| `CK_CONFIG_DIR` | Override `~/.config/ck/` (useful for tests, CI) |
| `CK_BIN` | Absolute path to the `ck` binary used by shell completion (set by `ck-dev`) |
| `CK_HISTORY_LIMIT` / `CK_MAX_BAK_FILES` / `CK_COMPRESS_ARCHIVES` | Runtime overrides for the history-rotation parameters above |
| `CK_AI_CMD` | External AI command for `ck summarize` / `ck suggest` (prompt on STDIN, answer on STDOUT) |
| `CK_AI_TIMEOUT` | Deadline in seconds for `CK_AI_CMD` (default 120) |
| `CK_DISABLE_UPDATE_CHECK` | `1` disables the startup update probe |
| `CK_DEBUG` | `1` writes the debug log to `.sandbox/dev.log` |
| `NO_COLOR` | Disables ANSI styling |

`CK_CONFIG_DIR` has the highest precedence: the registry (`projects.json`), `state.json` and the whole spaces tree move with it. The test suite points it at a throwaway directory for every test, so `pytest` never reads or writes your real `~/.config/ck/`.

> **Upgrading from a release that predates the pytest isolation and seeing stale `[MISSING]` entries?** Run `ck prune` once in production. Since testing moved to a throwaway `CK_CONFIG_DIR`, `pytest` no longer writes to `~/.config/ck/projects.json`, so this situation cannot recur. `ck dashboard` never prunes automatically on purpose: a temporarily unavailable folder (network mount, unplugged USB stick) must not silently delete user data.

### VCS Integration
Local commits only. `ck save` commits if you confirm; `ck` never pushes. `ck update` fast-forwards the installation itself only when the work tree is clean, then refreshes an installed copy (`~/.local/bin/ck`) so production stays in sync with the checkout. Standalone (one-line installer) deployments have no `.git` metadata: there `ck update` re-runs the remote installer in place (`curl | tar`), preserving `.ck/`. Standalone installs also get a throttled startup version check against the GitHub releases API — a single stderr line prompting `ck update` when a newer release exists (opt out: `CK_DISABLE_UPDATE_CHECK=1`).

---

## <a name="developer-environment"></a>🧪 Developer Environment & Isolated Sandbox

`ck` ships with a Zero-Trust development mode: everything you do against real project data is **read-only**, and every write lands in a disposable sandbox. It is impossible for a dev session to corrupt production user data.

### `ck info` in a dev session

**`ck info` in a dev session.** Inside `./ck-dev`, `ck info` reports the **resolved** config path, e.g. `config_dir: /home/you/.config/ck`, not the sandbox path. This is intentional: sandbox mode is *write interception*, not *read isolation* — reads transparently fall through to production until a sandbox copy exists (the documented dev read-through). To see the effective sandbox root, check `CK_SANDBOX_ROOT`:

```bash
echo "$CK_SANDBOX_ROOT"
# /path/to/checkout/.sandbox
```

### Isolated Sandbox (`.sandbox/`)

`.sandbox/` is a git-ignored directory at the repository root. It safely stores dev-mode artifacts — sandboxed project copies, pseudo-configs, and debug logs — without dirtying the main working tree:

```bash
.sandbox/
├── projects/            # redirected per-project writes
│   └── <name>-<hash>/   # one sandbox dir per real project
│       └── .ck/         # PLAN.md, HISTORY.md, JOURNAL.md, locks …
├── config/              # sandboxed global registry / state / spaces
│   └── spaces/          # local/, remote/, custom spaces, today/ (isolated)
└── dev.log              # debug log (see below)
```

- Created automatically on the first dev-mode write; never committed (`.gitignore`).
- Project sandbox copies are **seeded from the real state** (e.g. appends to a sandboxed `HISTORY.md` start from the real history), so a dev session mirrors production without mutating it.
- **Global spaces are the exception: they are strictly isolated.** `~/.config/ck/spaces/` is replaced by `.sandbox/config/spaces/` for the whole session, so host spaces are never read or discovered; the sandbox seeds its own empty `local` / `remote` scaffolds (initialize `today` explicitly there when needed).

### Safe Development Binary (`ck-dev`)

`ck-dev` is the sandbox entrypoint. It activates `CK_SANDBOX=1` (the `--sandbox` flag and `CK_DEV=1` do the same) and then behaves like `ck`, with one crucial difference:

- **Reads are real for projects** (with sandbox read-your-writes): dashboards, status, and task lists reflect your actual projects — unless a project sandbox copy exists (seeded by a previous dev-mode write or `sandbox setup`), in which case that copy is read so chained dev commands compose. **Global spaces read only the sandbox copy** — production spaces never leak into the session.
- **Writes are intercepted**: ALL write operations — task mutations (`add` / `start` / `focus` / `done`), `PLAN.md` edits, JOURNAL.md appends, lock files, backups, spaces (`add` / `focus` / `done` / `note` / `space create|rename|delete`), registry changes — are redirected strictly into `.sandbox/`.

Bare `ck-dev` enters an interactive **session subshell**. On entry the warning banner reports the **active binary**, resolved dynamically at runtime (`command -v ck` semantics — never hardcoded), and after you leave by typing `exit` (or pressing Ctrl+D) the exit handler reports the global binary that takes over:

```text
┌──────────────────────────────────────────────────────────────┐
│ [!] SANDBOX MODE ACTIVE                                      │
│ Active binary: /home/you/projects/context-keeper/ck          │
│ Type 'exit' or press Ctrl+D to return to production          │
└──────────────────────────────────────────────────────────────┘
...
[ok] Exited sandbox mode. Active binary is now: /home/you/.local/bin/ck
```

The banner width is **dynamic** — it expands or contracts to fit the active binary path without wrapping or breaking the borders.

The sandbox path is pinned to the **front of `PATH`** for the session (and self-healed on every resolution inside the session shell), so `command -v ck` inside the sandbox returns the checkout's local dev binary even when a globally installed `ck` or a shell rc re-export would otherwise shadow it.

A top-level `exit` argument (e.g. `./ck-dev exit`) is a **safeguard**, not an exit: a subshell session is a real shell process that only your typed `exit` / Ctrl+D can close, so the wrapper refuses with exit code 1 and no new subshell:

```text
$ ./ck-dev exit
[!] 'ck-dev exit' cannot close an active subshell.
[!] To exit sandbox mode, type 'exit' or press Ctrl+D.
```

Production state stays immutable while `IS_DEV` is active: the real `~/.config/context-keeper/` and real `PLAN.md` files are never modified (verified byte-for-byte, including mtime, in the test suite). Two extra guardrails are enforced in dev mode:

- `ck-dev save` records the history entry into the sandbox but **skips the Git commit phase**.
- `ck-dev update` refuses to fetch/pull the installation.

```bash
./ck-dev add "experiment safely"     # writes land in .sandbox/
./ck-dev st                          # status reads the REAL project
```

### Cleanup Utility (`ck-clean` / `ck dev clean` / `ck sandbox clean`)

`ck-clean` (or `ck dev clean` / `ck sandbox clean`) safely and recursively purges `.sandbox/` to reset dev state. Missing directory → graceful no-op. Single-line confirmation on stdout; failures report to stderr with a non-zero exit code.

```bash
./ck-clean
# [ck-clean] Sandbox environment cleared successfully.
```

### Automated Sandbox Fixtures (`ck-dev sandbox setup`)

`ck-dev sandbox setup` builds a complete, disposable mock environment inside `.sandbox/` — registered and unregistered projects, bulk history/archive data, and a registry entry whose folder is deliberately missing:

```bash
.sandbox/
├── config/
│   └── projects.json          # registry mock: alpha + orphaned-deleted
└── projects/
    ├── alpha/                 # registered & active: 6 tasks (title numbering skips 5),
    │   └── .ck/               # 120 history.log entries, 5+2 archives,
    │                          # HISTORY.md exactly at the rotation limit
    ├── beta/                  # initialized, NOT registered (ck register)
    ├── gamma/                 # plain dir, no .ck/ (non-ck behavior)
    └── (orphaned-deleted)     # registry-only → [MISSING] tag / ck prune
```

Because a sandboxed registry copy now exists, dev-mode reads (dashboards, `prune`) use it — the fixture environment fully replaces production state for the session. Setup writes are confined to `.sandbox/` **by construction**; `~/.config/ck/` is never touched.

```bash
./ck-dev sandbox setup
CK_SANDBOX=1 ./ck-dev dashboard   # → alpha + [MISSING] orphaned-deleted
CK_SANDBOX=1 ./ck-dev prune     # → purges orphaned-deleted (sandbox only)
./ck-dev sandbox clean          # → reset the workspace
```

### History Rotation Stress Emulator (`ck dev emulate`)

`ck dev emulate` is a developer-only, interactive demonstration of the history
machinery end to end. It is strictly sandbox-guarded: without an active dev
session or an existing `.sandbox/` directory it aborts with
`[i] Not in sandbox mode — emulator aborted.` and creates nothing.

The emulator works inside a dedicated `.sandbox/projects/sandbox_stress/`
project (isolated from the `alpha`/`beta` fixtures), writes a LOCAL `.ck.json`
config override (`HISTORY_LIMIT=5`, `MAX_BAK_FILES=2`, `COMPRESS_ARCHIVES=true`)
and runs **3 cycles**, each pausing ~1.7s between steps:

1. Generate a batch of tasks + history entries (`[info] Generating task batch
   for cycle N...`);
2. Log the threshold hit (`[info] HISTORY.md threshold reached`) and the
   pre-archive state;
3. Rotate into a compressed archive (`[+] Rotated HISTORY.md →
   HISTORY_<timestamp>.md.gz`), enforce FIFO purge at `MAX_BAK_FILES`
   (`[fifo] purged …`), pause, repeat;
4. Finish with a summary panel: retained archives (gz vs raw sizes), the
   `ck log --all` viewing command, and the `ck dev clean` cleanup hint.

```bash
./ck-dev dev emulate                                   # or: ck dev emulate
cd .sandbox/projects/sandbox_stress && ck log --all    # full merged history
./ck-dev dev clean                                     # reset when done
```

### Manual Testing Walkthrough (Contributors)

**Safety first — zero host impact.** The moment a sandbox session starts, every global registry interaction — `register` / `unregister` / `prune` mutations and dashboard reads alike — is re-routed from your host machine's `~/.config/ck/projects.json` to `.sandbox/config/projects.json`, every project write (`PLAN.md`, `HISTORY.md`, `JOURNAL.md`, lock files, rotation archives) lands under `.sandbox/projects/`, and every global space (files, note sidecars, histories and `spaces_order`) is confined to `.sandbox/config/spaces/` plus `.sandbox/config/state.json`. The host registry and host spaces are never opened, read or written — the test suite verifies they stay byte-identical (content and mtime) across full dev sessions. `sandbox setup` writes only inside `.sandbox/` by construction, and `sandbox clean` removes only `.sandbox/` itself.

The sandbox infrastructure is the fastest way to exercise `ck` by hand — every command below runs against the mock environment, and your real registry (`~/.config/ck/`) and projects stay untouched. Use it before submitting changes to reproduce dashboard layouts, registry flows, and edge cases (missing projects, task-ID gaps, history rotation) in seconds.

Isolated commands use the explicit form `CK_SANDBOX=1 ./ck-dev <command>`: the env var is what activates write interception, so it also works with any other entrypoint (`./ck`, an installed `ck`) and inside scripts/CI, while `./ck-dev` remains the convenient wrapper for interactive use.

```bash
# 1. Build the disposable mock environment (.sandbox/)
./ck-dev sandbox setup

# 2. Global view — registered + missing projects at a glance
CK_SANDBOX=1 ./ck-dev dashboard
# | alpha                      | [3] [>] Active focus task | 2/6 (33.3%) | 1h ago |
# | [MISSING] orphaned-deleted | n/a                       | missing     | 12d ago |

# 3. Work inside a fixture project — commands edit fixtures IN PLACE
#    (they already live in .sandbox/, so no further redirection happens)
cd .sandbox/projects/alpha
CK_SANDBOX=1 ../../ck-dev st        # progress + WORK CONTEXT triad
CK_SANDBOX=1 ../../ck-dev done 4    # complete a pending task
CK_SANDBOX=1 ../../ck-dev start 6   # move the focus marker
CK_SANDBOX=1 ../../ck-dev add "fresh idea from manual testing"
cd ../../..

# 4. Registry flows — mutate the MOCK registry only
CK_SANDBOX=1 ./ck-dev prune                     # drops orphaned-deleted
CK_SANDBOX=1 ./ck-dev register --path .sandbox/projects/beta
CK_SANDBOX=1 ./ck-dev dashboard                   # beta now on the dashboard

# 5. Non-ck behavior — gamma has no .ck/ (empty status, no crash)
cd .sandbox/projects/gamma
CK_SANDBOX=1 ../../ck-dev st
cd ../../..

# 6. Reset the workspace — .sandbox/ is gone, fixtures rebuildable anytime
./ck-dev sandbox clean
```

What each fixture is for:

| Fixture | State | Manual-test targets |
| --- | --- | --- |
| `alpha` | registered, active | dashboards, focus triad, title-numbering gap (`5` is missing), bulk `history.log` (120 entries), archive inspection, rotation limit boundary |
| `beta` | initialized, **not** registered | `ck register` without `--register`, standalone registration |
| `gamma` | plain directory, no `.ck/` | CLI behavior in non-ck environments |
| `orphaned-deleted` | registry-only, no folder | `[MISSING]` tags, `ck prune` |

Hard guarantees while testing: setup/clean write only inside `.sandbox/`; dev-mode writes (including lock files and rotation archives) never leave the sandbox; `ck-dev save` skips the Git-commit phase; `ck-dev update` refuses remote fetches. When in doubt, verify with `CK_DEBUG=1` — every interception is traced to `stderr` and `.sandbox/dev.log`.

### Debug Logging (`CK_DEBUG=1` / `-v` / `--verbose`)

Dev-mode write interception can be traced:

```bash
CK_DEBUG=1 ./ck-dev add "traced"    # or: ./ck-dev -v add "traced"
# stderr:
# [DEBUG] Intercepted write -> .sandbox/projects/myproj-<hash>/.ck/PLAN.md (real path untouched: ...)
```

Logs go **exclusively** to `stderr` and `.sandbox/dev.log` — `stdout` stays completely clean so pipes, terminal UI, and scripts are never polluted. With debugging off, interception is fully silent.

---

## 🗺 Roadmap

### Active / Pending Features
- [x] Write additional prompt.md templates for different AI roles (`templates/prompts/`: architect / reviewer / maintainer)
- [ ] Context export/injection into external AI tools

### Ideas & Discussion (Backlog v0.5+)
- [x] `ck diff`: show context/plan changes since the last save → shipped in v0.14.5 (`ck diff [--stat]`)
- [x] `ck undo`: safely undo the last `ck save` and revert the commit (v0.14.6: journal-aware, pushed-HEAD guard)
- [x] AI-summary (`ck suggest` / `ck summarize`): AI-generated commit messages / notes → shipped in v0.14.8 (external `CK_AI_CMD`, `--print-prompt` offline mode)
- [x] Cross-context links (`ck link`): `.ck/links.json` targets between projects and global spaces with reciprocal project links (`v0.15.0`)
- [x] Linked tasks: `ck add --share` mirrors a task into linked targets, `ck done --share` cascades exact-title completions (`v0.15.0`)
- [x] Interactive Plan: manage PLAN.md tasks directly from the CLI / TUI (`ck plan`, v0.16.0)

### Completed
- [x] Task deletion inside global spaces accepts single IDs, ranges (`2-4`) and lists (`1 3 5` / `1,3,5`): every target is resolved and validated before any write, deletion runs highest-ID-first so re-indexing cannot hit the wrong task, notes are archived to `<space>.HISTORY.md`, and prompts/refusals/results name the target IDs, count and space (`project` for the active project) (`v0.14.3`)
- [x] `ck space list` renders ONLY real spaces: the injected active-project row and its project-specific footer are gone, so the table is independent of the cwd; legacy `spaces_order` entries mentioning the `project` sentinel are skipped (never rewritten) and space `move`/`swap`/`reorder`/`rename`/`delete` keep working (`v0.14.2`)
- [x] Task reordering inside spaces and daily/period journals: `ck <space> move|swap|reorder` works for `local` / `remote` / custom spaces and `today` / `week` / `month` / `year`, accepts positional IDs or stable UUIDs, refuses completed `[x]` tasks (exit 1), keeps UUIDs/notes/descriptions bound to their tasks, and re-indexes IDs 1..N (`v0.14.1`)
- [x] Space reorder completion + docs: bash/zsh actions and help usage lines include `move` / `swap` / `reorder`; README (EN+RU) documents space/journal reordering and the refreshed-listing behavior of `reorder` (`v0.14.1`)
- [x] Basic project structure (`.ck/`) initialization
- [x] Object-oriented task parser model (CommonMark + legacy `- []`)
- [x] Three task statuses: `- [ ]`, `- [x]`, `- [>]` (Focus)
- [x] Task management commands: `ck add`, `ck start <ID>`, `ck done <ID|range|list>`
- [x] Task triad display (`ck st`): Past → Current → Future
- [x] Progress calculation (%) and task counters (Total/Done/Left)
- [x] ID gap detector
- [x] Process notes (`ck note <text>`) and the `Unfocused / Paused Context` block
- [x] Global project registry and dashboard (`ck dashboard`, `ck dashboard -v`, `ck prune`)
- [x] Atomic writes and fail-closed file locking (`*.lock`)
- [x] History rotation system: `HISTORY_LIMIT` threshold, `.md.gz` compression (`COMPRESS_ARCHIVES`), FIFO purge (`MAX_BAK_FILES`)
- [x] Cross-archive history viewing: `ck log --all` with transparent decompression
- [x] Isolated dev mode (`ck-dev`), sandbox (`.sandbox/`) and fixtures (`ck dev setup`)
- [x] Interactive history-rotation stress emulator (`ck dev emulate`)
- [x] Install and update utilities (`ck install`, `ck update`, `ck uninstall`)
- [x] Shell Completion for Bash / Zsh: commands, flags, registered projects and spaces (`ck completion bash|zsh`, executable `CK_BIN` fallback)
- [x] Baseline pytest coverage (`cklib/core.py`, `cklib/history.py` and the full CLI/sandbox suite)
- [x] Strict space routing: `ck <name>` addresses only spaces; registered projects and unknown names exit 1 before any lock or write (`v0.9.3`)
- [x] Default `today` space auto-seeded alongside `local` / `remote`, with the default order `project, local, remote, today`; existing state is never rewritten (`v0.9.3`; superseded in `v0.12.0` by the explicit daily journal)
- [x] Dev docs (EN+RU): resolved `ck info` config path in sandbox sessions and the strict-routing rule with its rationale (`v0.9.3`)
- [x] Strict sandbox isolation for global spaces (`.sandbox/config/spaces/`) and `ck save` history-vs-Git wording audit (`v0.9.2`)
- [x] Zsh completion redesign: the menu appears on the FIRST `<TAB>` at every position (flags after `ck st <project>` / `ck st -l`, spaces and projects in `ck <TAB>`), dynamic `ck <space> <TAB>` routing, no prefix-then-menu `-` insertion, and `ck-dev` exports `CK_BIN` (`v0.9.2`)
- [x] pytest isolation: every test runs against a throwaway `CK_CONFIG_DIR`, so the real `~/.config/ck/` (registry, `state.json`, spaces, locks) is never written by the suite (`v0.9.2`)
- [x] Completion docs for the virtual `project` space (offered for `move`/`swap`, never `rename`/`delete`) and the space-only `status` alias; unknown-command errors are one readable line instead of a wrapped choice dump (`v0.9.2`)
- [x] Append-only process notes: `ck note <ID> <text>` stores a timestamped entry per call (never overwrites), `--list` / `--clear`, in-memory migration of legacy string notes, space parity, and full HISTORY archiving in append order (`v0.10.0`)
- [x] Unified note timestamps: `ck note --list`, `ck st` and `ck notes` render `HH:MM UTC` for today and `YYYY-MM-DD HH:MM UTC` for older notes; `HISTORY.md` timestamps every note when a task has two or more, while single-note tasks keep `* Note: <text>` (`v0.10.1`)
- [x] Deprecated `active_task.note`: migrated into the `notes` ledger only when the array is absent (the array wins), never persisted again after the next state write; read-only commands keep `state.json` byte-identical (`v0.10.1`)
- [x] Grouped dpx-style help: `ck -h` / `ck --help` / `ck help` print a banner + USAGE + intent-grouped quick index (TASKS / NOTES / VIEW / SAVE / SPACES / PROJECTS / SHELL / SELF / DEV / SHORTHANDS / OPTIONS) with one global aligned column (`v0.11.0`)
- [x] `ck help <command>` (or `ck <command> --help`) prints the argparse per-command usage; the 0.9.2 unknown-command one-liner and `ck -v` are unchanged (`v0.11.0`)
- [x] Colored `ck -h`: bold cyan group headers, bold green command names and a bold banner; descriptions stay neutral, `NO_COLOR=1` wins, piped output stays plain, and ANSI wrappers never shift alignment (`v0.11.1`)
- [x] Daily journal `today`: explicit `ck today init` / `ck today migrate`, reserved name, lazy local-midnight rollover that deletes completed `[x]` tasks (no `HISTORY.md`) and carries open/focused tasks, dated locale-aware `ck today st` header, and `save` / `log` refusals (`v0.12.0`)
- [x] Daily view simplified: `ck today`, `ck today st`, and `ck today list` are byte-identical flat lists with the dated header, no progress / CURRENT FOCUS / WORK CONTEXT / Skipped / Backlog; non-daily spaces keep the full status view (`v0.12.1`)
- [x] Multiline task descriptions: `ck desc <ID>` show / set (whole-value replace) / `--stdin` / `--clear`, stored INLINE in PLAN.md as indented `> text` lines with byte-exact round-trips (LF/CRLF, either note order), surfaced in `ck st` / `ck list` / `ck export --task`, spaces included (`v0.13.5`)
- [x] Task due dates: `--due YYYY-MM-DD` stamps a validated `@due(...)` marker into the line (junk dates stay text), `ck st` highlights overdue tasks, `ck list` suffixes the marker, and `ck notify --check` is the quiet cron check with 0/1/2 exit codes (`v0.13.5`)
- [x] Notify scopes: `ck notify --check --spaces` / `--all` extend the cron check to global spaces (space-prefixed rows, one pass, same 0/1/2 exit codes) (`v0.14.7`)
- [x] Stable task UUIDs as first-class addresses: every task row in `ck list` / `ck st` / `ck notes` ends with `[#a1b2c3d4]`; `ck done` / `ck delete` / `ck start` / `ck focus` / `ck note` / `ck desc` (and space-routed variants) accept UUIDs, ranges, lists and mixed specs; legacy tasks without a UUID render without the suffix (`v0.14.0`)
- [x] `ck delete` accepts full specs with ONE confirmation and deletes highest-ID-first, closing the sequential-shift bug class (`v0.14.0`)
- [x] TTY-only context banner for `ck list`: `[i] project: <name> — <path> (<N> open)` on a terminal, byte-identical piped output, no banner in discovery/unknown-project branches (`v0.14.0`)
- [x] No-context `ck list` fallback lists up to 10 registered projects (then `ck dashboard`), each addressable via `ck list <project_name>` from any directory (`v0.14.0`)
- [x] `ck done` mirrors exact-title completions into `ROADMAP.md` (`- [ ]` / `- [>]` / `- [~]` → `- [x]`), best-effort and never breaking the `done` result (`v0.14.0`)

---

<a name="русский--rus"></a>

# 🇷🇺 Русский

CLI-мост между вашим разумом, ИИ-агентами и Git.

---

## Оглавление
- 🧊 Концепция
- ✨ Возможности
- 📋 Требования
- 📦 Установка
- 📂 Структура проекта
- 🛠 Команды
- Сценарий работы ck save
- AI Workflow (русская версия)
- 🔧 Механика работы
- 🧪 Разработка и изолированная песочница
- 🗺 Roadmap

---

## 🧊 Концепция
Context Keeper (ck) служит мостом между вашим разумом, ИИ-агентами и Git.

---

## ✨ Возможности
- Хранение в тексте
- Интеграция с Git (только локальные коммиты, без push)
- Авто-архивация: ротация HISTORY.md по лимиту HISTORY_LIMIT со сжатыми `.md.gz`-архивами (COMPRESS_ARCHIVES) и FIFO-очисткой по MAX_BAK_FILES
- Процессные заметки: `ck note <ID> <text>` добавляет заметку с меткой времени к задаче (не перезаписывает предыдущую) — хранится прямо в PLAN.md под задачей, видна в `ck st`, уходит в HISTORY.md вместе с задачей по `ck done` и сохраняется при парковке `[~]`; `--list` показывает заметки одной задачи, `--clear` удаляет их
- Описания задач: `ck desc <ID> [text]` добавляет многострочное описание к задаче — хранится прямо в PLAN.md строками `> text` под задачей, показывается в `ck st` / `ck list` / `ck export --task`, заменяется целиком при каждой установке (`--stdin` — многострочно, `--clear` — удалить)
- Дедлайны и уведомления: `ck add <text> --due YYYY-MM-DD` записывает срок в строку задачи; `ck st` подсвечивает просроченные (`[!] OVERDUE <дата>`), а `ck notify --check` — тихая проверка для cron (строка на каждую задачу «к сроку», exit 0 — чисто / 1 — есть дедлайны)
- Парсинг `- [ ]` / `- [>]` / `[~]` / `- [x]` (устаревший `- []` нормализуется): PLAN.md хранит только активные задачи, завершённые переходят в `.ck/HISTORY.md`; каждая задача несёт стабильную ссылку `<!-- id: uuid -->`
- Стабильные адреса задач: `ck list` / `ck st` / `ck notes` добавляют к каждой задаче UUID-суффикс `[#a1b2c3d4]`; `ck done` / `ck delete` / `ck start` / `ck focus` / `ck note` / `ck desc` принимают этот UUID везде, где работает позиционный ID, включая смешанные спеки (`a1b2c3d4,3-4`), диапазоны (`2-4`) и списки (`1,3,5`); legacy-задачи без UUID выводятся без суффикса
- Контекстный `ck list`: на терминале вывод начинается с `[i] project: <name> — <path> (<N> open)`, а при пайпе/редиректе остаётся байт-в-байт прежним; вне проекта команда показывает до 10 зарегистрированных проектов (дальше — указатель на `ck dashboard`), и каждый адресуется как `ck list <project_name>` из любого каталога
- Зеркалирование в ROADMAP: `ck done` переключает совпадающую строку `- [ ]` / `- [>]` / `- [~]` в `ROADMAP.md` на `- [x]` — только при точном совпадении заголовка, best-effort (отсутствие файла или ошибка I/O не ломают `done`)
- Связанные контексты: `ck link add <space|project>` хранит цели в `.ck/links.json` (связи проектов двусторонние); `ck add --share` дублирует новую задачу во все связанные цели, а `ck done --share` каскадно завершает копии с точным заголовком — одно действие доходит до связанного хостинг-пространства / соседнего проекта
- Интерактивная сессия плана: `ck plan` показывает активный план и выполняет add / start / focus / done / note из одного промпта, перерисовывая список после каждой мутации; ошибки не выбрасывают из сессии, EOF/Ctrl-C завершают её чисто, а приглашение печатается только на TTY
- Поддержка AI
- AI-черновики: `ck summarize` передаёт контекст внешней AI-команде (`CK_AI_CMD`, промпт в STDIN / ответ в STDOUT) и просит короткий статус проекта; `ck suggest` готовит сообщение в стиле Conventional Commits, а `ck suggest --note` — процессную заметку для активной задачи; `--print-prompt` печатает точный промпт без вызова модели, а ck не хранит никаких ключей
- Глобальный реестр проектов и панель мониторинга
- Fail-closed блокировка файлов, атомарная запись
- Дев-режим с песочницей: `ck-dev` выполняет команды в режиме «только чтение» реальных данных, все записи уходят в git-ignored `.sandbox/` (`ck-clean` очищает её); глобальные пространства строго изолированы в `.sandbox/config/spaces/`; `ck-dev sandbox setup` строит одноразовое окружение-макет с объёмными тестовыми данными, `ck dev emulate` — интерактивный стресс-эмулятор ротации истории (3 цикла, `.md.gz`-архивы, FIFO-очистка) внутри `.sandbox/projects/sandbox_stress`
- Автодополнение shell: `ck completion bash|zsh` для команд, флагов, зарегистрированных проектов и глобальных пространств (Zsh показывает меню на ПЕРВОМ `<TAB>` в каждой позиции, закрепляет `ck<TAB>` за `ck`, без filename-fallback, и учитывает исполняемый `CK_BIN`)

---

## 📋 Требования
- Python 3.8+
- Git (опционально — ck save корректно пропустит коммит без него)
- fzf, jq (опционально)

---

## 📦 Установка

### Установка одной командой (рекомендуется)
```bash
curl -sSL https://raw.githubusercontent.com/vinyardrip/context-keeper/main/install.sh | bash
```
Скачивает исходники ветки `main` **потоком** прямо в `~/.local/share/context-keeper` (без временного `.tar.gz` и без `.git`) и создаёт симлинк `~/.local/bin/ck` на лаунчер. Sudo не требуется. Если `~/.local/bin` отсутствует в `$PATH`, скрипт выведет точную команду для его добавления (bash / zsh / `fish_add_path`). Повторный запуск обновляет код на месте и сохраняет пользовательские данные (`.ck/`).

### Ручная установка (для разработки)
```bash
git clone https://github.com/vinyardrip/context-keeper.git
cd context-keeper
chmod +x ck
./ck install
```

---

## 📂 Структура проекта
```bash
.ck/
├── version                # маркер схемы — запись отклоняется для проектов до 0.13
├── meta.json              # метаданные проекта
├── links.json             # цели связей `ck link`
├── AGENTS.md              # инструкции для ИИ-агентов
├── PLAN.md                # только активные задачи ([ ] / [>] / [~], инлайновые * Note)
├── HISTORY.md             # реестр завершённых: - [x] <ts>: <title> <!-- id: uuid -->
├── JOURNAL.md             # чекпоинты ck save
├── prompt.md
├── README.md
├── .gitignore
├── HISTORY_*.md.gz      # сжатые архивы ротации (по умолчанию)
└── HISTORY_*.md.bak     # устаревшие несжатые архивы
```

---

## 🛠 Команды
(полный список аналогичен английской версии выше)

> **Краткая справка:** запустите `ck -h` — сгруппированная помощь
> (те же команды, что в таблице выше, сокращённые и сгруппированные по
> смыслу). `ck help <команда>` (или `ck <команда> --help`) — детали
> по конкретной команде.

> **Изоляция путей в dev-режиме.** Пока активна песочница (`ck-dev` /
> `CK_SANDBOX=1` / `CK_DEV=1` / cwd внутри `.sandbox/`), все пути
> `~/.config/ck/spaces/...` и порядок пространств в
> `~/.config/ck/state.json` заменяются на `.sandbox/config/spaces/...` и
> `.sandbox/config/state.json`. Пространства хоста не читаются, не
> обнаруживаются и не изменяются; песочница начинает с собственными
> пустыми шаблонами `local` / `remote` (ежедневный журнал `today`
> инициализируется в песочнице явно).

**`ck <name>` routes only to spaces.** Зарегистрированный проект никогда не
становится динамическим пространством, даже если имя совпадает. Команда
`ck <project-name> <command>` печатает `[err] '<name>' is a registered
project, not a space.` и завершается с кодом 1 — без `.lock`, без `[ok]` и без
молчаливой потери задачи. Чтобы работать с проектом из другого каталога,
перейдите в него (`cd`) или используйте `ck list <name>` для просмотра только
на чтение.

**Why strict, not magical.** Файловый менеджер или TUI с боковой панелью
проектов (например, терминальный воркспейс с деревом проектов слева) уже даёт
переключение проекта одним нажатием. Молчаливое разрешение `ck <name>` в проект
дублировало бы это вторым, невидимым правилом — и ломалось бы в момент, когда
реальное пространство и проект получают одинаковое имя. Строгая маршрутизация
сохраняет `<name>` предсказуемым: это всегда пространство, никогда проект.

### Ежедневный журнал и периодические журналы (`today`, `week`, `month`, `year`)

**Ежедневный журнал — `today`.** `today` — зарезервированное ежедневное
пространство. Оно не создаётся автоматически; инициализируйте его явно:

```bash
ck today init
```

**Вывод.** `ck today`, `ck today st` и `ck today list` для ежедневных
пространств выводят байт-в-байт одно и то же: плоский список задач с
датированным заголовком (`## Current Sprint (2026-11-04, Среда)`; день недели
зависит от локали). Здесь нет прогресс-бара, `CURRENT FOCUS`, `WORK CONTEXT`,
блока Skipped / Backlog — ежедневный журнал это просто список. Заметки
показываются под соответствующими задачами. Остальные пространства (`todo`,
`local`, `remote`, кастомные) сохраняют полный статус для `st`.
Дата хранится только в `~/.config/ck/state.json` в поле `today_date`; сам
Markdown-файл сохраняет обычный заголовок `## Current Sprint`.

| КОМАНДА | ОПИСАНИЕ |
|--------|------------|
| ck today init | Создать журнал: `spaces/today.md` из пустого шаблона, `today_date` в `state.json`, `today` в конце `spaces_order`. Идемпотентно (`[ok] Already initialized for YYYY-MM-DD.`); при старом `today.md` отказывает с подсказкой о миграции |
| ck today migrate [--name \<new\>] | Переименовать старое обычное пространство `today` (по умолчанию в `todo`) вместе с sidecar заметок и HISTORY-архивом; затем выполнить `ck today init` |

**Переход через полночь.** При запуске первой команды `ck today *` нового
локального дня журнал перекатывается: завершённые (`[x]`) задачи
**удаляются** (для `today` нет `HISTORY.md`), а открытые (`[ ]`) и
сфокусированные (`[>]`) остаются на месте без смены ID. Заметки удалённых
задач отбрасываются; заметки выживших задач следуют за переиндексацией.
Граница дня — локальная полночь (`datetime.now().date()`). Перекат ленивый:
он происходит при первой команде `ck today` в этот день, а не ровно в 00:00.
Если `today.md` удалили вручную, а `today_date` остался, следующая команда
пересоздаст файл пустым и сначала предупредит об этом.

**Миграция из версий до 0.12.0.** Если обычное пространство `today`
существовало до 0.12.0, `ck today init` откажется. Выполните
`ck today migrate` (переименует в `todo`; `--name <new>` задаёт другое имя),
а затем `ck today init`. Для старого файла также работает
`ck space rename today <new>`.

**Ограничения.** `ck today save` и `ck today log` запрещены (у ежедневного
журнала нет истории). Остальные команды задач и пространств работают как
обычно (`add`, `list`, `st`, `done`, `delete`, `move`, `swap`, `reorder`,
`note`, `notes`, `edit`, `dashboard`). Активный журнал `today` нельзя
переименовать; для полного удаления используйте `ck space delete today`
(это также очищает `today_date`).

**Периодические журналы — `week` / `month` / `year` (v0.13.4).** Тот же
жизненный цикл, растянутый на более длинные периоды: каждый —
зарезервированный член `DAILY_SPACES` с явной инициализацией и ленивым
перекатом.

```bash
ck week init      # → spaces/week.md + week_date = 2026-W47
ck month init     # → spaces/month.md + month_date = 2026-11
ck year init      # → spaces/year.md  + year_date  = 2026
```

- **Заголовки.** `week` — ISO-штамп `## Current Sprint (2026-W47)`;
  `month` добавляет название месяца по локали — `(2026-11, Ноябрь)`;
  `year` — голый штамп `(2026)`. `today` сохраняет день недели по локали.
- **Перекат.** `week` сбрасывается при смене ISO-недели (используется
  ISO-ГОД недели, поэтому неделя через Новый год сохраняет одну
  идентичность: 1 января 2027 — это `2026-W53`); `month` — при смене
  календарного месяца; `year` — в Новый год. Семантика та же, что и в
  полночном перекате: завершённые строки удаляются (без HISTORY),
  открытые/сфокусированные задачи переносятся с переиндексацией ID,
  заметки перемапливаются, отсутствующий файл пересоздаётся с
  предупреждением.
- **Зарезервированные имена.** `ck space create week` отклоняется
  (`'week' is reserved. Run \`ck week init\`.`); АКТИВНЫЙ периодический
  журнал нельзя переименовать (state-ключ `<name>_date` осиротел бы) —
  `ck space delete week -f` удаляет его и очищает ключ. `migrate` —
  легаси-глагол только для `today`.

### Инициализация и регистрация

`ck init` по умолчанию работает строго локально: создаёт структуру `.ck/` и
обновляет `.gitignore` проекта, но не создаёт и не изменяет
`~/.config/ck/projects.json`.

Флаг `ck init --register` выполняет локальную инициализацию и одновременно
добавляет проект в глобальный реестр. Уже инициализированный проект можно в
любой момент добавить отдельно командой `ck register` (при необходимости с
флагами `--path PATH` и/или `-n NAME`).

### Гигиена глобального реестра

Команда `ck dashboard` не скрывает зарегистрированные проекты,
если их каталоги были удалены или перемещены. Такие записи помечаются тегом
`[MISSING]`, а в конце вывода появляется подсказка:

```text
[i] Found X missing project(s). Run 'ck prune' to cleanup.
```

Команда `ck prune` удаляет осиротевшие записи из
`~/.config/ck/projects.json`, печатает каждый удалённый путь и итоговое число
очищенных проектов.

### `ck list` вне проекта

На терминале `ck list` внутри проекта начинается с одной приглушённой строки
контекста, чтобы было видно, к какому плану относятся задачи:

```text
$ ck list
[i] project: alpha — /home/me/work/alpha (1 open)
## Current Sprint
[ ] 1. ship the migration [#a1b2c3d4]
[>] 2. write the release notes [#b2c3d4e5]
```

Баннер выводится **только на TTY**: при пайпе или редиректе он не печатается,
и список остаётся байт-в-байт прежним для `grep`, `cut` и скриптов. Ветки
discovery и unknown-project баннер не печатают.

`ck list` никогда не угадывает. Запущенная вне любого проекта, команда **не**
подставляет молча последний активный проект из глобального реестра — вместо
этого она показывает, что нашла:

```text
$ cd ~/work            # внутри зарегистрированы проекты alpha и beta
$ ck list
[!] Current directory is not a context-keeper project.

Available nested projects:
  - alpha
  - beta

To view tasks, navigate to a project directory or run: ck list <project_name>
```

Когда вложенный проект ровно один, выбирать не нужно — его задачи выводятся
с явным указанием проекта в заголовке секции:

```text
$ ck list
## Current Sprint (alpha)
[ ] 1. ship the migration
[>] 2. write the release notes
```

`ck list <project_name>` явно указывает зарегистрированный проект и работает из
любого каталога; неизвестное имя — это ошибка (код выхода 1), а не пустой вывод:

```text
$ ck list nope
ERROR: Project 'nope' not found.
```

Если в реестре нет ни одной записи, вложенной в текущий каталог, `ck list`
дополнительно **сканирует файловую систему** (дочерние и вложенные каталоги,
глубина ≤ 2) и находит папки, где физически лежит `PLAN.md`. Найденные
незарегистрированные проекты показываются в списке **и** доступны по имени, так
что подсказка всегда остаётся рабочей. Скрытые каталоги, деревья зависимостей
(`node_modules`, `venv`, …) и симлинки пропускаются.

Если в текущем каталоге нет вложенного проекта, но **глобальный реестр** знает
другие проекты, уведомление больше не заканчивается тупиком
«(none registered here)» — оно перечисляет их под `Registered projects:` (до 10
имён, дальше — указатель на `ck dashboard`). Каждое имя оттуда адресуемо из
любого каталога:

```text
$ ck list
[!] Current directory is not a context-keeper project.

Available nested projects:
  (none registered here)

Registered projects:
  - alpha
  - beta

To view tasks, navigate to a project directory or run: ck list <project_name>

$ ck list alpha          # работает из любого каталога
```

### `ck st` вне проекта

`ck st` следует тем же правилам обнаружения — молча подставлять последний
активный проект реестра команда тоже не будет:

- ровно **один** проект во вложенных каталогах текущего — выводится его статус
  с аннотацией `<- <путь>`, чтобы было видно, какой проект выбран;
- **несколько** вложенных проектов — то же уведомление со списком всех вариантов
  и подсказкой `ck st <project_name>` / `ck list <project_name>`;
- **ноль** — стандартный фолбэк на глобальный реестр (самый недавно активный
  зарегистрированный проект) либо явное состояние `No active project found`:
  чистый выход, без трейсбэков.

`ck st <project_name>` явно указывает проект из любого каталога — по тем же
правилам, что и `ck list <project_name>` (имя реестра → имя каталога → скан);
неизвестное имя — код выхода 1 и `ERROR: Project '<name>' not found.` Флаги вида
применяются к **именованному** проекту: `ck st alpha -l` выводит задачи alpha,
`ck st alpha --all` — её статус и полный `PLAN.md`. `ck st -g` — это кросс-проектный
дашборд, поэтому имя проекта он не принимает (сочетание — usage-ошибка).

`ck st --all` печатает PLAN.md только того проекта, чей статус показан выше, —
при нескольких кандидатах план не выбирается молча.

### Автодополнение shell

`ck completion bash` / `ck completion zsh` печатают скрипт автодополнения в
STDOUT — на диск ничего не пишется, поэтому его можно подключить на сессию
или добавить в конфиг shell:

```bash
# Bash (~/.bashrc)
eval "$(ck completion bash)"

# Zsh (~/.zshrc, после `autoload -Uz compinit && compinit`)
eval "$(ck completion zsh)"
```

Скрипты дополняют команды и **зарегистрированные проекты** из
`~/.config/ck/projects.json`; в Zsh дополнительно дополняются все
**глобальные пространства** из сохранённого `spaces_order`. Таблица ниже
показывает, что предлагает **первый `<TAB>`** в Zsh — без шага «сначала
префикс, меню потом» и без подстановки одиночного `-` перед флагами.

| Ввод | Первый `<TAB>` показывает |
| --- | --- |
| `ck <TAB>` | все команды **+ все пространства** (с описаниями) + зарегистрированные проекты |
| `ck st <TAB>` | зарегистрированные проекты |
| `ck st <project> <TAB>` | `--all`, `--edit`, `--global`, `--list` |
| `ck st -<TAB>` | тот же список флагов |
| `ck st -l <TAB>` | `--all`, `--edit`, `--global` (`--list` скрыт) |
| `ck list <TAB>` | зарегистрированные проекты |
| `ck <space> <TAB>` | `add`, `list`, `st`, `status`, `done`, `focus`, `start`, `note`, `notes`, `edit`, `dashboard` |
| `ck space <TAB>` | `list`, `create`, `rename`, `move`, `swap`, `reorder`, `delete` |
| `ck space move <TAB>` | существующие пространства, включая `project` |
| `ck space swap <TAB>` | существующие пространства, включая `project`; второй операнд исключает первый |
| `ck space rename <TAB>` | существующие пространства без `project` |
| `ck space delete <TAB>` | существующие пространства без защищённых `project`, `local`, `remote` |
| `ck local <TAB>` | те же действия пространства (`ck remote` и любое кастомное пространство тоже) |
| `ck completion <TAB>` | `bash`, `zsh` |
| `ck register <TAB>` | `--name`, `--path` + зарегистрированные проекты |
| `ck<TAB>` | только `ck` — никогда `ck-clean`, `ck-dev`, `cklib`, `cksum` |
| `zzz<TAB>`, `<TAB>` в пустой строке, `git <TAB>` | обычное дополнение команд / git (не перехватывается) |
| `ck foo <TAB>` | ничего — без filename-fallback |

В `ck st` проект — **единственный позиционный аргумент**: пока его нет,
предлагаются проекты, а `ck st <project> <TAB>` и `ck st -l <TAB>` предлагают
только ещё не использованные флаги. `ck <space> <TAB>` маршрутизируется
динамически: `local`, `remote` и любое кастомное пространство используют один
набор действий, поэтому пространство, созданное через `ck space create`,
дополняется сразу.

Порядок пространств берётся из **сохранённого `spaces_order`** в
`~/.config/ck/state.json`, поэтому подсказки совпадают с `ck space list`.
Виртуальная строка `project` показывается для `move` / `swap`, но скрыта для
`rename` / `delete`; `delete` также скрывает защищённые built-ins
(`local` / `remote`). Отсутствующий, пустой или нечитаемый state-файл или
реестр деградирует до обычного дополнения команд — без traceback и шума в
приглашении.

**Виртуальное пространство `project`.** `project` — не файл пространства, а
текущий проект по каталогу. Автодополнение предлагает его только там, где он
является допустимой целью: `ck <TAB>` и `ck space move` / `ck space swap` —
чтобы его можно было поставить в глобальном порядке как любую другую запись.
Он намеренно отсутствует в `ck space rename` и `ck space delete`
(виртуальную строку нельзя переименовать или удалить) и в
`ck space create` (там задаётся новое имя); `ck space reorder` не принимает
аргументов. Поскольку `project` — это sentinel, а не файл, `ck project …`
маршрутизируется в несуществующее пространство и падает, а не переключает
проект; адресуйте проект по имени из любого каталога (`ck list <project>`,
`ck st <project>`).

**`status` — алиас только для пространств.** `ck <space> status` — синоним
`ck <space> st`, а `ck <space> start` — синоним `ck <space> focus`.
Верхнеуровневого `ck status` нет — используйте `ck st`. Верхнеуровневый
`ck start <ID>` фокусирует задачу активного проекта — ровно то же, что
`<space> start` делает внутри своего пространства.

Оба скрипта разрешают helper на каждое нажатие TAB через `_ck_bin`:
исполняемый `CK_BIN` имеет приоритет (сессия `ck-dev` экспортирует локальный
launcher), иначе используется `ck` из `PATH`. Устаревший `CK_BIN` от
удалённого checkout поэтому деградирует до установленного бинарника, а не
ломает автодополнение: `mise` или переэкспортированный `PATH` не подменят
бинарник. После `ck update` re-source строку (или откройте новый shell),
чтобы подхватить свежий скрипт.

---

## Перестановка задач

Команды перестановки меняют порядок **только незавершённых** задач — `[ ]` и
`[>]`. Заголовки, проза, секция `## Completed`, статусы и заголовки задач не
изменяются; маркер фокуса перемещается вместе со своей задачей.

```text
$ ck list
## Current Sprint
[ ] 1. write the migration
[ ] 2. review the PR
[>] 3. ship the release

$ ck move 3 1
[ok] Moved task #3 -> position 1

$ ck move 1 bottom
[ok] Moved task #1 -> position 3

$ ck swap 1 2
[ok] Swapped task #1 <-> task #2

$ ck reorder 2 1
[ok] Reordered active tasks: 2, 1
     New order:
       1. write the migration
       2. review the PR
       3. ship the release

## Current Sprint
[ ] 1. write the migration
[ ] 2. review the PR
[>] 3. ship the release
```

Идентификаторы задач **позиционные** (нумеруются 1..N в порядке документа), поэтому
после перестановки номер рядом с задачей меняется. Команда `ck move 1 bottom`
переносит задачу на последнюю активную позицию.

Подтверждение `ck reorder` намеренно многострочное: первая строка перечисляет
применённые ID, отступленный блок под ней — порядок, который теперь записан в
`PLAN.md`. ID позиционные, поэтому после перестановки они перенумеровываются,
и в сводке показываются ID **после** применения команды. Так как файл только что
изменился, `ck reorder` сразу же отрисовывает представление спринта (то же самое,
что выводит `ck list` для этого проекта) — второй командой запускать ничего не
нужно. Одиночные `ck move` и `ck swap` оставляют однострочное подтверждение и
спринт автоматически **не** показывают.

### Завершённые задачи переставлять нельзя

Задача `[x]` — это история, и её позиция является частью этой истории. Попытка
трогать такую задачу прерывает **всю** операцию: файл остаётся побайтово
неизменным, команда не может примениться наполовину.

```text
$ ck move 4 1
[err] Cannot move completed task #4. Only pending/active tasks can be reordered.

$ echo $?
1
```

Коды выхода: `0` успех · `1` попытка переставить завершённую задачу · `2` ошибка
использования (неизвестный ID, позиция вне диапазона, нечисловой ID, недостаточно
аргументов).

### Перестановка внутри пространств и журналов

Те же три команды работают внутри любого пространства и журнала — `ck local`,
`ck remote`, кастомных пространств и ежедневных/периодических журналов
`today`, `week`, `month`, `year`:

```text
$ ck local move 3 1
[ok] Moved task #3 -> position 1

$ ck today swap 1 2
[ok] Swapped task #1 <-> task #2

$ ck week reorder 2 1
[ok] Reordered active tasks: 2, 1
     New order:
       1. write the migration
       2. review the PR
```

Семантика идентична проектным командам: перемещаются только активные задачи,
завершённые (`[x]`) отклоняются с кодом 1, позиционные ID перенумеровываются,
а стабильные UUID, инлайновые заметки и описания следуют за своей задачей.
`reorder` после сводки перерисовывает обновлённый список пространства;
`move` и `swap` оставляют однострочное подтверждение. В ежедневном журнале
сначала выполняется ленивый перекат — как и для любой другой команды
`ck today *`.

---

## Стабильные ID задач (UUID-адресация)

Каждая задача несёт 8-символьный base36 UUID в скрытом комментарии
`<!-- id: a1b2c3d4 -->`, который записывается один раз (`ck add` или
`ck migrate`) и никогда не перегенерируется при реиндексации, перестановках
и удалениях. `ck list`, `ck st` и `ck notes` показывают его как
копипаст-безопасный суффикс:

```text
$ ck list
## Current Sprint
[ ] 1. ship the migration [#a1b2c3d4]
[>] 2. write the release notes [#b2c3d4e5]
```

Все ID-команды принимают UUID везде, где работает позиционный номер:
`ck done`, `ck delete`, `ck start`, `ck focus`, `ck note`, `ck desc`, а также
space-routed варианты `focus` / `start` / `note`. Спеки могут смешивать UUID
с номерами, диапазонами и списками:

```bash
ck done a1b2c3d4          # один стабильный адрес
ck done a1b2c3d4,3-4      # UUID + диапазон в одной спеке
ck delete 2-4             # диапазон
ck delete 1,3,5           # список
ck delete a1b2c3d4,2-3    # смешанная спека; ОДНО подтверждение, удаление с конца
```

Позиционные ID продолжают работать и остаются тем, что `ck list` печатает для
навигации; UUID — это ручка, которая переживает следующую мутацию.
Legacy-задачи без UUID выводятся **без** суффикса и работают через
позиционные ID.

---

## Зеркалирование в ROADMAP (`ck done`)

Если проект ведёт ручной чек-лист `ROADMAP.md`, `ck done` синхронизирует его:
строка `- [ ]` / `- [>]` / `- [~]`, чей заголовок **точно** совпадает с
завершённой задачей, переключается в `- [x]`.

```text
ROADMAP.md до                 после `ck done` задачи "Ship the release"
- [ ] Ship the release    →   - [x] Ship the release
- [ ] Ship the release candidate   (не трогается — другой заголовок)
- [>] Polish the UI                (не трогается — не завершена)
```

Зеркалирование намеренно консервативное и **best-effort**: только точное
совпадение заголовка (строки с аннотацией `(v0.13.5)` не переписываются),
отсутствие `ROADMAP.md` — no-op, а ошибки I/O или кодировки проглатываются и
никогда не ломают результат и код выхода `done`.

---

## Сценарий работы ck save
`ck save` фиксирует **чекпоинт** и **не завершает** активную задачу.
Завершение остаётся отдельным явным действием `ck done <ID>` (оно переводит
задачу — вместе с заметками — в HISTORY.md).

1. Показать активную задачу и явно сообщить, что она остаётся открытой.
2. **Шаг 1 — локальный журнал (без Git):** ввести опциональный текст
   заметки (inline или в редакторе), затем короткое резюме; датированная
   запись добавляется в `.ck/JOURNAL.md`.
3. **Шаг 2 — опциональный локальный Git-коммит:** выбрать сообщение
   коммита и подтвердить. Индексируются только артефакты Context Keeper;
   `ck` никогда не выполняет push. Если Git недоступен или вы отказались,
   запись журнала остаётся сохранённой.
4. Авто-архивация JOURNAL.md при превышении лимита (бесшовная ротация,
   оригинал сохраняется как сжатый `.md.gz`-архив).

---

## AI Workflow (русская версия)

`ck export` собирает всё, что ИИ-ассистенту нужно знать о текущем
проекте, в ОДИН чистый Markdown-документ на STDOUT — вставьте его
прямо в чат с ИИ (opencode, Claude, …), в issue или в заметку для
передачи контекста.

```bash
ck export
```

Секции вывода (фиксированный порядок, чистый текст — без ANSI-кодов):

1. `# CK Context Export: <проект>` — заголовок со штампом времени;
2. `## Plan (PLAN.md)` — текущий план как есть: открытые / сфокусированные /
   приостановленные задачи, инлайновые заметки, стабильные ссылки
   `<!-- id: ... -->`;
3. `## History (HISTORY.md)` — журнал завершённых задач;
4. `### Recent Commits` — `git log -n 5 --oneline` корня проекта
   (вежливая пометка, если каталог не git-репозиторий).

```bash
ck export > context.md        # сохранить на потом / приложить файлом
```

### Фокус на одной задаче

```bash
ck export --task 7
```

Печатает ТОЛЬКО задачу №7: статус, строку и процессные заметки. ID
сначала ищется в PLAN.md (нумерация та же, что печатает `ck list`);
если в плане такого ID нет — позиционно в HISTORY.md (1 = самая
старая завершённая запись). Неизвестный ID — exit 1.

### Последние логи ошибок

```bash
ck export --with-errors
```

Добавляет секцию `## Recent Errors`: хвосты самых свежих
`*.log` / `*.err`-файлов из `airlock/` и `tests/` в корне проекта
(до 3 файлов, последние 40 строк каждый, от новых к старым, каждый
в текстовом fence-блоке). Если логов нет — секция печатает вежливую
пометку вместо того, чтобы исчезнуть.

Флаги комбинируются: `ck export --task 7 --with-errors`.

### AI-черновики (`ck summarize` / `ck suggest`)

`ck` может передать тот же контекст внешней AI-команде. Он не обращается
к API провайдеров напрямую и не хранит ключи: укажите в `CK_AI_CMD`
любую команду, которая читает промпт из STDIN и пишет ответ в STDOUT.

```bash
export CK_AI_CMD='llm -m gpt-4o-mini'   # или собственный wrapper-скрипт
ck summarize                             # короткий статус проекта
ck suggest                               # черновик Conventional Commits
ck suggest --note                        # черновик заметки для активной задачи
```

`ck summarize` покрывает фокус, прогресс, блокеры и один следующий шаг.
`ck suggest` готовит сообщение коммита по плану, истории, последним коммитам
и сводке рабочего дерева; `--note` сужает контекст до активной задачи и
просит 1-3 фактических предложения. Ответ печатается в STDOUT без изменений
(одинарный окружающий Markdown-fence снимается), поэтому он композится с
обычными инструментами:

```bash
ck suggest | git commit -F -
ck note 3 "$(ck suggest --note)"
```

Черновики — только предложения, они никогда не применяются автоматически:
проверьте ответ перед использованием. Если команда не настроена,
`--print-prompt` напечатает точный промпт и завершится с кодом 0 — его можно
передать любому инструменту или использовать для проверки контекста:

```bash
ck summarize --print-prompt | your-ai-tool
```

`CK_AI_TIMEOUT` переопределяет 120-секундный лимит выполнения команды.
`CK_AI_CMD` разбивается по правилам shell-квотирования, но выполняется
**без shell**, поэтому пайпы, редиректы и `$ПЕРЕМЕННЫЕ` не раскрываются —
оформите их в wrapper-скрипт. Промпт содержит полный контекст плана/истории
(и ограниченный diff рабочего дерева), поэтому настраивайте только команду,
которой доверяете эти данные.

### Промпты ролей (`ck prompt`)

`ck prompt` печатает системный промпт ИИ для текущего проекта, не ходя в
сеть. Без `--role` печатается дефолтный промпт инженера — ровно тот
текст, который `ck init` записывает в `.ck/prompt.md`; с
`--role architect|reviewer|maintainer` печатается один из встроенных
промптов ролей (они же лежат в `templates/prompts/`):

```bash
ck prompt --role reviewer            # напечатать в STDOUT
ck prompt --role reviewer --install  # записать в .ck/prompt.md
```

`--install` идемпотентен и не перезаписывает `.ck/prompt.md`, если тот
отличается от запрошенного текста, — после просмотра текущего файла
повторите с `--force`. Печать работает вне проекта, поэтому текст можно
вставить в системный промпт любого ассистента; `--install` требует проект
(`ck init`). Тексты ролей встроены в пакет и доступны в production-
установке, где каталога `templates/` нет.

---

## Процессные заметки и контекст `[~]` (paused)

**Процессная заметка** (`ck note <ID> <text>`) — лёгкий блокнот, привязанный к
задаче. Каждый вызов **добавляет** новую запись с меткой времени и никогда не
перезаписывает предыдущую. Заметки хранятся ИНЛАЙНОВО в `.ck/PLAN.md`, прямо
под своей задачей (`* Note (2026-11-04 14:32 UTC): text`); пространства —
в sidecar `~/.config/ck/spaces/<name>.json`. Жизненный цикл:

- **Добавление** — `ck note <ID> <text>` добавляет запись к указанной задаче;
  `ck note <text>` сохраняет сокращение для активной задачи (сфокусированная,
  иначе первая открытая). `ck note <ID> --list` печатает заметки задачи с
  метками времени; `ck note <ID> --clear` удаляет их все.
- **Отображение** — `ck st` показывает по одной строке `* Note:` на каждую
  запись под владеющей задачей, а `ck dashboard -v` — по проектам (включая
  зарегистрированные проекты из другого каталога). При двух и более записях
  каждая строка получает маркер `(HH:MM UTC)`, чтобы порядок читался.
- **Завершение** — `ck done <ID>` переводит задачу целиком в `HISTORY.md`:
  все записи перемещаются под строку реестра `- [x]` в порядке добавления,
  по строке `* Note (<ts> UTC)` на каждую. Заметки — это пользовательские
  данные: они переходят в историю и никогда не теряются молча.

**Метки времени заметок.** `ck note <ID> --list`, `ck st` и `ck notes`
единообразно показывают метки времени: `HH:MM UTC` для сегодняшних заметок и
`YYYY-MM-DD HH:MM UTC` для более старых. Каждая инлайновая заметка в
HISTORY.md несёт полную метку `(YYYY-MM-DD HH:MM UTC)`.

**Хранение и миграция.** Начиная с v0.13.0 заметки хранятся инлайново в
`PLAN.md` как отступаемые строки `* Note (<ts> UTC): <text>`, привязанные к
узлу задачи — отдельного `.ck/state.json` больше нет. Проекты до 0.13
(заметки внутри монолита `.ck/state.json`) обновляются командой
`ck migrate --apply`, которая переносит каждую заметку под её задачу
(предварительно бэкапя весь `.ck/`). Команды только для чтения никогда не
перезаписывают план.

**Глобальные пространства и миграция.** Пространства используют тот же
инлайновый формат заметок — их sidecar лежит в
`~/.config/ck/spaces/<name>.json`. Целый парк пространств и проектов
обновляется за один проход:

```bash
ck migrate --spaces --apply   # все пространства из ~/.config/ck/spaces/
ck migrate --all --apply      # пространства + все зарегистрированные проекты
```

`--spaces` переносит каждую завершённую строку `[x]` в
`<name>.HISTORY.md` (запись реестра с датой и UUID, заметки следуют под
ней), проставляет UUID оставшимся задачам, переносит заметки из sidecar
`<name>.json` под задачи и удаляет sidecar — предварительно бэкапя весь
каталог пространств в `~/.config/ck/spaces_backup_0.13.3/`. Ежедневные
пространства (`today.md`) не ведут историю: их завершённые строки
удаляются навсегда, как и при перекате в полночь. `--all` продолжает с
каждым проектом из `~/.config/ck/projects.json` и печатает построчный
итог `[ok]` / `[!]`; проекты, уже находящиеся на v0.13.0, пропускаются,
а сбой одного проекта не прерывает пакет. Обе команды по умолчанию
выполняют пробный прогон — добавьте `--apply`, чтобы записать изменения.

### Переключение фокуса

Фокус переключается командой `ck focus <NEW_ID>`: текущий `[>]` паркуется как
`[~]` (paused), целевая задача становится сфокусированной. Задача, потерявшая
фокус, ведёт себя в зависимости от наличия заметки: с заметкой она остаётся в
PLAN.md с маркером `[~]` и своим блокнотом (блок `[~] Paused` в `ck st`),
без заметки интерактивная сессия сначала предлагает её записать
(`Task #N lost focus. Add a process note? [y/N]`), а при отказе печатает
подсказку `[!] Task #N parked as [~] without a note. Attach one via
`ck note <ID> <text>`.`.

`ck start <ID>` работает только БЕЗ активного фокуса: он фокусирует целевую
задачу (так возобновляется приостановленная `[~]`) и отказывается выполнять
перехват чужого фокуса (код 1): `ERROR: Task #<old> is already focused.
Use: ck focus <ID> to pause it and switch.` `ck start 0` / `ck focus 0`
сбрасывают фокус — задача возвращается в `[ ]`, а не паркуется
(`Task #N lost focus — returned to open (not paused).`). Повторный
`ck focus <ID>` / `ck start <ID>` на уже сфокусированной задаче — чистый
no-op (`Task #<ID> is already focused.`).

---

## Описания задач (`ck desc`)

**Процессная заметка** — append-only блокнот; **описание** — редактируемое
поле задачи: ЧТО это и КАК подступиться. Оно живёт ИНЛАЙНОВО в `PLAN.md`
строками `> text` с отступом прямо под буллетом задачи — чистый текст,
читаемый git-diff, без sidecar-файлов:

```
- [ ] Выпустить релиз <!-- id: a1b2c3d4 -->
  > Резать 0.14.0, когда тесты notify позеленеют
  > Поднять версию в config/pyproject/README одним коммитом
  * Note (2026-11-16 10:00 UTC): ждём CI
```

```text
$ ck desc 2                      # показать (печатает сохранённый текст как есть)
$ ck desc 2 собрать тесты        # установить (заменяет значение целиком)
$ echo "шаг один
шаг два" | ck desc 2 --stdin     # многострочно из STDIN (пустые строки сохраняются)
$ ck desc 2 --clear              # удалить блок
```

Правила:

- **Показ** — `ck desc <ID>` без описания печатает `No description on
  task #<ID>.` и завершается с кодом 0;
- **Установка** — значение заменяется ЦЕЛИКОМ при каждом вызове
  (в отличие от append-only заметок); слова объединяются одинарными
  пробелами;
- **Очистка** — `--clear` нельзя совместить с текстовым значением (код 2);
- **Отображение** — `ck st` показывает описание в блоке CURRENT FOCUS,
  `ck list` и `ck export --task` рендерят строки `> text` под задачей;
  план без описаний сохраняет побайтово идентичный вывод;
- **Владение** — к задаче прикрепляются только строки `>` с отступом
  непосредственно под её буллетом (или её блоком заметки/описания).
  Цитаты в нулевой колонке и строки `>` после постороннего прозе-текста
  остаются ничейным текстом — рукописный Markdown сохраняет смысл;
- **Round-trip** — описания проходят каждый цикл parse/render побайтово
  точно, включая CRLF-файлы и любой порядок заметки/описания.

---

## <a name="дедлайны--уведомления-due-notify-check"></a>Дедлайны и уведомления (`--due`, `ck notify --check`)

Задача может нести **срок**: строгую календарную дату, записанную прямо
В СТРОКУ задачи завершающим маркером `@due(YYYY-MM-DD)`. AST хранит
чистый заголовок и дату; маркер выводится перед комментарием
`<!-- id: ... -->`, поэтому планы проходят цикл parse/render побайтово
точно:

```
- [ ] Починить баг @due(2026-11-01) <!-- id: e5f6a7b8 -->
```

```text
$ ck add "Починить баг" --due 2026-11-01
$ ck todo add "Восстановить бэкапы" --due 2026-12-01   # пространства, тот же флаг
```

- **Валидация** — проверяются и форма (`YYYY-MM-DD`), и календарь:
  `2026-02-30` и `tomorrow` — чистые ошибки использования (код 2).
  Маркер `@due(...)` с невозможной датой, написанный вручную, остаётся
  обычным текстом заголовка — пользовательский контент никогда не
  съедается молча;
- **`ck st`** — каждый блок (CURRENT FOCUS, `[>] Focus`, `[>] Next`,
  `[~] Paused`) помечает прошедшую дату жирным `[!] OVERDUE <дата>`,
  а сегодняшнюю/будущую — приглушённой `(due <дата>)`. `ck list`
  добавляет сам маркер;
- **`ck notify --check`** — точка входа для cron. ТИХО: без баннера, без
  цвета, по одной строке на каждую АКТИВНУЮ задачу, срок которой
  наступил (сегодня или просрочена), отсортировано по дате;
  завершённые задачи исключаются. Коды выхода: `0` — ничего не наступило,
  `1` — хотя бы одна задача «к сроку», `2` — ошибка использования или
  отсутствие проекта.

Пример cron — проверка каждое утро в 08:00 и всплывающее уведомление
через `notify-send` (Linux) или `osascript` (macOS):

```bash
# crontab -e : проверка дедлайнов в 08:00
0 8 * * * (cd /home/user/projects/my-project && ck notify --check) | \
  xargs -r -I{} notify-send "ck дедлайн" "{}"
# exit 0 = ничего не наступило (пустой вывод -> xargs -r ничего не шлёт)
```

`--check` работает с АКТИВНЫМ проектом: запускайте из каталога проекта
(как выше) или обойдите несколько проектов в одной записи cron:

```bash
0 8 * * * for p in /home/user/projects/alpha /home/user/projects/beta; do
    (cd "$p" && ck notify --check) | \
      xargs -r -I{} notify-send "ck дедлайн: $p" "{}"
  done
```

---

## ⌨️ Выбор редактора

`ck edit`, `ck log` и опция `e=editor` в `ck save` запускают внешний редактор, который определяется по строгому приоритету (побеждает первое совпадение):

1. **Конфиг проекта** — ключ `"editor"` в файле `.ck.json` в корне проекта (рядом с каталогом `.ck/`)
2. **`$VISUAL`** — переменная окружения
3. **`$EDITOR`** — переменная окружения
4. **Системный fallback** — `nano` (если установлен), иначе `vi`

Настройка для конкретного проекта (наивысший приоритет):
```json
// .ck.json
{ "editor": "code --wait" }
```

Глобальная настройка:
```bash
export VISUAL="vim"   # имеет приоритет над EDITOR
export EDITOR="nano"  # используется, если VISUAL не задан
```

---

## 🔧 Механика работы
- Формат задач: `- [ ]` / `- [>]` / `[~]` / `- [x]` (устаревший `- []` принимается и нормализуется); каждая задача несёт `<!-- id: uuid -->`, заметки — инлайновые строки `* Note (<ts> UTC):` под задачей, многострочное описание — строки `> text` под ней (см. «Описания задач»); дедлайн — завершающий маркер `@due(YYYY-MM-DD)` в строке задачи (см. «Дедлайны и уведомления»); PLAN.md хранит только активные задачи, `[x]` живут в HISTORY.md
- Ротация истории и журнала (безопасная при сбоях): `HISTORY_LIMIT` записей → архив `*_*.md.gz` (`COMPRESS_ARCHIVES`, сжатие встроенным модулем `gzip`), удержание `MAX_BAK_FILES` архивов (FIFO-очистка старых); весь журнал — `ck log --all` (архивы `.md.gz` и legacy `.md.bak` читаются прозрачно, повреждённые пропускаются с предупреждением)
- Локальные коммиты Git (без push)
- Fail-closed блокировка файлов и атомарная запись

### Переменные окружения

| Переменная | Действие |
|------------|----------|
| `CK_SANDBOX` | `1` включает маршрутизацию в песочницу (`ck-dev` выставляет её для сессии; `CK_DEV=1` и `--sandbox` — эквиваленты) |
| `CK_CONFIG_DIR` | Переопределяет `~/.config/ck/` (полезно для тестов и CI) |
| `CK_BIN` | Абсолютный путь к `ck` для автодополнения shell (выставляет `ck-dev`) |
| `CK_HISTORY_LIMIT` / `CK_MAX_BAK_FILES` / `CK_COMPRESS_ARCHIVES` | Переопределяют параметры ротации истории (см. выше) |
| `CK_AI_CMD` | Внешняя AI-команда для `ck summarize` / `ck suggest` (промпт в STDIN, ответ в STDOUT) |
| `CK_AI_TIMEOUT` | Лимит выполнения `CK_AI_CMD` в секундах (по умолчанию 120) |
| `CK_DISABLE_UPDATE_CHECK` | `1` отключает проверку обновлений при старте |
| `CK_DEBUG` | `1` пишет отладочный лог в `.sandbox/dev.log` |
| `NO_COLOR` | Отключает ANSI-оформление |

`ck -h` использует ту же цветовую схему, что и статус-бейджи; `NO_COLOR=1`
отключает её. При перенаправлении вывод всегда без ANSI.

`CK_CONFIG_DIR` имеет высший приоритет: реестр (`projects.json`), `state.json` и всё дерево пространств переезжают вместе с ним. Набор тестов выставляет переменную на одноразовый каталог для каждого теста, поэтому `pytest` никогда не читает и не изменяет реальный `~/.config/ck/`.

> **Обновляетесь с версии, где ещё не было изоляции pytest, и видите устаревшие `[MISSING]`?** Один раз выполните `ck prune` в production. После перевода тестов на одноразовый `CK_CONFIG_DIR` `pytest` не пишет в `~/.config/ck/projects.json`, поэтому ситуация не повторится. `ck dashboard` намеренно не запускает автоочистку: временно недоступный каталог (сетевой диск, отключённая USB-флешка) не должен молча удалять данные пользователя.

---

## <a name="разработка-и-изолированная-песочница"></a>🧪 Разработка и изолированная песочница

В `ck` встроен режим разработки Zero-Trust: работа с реальными данными проекта ведётся **только на чтение**, а все записи попадают в одноразовую песочницу. Dev-сессия физически не может испортить пользовательские данные.

### `ck info` in a dev session

**`ck info` in a dev session.** Внутри `./ck-dev` команда `ck info` показывает
**разрешённый** путь конфигурации, например `config_dir: /home/you/.config/ck`,
а не путь песочницы. Это сделано намеренно: режим песочницы — это
*перехват записей*, а не *изоляция чтения* — чтения прозрачно уходят в
продакшен, пока не появится песочная копия (документированный dev
read-through). Чтобы увидеть фактический корень песочницы, проверьте
`CK_SANDBOX_ROOT`:

```bash
echo "$CK_SANDBOX_ROOT"
# /path/to/checkout/.sandbox
```

### Изолированная песочница (`.sandbox/`)

`.sandbox/` — игнорируемый Git каталог в корне репозитория. В нём безопасно хранятся артефакты dev-режима: песочные копии проектов, псевдо-конфиги и отладочные логи — рабочее дерево остаётся чистым:

```bash
.sandbox/
├── projects/            # перенаправленные записи проектов
│   └── <имя>-<hash>/    # своя песочница на каждый реальный проект
│       └── .ck/         # PLAN.md, HISTORY.md, JOURNAL.md, lock-файлы …
├── config/              # песочные реестр, state и пространства
│   └── spaces/          # local/, remote/, кастомные пространства, today/ (изолированы)
└── dev.log              # отладочный лог
```

- Создаётся автоматически при первой dev-записи; в Git не попадает (`.gitignore`).
- Песочные копии **проектов наследуют реальное состояние** (например, запись в песочный `HISTORY.md` начинается с реальной истории), поэтому dev-сессия отражает продакшен, не изменяя его.
- **Глобальные пространства — исключение: они строго изолированы.** На всю сессию `~/.config/ck/spaces/` заменяется на `.sandbox/config/spaces/`, поэтому пространства хоста не читаются и не обнаруживаются; песочница создаёт собственные пустые шаблоны `local` / `remote` (журнал `today` при необходимости инициализируется там явно).

### Безопасный бинарник разработки (`ck-dev`)

`ck-dev` — точка входа в песочницу. Он устанавливает `CK_SANDBOX=1` (аналогично работают флаг `--sandbox` и `CK_DEV=1`) и ведёт себя как `ck` с одним ключевым отличием:

- **Чтение проектов реальное** (с read-your-writes в песочнице): статус, дашборды и списки задач показывают настоящие проекты — если нет песочной копии проекта (созданной предыдущей dev-записью или `sandbox setup`); при её наличии читается копия, чтобы цепочки dev-команд корректно складывались. **Глобальные пространства читаются только из песочной копии** — продакшен-пространства не попадают в сессию.
- **Записи перехватываются**: ВСЕ операции записи — мутации задач (`add` / `start` / `focus` / `done`), правки `PLAN.md`, добавления в JOURNAL.md, lock-файлы, бэкапы, пространства (`add` / `focus` / `done` / `note` / `space create|rename|delete`), изменения реестра — строго перенаправляются в `.sandbox/`.

Пока активен `IS_DEV`, продакшен остаётся неизменным: реальный `~/.config/context-keeper/` и реальные `PLAN.md` не модифицируются (проверяется побайтно, включая mtime, в тестах). Дополнительные защитные барьеры в dev-режиме:

- `ck-dev save` сохраняет запись истории в песочницу, но **пропускает фазу Git-коммита**.
- `ck-dev update` отказывается от fetch/pull установки.

```bash
./ck-dev add "безопасный эксперимент"   # запись уйдёт в .sandbox/
./ck-dev st                             # статус читает РЕАЛЬНЫЙ проект
```

### Утилита очистки (`ck-clean` / `ck dev clean` / `ck sandbox clean`)

`ck-clean` (или `ck dev clean` / `ck sandbox clean`) безопасно и рекурсивно удаляет `.sandbox/`, сбрасывая dev-состояние. Отсутствующий каталог — корректный no-op. Подтверждение — одна строка в stdout; при ошибке — сообщение в stderr и ненулевой код возврата.

```bash
./ck-clean
# [ck-clean] Sandbox environment cleared successfully.
```

### Автоматические фикстуры песочницы (`ck-dev sandbox setup`)

`ck-dev sandbox setup` строит полное одноразовое окружение-макет внутри `.sandbox/` — зарегистрированные и незарегистрированные проекты, объёмные данные истории/архивов и запись реестра без каталога:

```bash
.sandbox/
├── config/
│   └── projects.json          # макет реестра: alpha + orphaned-deleted
└── projects/
    ├── alpha/                 # зарегистрирован и активен: 6 задач (пропуск 5),
    │   └── .ck/               # 120 записей history.log, 5+2 архива,
    │                          # HISTORY.md ровно на лимите ротации
    ├── beta/                  # инициализирован, НЕ зарегистрирован (ck register)
    ├── gamma/                 # обычный каталог без .ck/ (не-ck поведение)
    └── (orphaned-deleted)     # только в реестре → тег [MISSING] / ck prune
```

Поскольку песочная копия реестра существует, dev-чтения (дашборды, `prune`) используют её — фикстурное окружение полностью заменяет продакшен для сессии. Записи setup не покидают `.sandbox/` **по построению**; `~/.config/ck/` не затрагивается.

```bash
./ck-dev sandbox setup
CK_SANDBOX=1 ./ck-dev dashboard   # → alpha + [MISSING] orphaned-deleted
CK_SANDBOX=1 ./ck-dev prune     # → удаляет orphaned-deleted (только в песочнице)
./ck-dev sandbox clean          # → сброс рабочего окружения
```

### Стресс-эмулятор ротации истории (`ck dev emulate`)

`ck dev emulate` — dev-only интерактивная демонстрация механизма истории end-to-end. Команда строго защищена песочницей: без активной dev-сессии или существующего каталога `.sandbox/` она прерывается сообщением `[i] Not in sandbox mode — emulator aborted.` и ничего не создаёт.

Эмулятор работает в отдельном проекте `.sandbox/projects/sandbox_stress/` (изолирован от фикстур `alpha`/`beta`), пишет ЛОКАЛЬНЫЙ переопределяющий конфиг `.ck.json` (`HISTORY_LIMIT=5`, `MAX_BAK_FILES=2`, `COMPRESS_ARCHIVES=true`) и выполняет **3 цикла** с паузами ~1.7s между шагами:

1. Генерация порции задач и записей истории (`[info] Generating task batch for cycle N...`);
2. Логирование превышения лимита (`[info] HISTORY.md threshold reached`) и состояния перед архивацией;
3. Ротация в сжатый архив (`[+] Rotated HISTORY.md → HISTORY_<timestamp>.md.gz`), FIFO-очистка по `MAX_BAK_FILES` (`[fifo] purged …`), пауза, повтор;
4. Итоговая панель: удерживаемые архивы (размеры gz/raw), команда просмотра `ck log --all` и подсказка очистки `ck dev clean`.

```bash
./ck-dev dev emulate                                   # или: ck dev emulate
cd .sandbox/projects/sandbox_stress && ck log --all    # полная объединённая история
./ck-dev dev clean                                     # сброс после проверки
```

### Ручное тестирование (для контрибьюторов)

**Безопасность прежде всего — нулевое воздействие на хост.** С момента начала песочной сессии каждое взаимодействие с глобальным реестром — мутации `register` / `unregister` / `prune` и чтения дашбордов — перенаправляется из `~/.config/ck/projects.json` вашей машины в `.sandbox/config/projects.json`, каждая запись проекта (`PLAN.md`, `HISTORY.md`, `JOURNAL.md`, lock-файлы, архивы ротации) попадает в `.sandbox/projects/`, а все глобальные пространства (файлы, sidecar-заметки, истории и `spaces_order`) ограничены `.sandbox/config/spaces/` и `.sandbox/config/state.json`. Реестр и пространства хоста никогда не открываются, не читаются и не изменяются — тестовый набор проверяет, что они остаются побайтово идентичными (содержимое и mtime) на протяжении полных dev-сессий. `sandbox setup` пишет только внутри `.sandbox/` по построению, а `sandbox clean` удаляет только сам `.sandbox/`.

Инфраструктура песочницы — самый быстрый способ опробовать `ck` вручную: все команды ниже работают с окружением-макетом, а реальный реестр (`~/.config/ck/`) и ваши проекты остаются нетронутыми. Используйте её перед отправкой изменений, чтобы за секунды воспроизводить макеты дашбордов, сценарии реестра и граничные случаи (отсутствующие проекты, пропуски в ID задач, ротацию истории).

Изолированные команды используют явную форму `CK_SANDBOX=1 ./ck-dev <команда>`: именно переменная окружения активирует перехват записей, поэтому она работает с любой точкой входа (`./ck`, установленным `ck`) и внутри скриптов/CI, а `./ck-dev` остаётся удобной обёрткой для интерактивной работы.

```bash
# 1. Собираем одноразовое окружение-макет (.sandbox/)
./ck-dev sandbox setup

# 2. Глобальный обзор — зарегистрированные и отсутствующие проекты
CK_SANDBOX=1 ./ck-dev dashboard
# | alpha                      | [3] [>] Active focus task | 2/6 (33.3%) | 1h ago |
# | [MISSING] orphaned-deleted | n/a                       | missing     | 12d ago |

# 3. Работа внутри фикстурного проекта — команды правят фикстуры НА МЕСТЕ
#    (они уже внутри .sandbox/, дальнейшего перенаправления не происходит)
cd .sandbox/projects/alpha
CK_SANDBOX=1 ../../ck-dev st        # прогресс + триада WORK CONTEXT
CK_SANDBOX=1 ../../ck-dev done 4    # закрыть ожидающую задачу
CK_SANDBOX=1 ../../ck-dev start 6   # переместить маркер фокуса
CK_SANDBOX=1 ../../ck-dev add "свежая идея из ручного теста"
cd ../../..

# 4. Сценарии реестра — меняется ТОЛЬКО макет реестра
CK_SANDBOX=1 ./ck-dev prune                     # удаляет orphaned-deleted
CK_SANDBOX=1 ./ck-dev register --path .sandbox/projects/beta
CK_SANDBOX=1 ./ck-dev dashboard                   # beta теперь на дашборде

# 5. Не-ck поведение — в gamma нет .ck/ (пустой статус, без падений)
cd .sandbox/projects/gamma
CK_SANDBOX=1 ../../ck-dev st
cd ../../..

# 6. Сброс рабочего окружения — .sandbox/ исчезает, фикстуры пересобираемы в любой момент
./ck-dev sandbox clean
```

Назначение каждой фикстуры:

| Фикстура | Состояние | Что проверять вручную |
| --- | --- | --- |
| `alpha` | зарегистрирован, активен | дашборды, триаду фокуса, детектор пропусков (пропущена `5`), объёмный `history.log` (120 записей), инспекцию архивов, границу лимита ротации |
| `beta` | инициализирован, **не** зарегистрирован | `ck register` без `--register`, standalone-регистрацию |
| `gamma` | обычный каталог без `.ck/` | поведение CLI в не-ck окружениях |
| `orphaned-deleted` | только в реестре, без каталога | теги `[MISSING]`, `ck prune` |

Жёсткие гарантии во время тестирования: setup/clean пишут только внутри `.sandbox/`; dev-записи (включая lock-файлы и архивы ротации) никогда не покидают песочницу; `ck-dev save` пропускает фазу Git-коммита; `ck-dev update` отказывается от обращений к удалённому репозиторию. Если есть сомнения — проверьте с `CK_DEBUG=1`: каждый перехват трассируется в `stderr` и `.sandbox/dev.log`.

### Отладочное логирование (`CK_DEBUG=1` / `-v` / `--verbose`)

Перехват записей в dev-режиме можно трассировать:

```bash
CK_DEBUG=1 ./ck-dev add "traced"    # или: ./ck-dev -v add "traced"
# stderr:
# [DEBUG] Intercepted write -> .sandbox/projects/myproj-<hash>/.ck/PLAN.md (real path untouched: ...)
```

Логи пишутся **исключительно** в `stderr` и `.sandbox/dev.log` — `stdout` остаётся полностью чистым, поэтому пайпы, терминальный UI и скрипты не загрязняются. При выключенной отладке перехват полностью молчит.

---

## 🗺 Roadmap

### Активные / запланированные задачи
- [x] Написать дополнительные шаблоны prompt.md для разных ролей ИИ (`templates/prompts/`: architect / reviewer / maintainer)
- [ ] Настроить механизмы экспорта/инжекции контекста в сторонние ИИ-инструменты

### Идеи и обсуждения (бэклог v0.5+)
- [x] `ck diff`: вывод изменений в контексте/плане с момента последнего сохранения (`ck diff [--stat]`, v0.14.5)
- [x] `ck undo`: безопасная отмена последнего `ck save` и откат коммита (v0.14.6: сверка с журналом, защита запушенного HEAD)
- [x] AI-summary (`ck suggest` / `ck summarize`): генерация commit message / заметки через ИИ → выполнено в v0.14.8 (внешний `CK_AI_CMD`, офлайн-режим `--print-prompt`)
- [x] Связи между контекстами (`ck link`): цели в `.ck/links.json` между проектами и глобальными пространствами, двусторонние связи проектов (`v0.15.0`)
- [x] Линкованные задачи: `ck add --share` дублирует задачу в связанные цели, `ck done --share` каскадно завершает копии с точным заголовком (`v0.15.0`)
- [x] Interactive Plan: управление задачами в PLAN.md прямо из CLI / TUI (`ck plan`, v0.16.0)

### Завершённые
- [x] Удаление задач внутри глобальных пространств принимает одиночные ID, диапазоны (`2-4`) и списки (`1 3 5` / `1,3,5`): все цели резолвятся и проверяются до записи, удаление идёт от большего ID к меньшему, поэтому реиндексация не задевает чужие задачи, заметки архивируются в `<space>.HISTORY.md`, а промпты/отказы/результаты называют ID, количество и пространство (`project` для активного проекта) (`v0.14.3`)
- [x] `ck space list` показывает ТОЛЬКО реальные пространства: вставленная строка активного проекта и связанный с ней футер удалены, таблица больше не зависит от текущего каталога; legacy-записи `spaces_order` с sentinel-ом `project` пропускаются при рендере (и не перезаписываются), а `move`/`swap`/`reorder`/`rename`/`delete` продолжают работать (`v0.14.2`)
- [x] Перестановка задач внутри пространств и ежедневных/периодических журналов: `ck <space> move|swap|reorder` для `local` / `remote` / кастомных пространств и `today` / `week` / `month` / `year`, позиционные ID или стабильные UUID, отказ для завершённых `[x]` (код 1), UUID/заметки/описания остаются при своих задачах, ID перенумеровываются 1..N (`v0.14.1`)
- [x] Completion и документация перестановки пространств: действия `move` / `swap` / `reorder` в bash/zsh и help, README (EN+RU) описывает перестановку в пространствах/журналах и перерисовку списка после `reorder` (`v0.14.1`)
- [x] Инициализировать базовую структуру проекта (.ck/)
- [x] Реализовать объектную модель парсера задач (CommonMark + legacy `- []`)
- [x] Поддержка трех статусов: `- [ ]`, `- [x]`, `- [>]` (Focus)
- [x] Команды управления задачами: `ck add`, `ck start <ID>`, `ck done <ID|range|list>`
- [x] Триада отображения задач (`ck st`): Прошлое -> Текущее -> Будущее
- [x] Расчет прогресса (%) и счетчики задач (Всего/Done/Left)
- [x] Детектор пропусков ID (gaps)
- [x] Процессные заметки (`ck note <text>`) и блок `Unfocused / Paused Context`
- [x] Глобальный реестр проектов и дашборд (`ck dashboard`, `ck dashboard -v`, `ck prune`)
- [x] Атомарная запись и fail-closed блокировка файлов (`*.lock`)
- [x] Система ротации истории: порог `HISTORY_LIMIT`, сжатие `.md.gz` (`COMPRESS_ARCHIVES`), FIFO-очистка (`MAX_BAK_FILES`)
- [x] Сквозной просмотр истории: `ck log --all` с прозрачной декомпрессией
- [x] Изолированный dev-режим (`ck-dev`), песочница (`.sandbox/`) и фикстуры (`ck dev setup`)
- [x] Интерактивный стресс-эмулятор ротации истории (`ck dev emulate`)
- [x] Утилиты установки и обновления (`ck install`, `ck update`, `ck uninstall`)
- [x] Shell Completion (автодополнение) для Bash / Zsh: команды, флаги, зарегистрированные проекты и пространства (`ck completion bash|zsh`, fallback на исполняемый `CK_BIN`)
- [x] Базовое покрытие pytest (`cklib/core.py`, `cklib/history.py` и полный набор тестов CLI/песочницы)
- [x] Строгая маршрутизация пространств: `ck <name>` адресует только пространства; зарегистрированные проекты и неизвестные имена завершаются с кодом 1 до любого lock или записи (`v0.9.3`)
- [x] Пространство `today` по умолчанию создаётся вместе с `local` / `remote`; порядок по умолчанию `project, local, remote, today`, существующее состояние не перезаписывается (`v0.9.3`; заменено в `v0.12.0` явным ежедневным журналом)
- [x] Документация dev-режима (EN+RU): разрешённый путь `ck info` в песочнице и правило строгой маршрутизации с обоснованием (`v0.9.3`)
- [x] Строгая изоляция глобальных пространств в песочнице (`.sandbox/config/spaces/`) и аудит формулировок `ck save` про историю и Git (`v0.9.2`)
- [x] Редизайн Zsh-автодополнения: меню появляется на ПЕРВОМ `<TAB>` в каждой позиции (флаги после `ck st <project>` / `ck st -l`, пространства и проекты в `ck <TAB>`), динамическая маршрутизация `ck <space> <TAB>`, без подстановки `-`, и `ck-dev` экспортирует `CK_BIN` (`v0.9.2`)
- [x] Изоляция pytest: каждый тест работает с одноразовым `CK_CONFIG_DIR`, поэтому реальные `~/.config/ck/` (реестр, `state.json`, пространства, локи) никогда не изменяются набором тестов (`v0.9.2`)
- [x] Документация виртуального пространства `project` в автодополнении (предлагается для `move`/`swap`, никогда для `rename`/`delete`) и алиаса `status` только для пространств; ошибка неизвестной команды — одна читаемая строка вместо перенесённого списка выбора (`v0.9.2`)
- [x] Заметки только с добавлением: `ck note <ID> <text>` сохраняет запись с меткой времени на каждый вызов (без перезаписи), `--list` / `--clear`, миграция старых строк в памяти, паритет пространств и полная архивация в HISTORY в порядке добавления (`v0.10.0`)
- [x] Единые метки времени заметок: `ck note --list`, `ck st` и `ck notes` показывают `HH:MM UTC` для сегодняшних и `YYYY-MM-DD HH:MM UTC` для старых заметок; `HISTORY.md` проставляет метку каждой заметке при двух и более, а задача с одной заметкой сохраняет `* Note: <text>` (`v0.10.1`)
- [x] Устаревшее поле `active_task.note`: переносится в ledger только при отсутствии массива (массив главнее) и больше не записывается после следующей мутации; read-only команды оставляют `state.json` побайтово неизменным (`v0.10.1`)
- [x] Сгруппированная помощь в стиле dpx: `ck -h` / `ck --help` / `ck help` выводят баннер + USAGE + краткий индекс по группам (TASKS / NOTES / VIEW / SAVE / SPACES / PROJECTS / SHELL / SELF / DEV / SHORTHANDS / OPTIONS) с одной общей колонкой (`v0.11.0`)
- [x] `ck help <команда>` (или `ck <команда> --help`) печатает встроенную помощь argparse по команде; однострочник о неизвестной команде (0.9.2) и `ck -v` не изменились (`v0.11.0`)
- [x] Цветной `ck -h`: жирные бирюзовые заголовки групп, жирные зелёные имена команд и жирный баннер; описания нейтральны, `NO_COLOR=1` побеждает, перенаправленный вывод остаётся без ANSI, а обёртки не смещают выравнивание (`v0.11.1`)
- [x] Ежедневный журнал `today`: явные `ck today init` / `ck today migrate`, зарезервированное имя, ленивый перекат в локальную полночь с удалением завершённых `[x]` задач (без `HISTORY.md`) и сохранением открытых/сфокусированных, датированный заголовок `ck today st` с локалью и запрет `save` / `log` (`v0.12.0`)
- [x] Упрощённый ежедневный вид: `ck today`, `ck today st` и `ck today list` выводят байт-в-байт одинаковый плоский список с датированным заголовком, без progress / CURRENT FOCUS / WORK CONTEXT / Skipped / Backlog; остальные пространства сохраняют полный статус (`v0.12.1`)
- [x] Многострочные описания задач: `ck desc <ID>` показ / установка (замена целиком) / `--stdin` / `--clear`, хранение ИНЛАЙНОВО в PLAN.md строками `> text` с побайт-точными round-trip (LF/CRLF, любой порядок заметок), отображение в `ck st` / `ck list` / `ck export --task`, включая пространства (`v0.13.5`)
- [x] Дедлайны задач: `--due YYYY-MM-DD` записывает проверенный маркер `@due(...)` в строку (мусорные даты остаются текстом), `ck st` подсвечивает просроченные, `ck list` добавляет маркер, а `ck notify --check` — тихая cron-проверка с кодами выхода 0/1/2 (`v0.13.5`)
- [x] Скоупы notify: `ck notify --check --spaces` / `--all` расширяют cron-проверку на глобальные пространства (строки с префиксом пространства, один проход, те же коды 0/1/2) (`v0.14.7`)
- [x] Стабильные UUID задач как первоклассные адреса: каждая строка задачи в `ck list` / `ck st` / `ck notes` заканчивается `[#a1b2c3d4]`; `ck done` / `ck delete` / `ck start` / `ck focus` / `ck note` / `ck desc` (и space-routed варианты) принимают UUID, диапазоны, списки и смешанные спеки; legacy-задачи без UUID выводятся без суффикса (`v0.14.0`)
- [x] `ck delete` принимает полные спеки с ОДНИМ подтверждением и удаляет с конца по ID, закрывая класс багов со сдвигом позиционных индексов (`v0.14.0`)
- [x] TTY-баннер контекста в `ck list`: `[i] project: <name> — <path> (<N> open)` на терминале, байт-в-байт прежний вывод при пайпе, без баннера в ветках discovery/unknown-project (`v0.14.0`)
- [x] Фолбэк `ck list` без контекста перечисляет до 10 зарегистрированных проектов (дальше — `ck dashboard`), и каждый адресуется через `ck list <project_name>` из любого каталога (`v0.14.0`)
- [x] `ck done` зеркалирует завершения с точным совпадением заголовка в `ROADMAP.md` (`- [ ]` / `- [>]` / `- [~]` → `- [x]`), best-effort и без поломки результата `done` (`v0.14.0`)
