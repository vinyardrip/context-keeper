# AI Role Prompts for Context Keeper (`ck`)

Role-specific `prompt.md` templates for AI assistants working with a
Context Keeper project. Each template embeds the SAME strict PLAN.md
formatting rules as the default `.ck/prompt.md` (see
`cklib/config.py::DEFAULT_PROMPT`) and adds a role workflow on top.

| File | Role | Use it when |
|------|------|-------------|
| `architect.md` | Software Architect | Decomposing a requirement into verifiable PLAN.md tasks |
| `reviewer.md` | Code Reviewer / QA | Verifying claimed work before `ck done`, recording findings as notes |
| `maintainer.md` | Maintainer / Tech Lead | Reconciling the plan with reality; closing stale items honestly |

## Usage

The same texts are embedded in the package, so the CLI can print or
install them without this directory:

```bash
ck prompt --role reviewer            # print the role prompt on STDOUT
ck prompt --role reviewer --install  # write it to .ck/prompt.md
```

Point your AI assistant at the role prompt as its system prompt (or paste
it into the role's custom instructions), and keep `.ck/prompt.md` as the
default engineer prompt. The templates only ADD role workflow rules —
they never relax the formatting rules pinned in the default prompt.
Editing a file here requires the matching edit in `cklib/prompts.py` —
`tests/test_prompt_command.py` fails when the two copies drift.
