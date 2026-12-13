@AGENTS.md

## Claude Code specifics

- First-time setup: run `bash scripts/setup-harness.sh`. It installs `.claude/settings.json` and `.claude/agents/` from `bootstrap/claude/`, and links the skills.
- Skills are in `.claude/skills/`, which are symlinks to `.agents/skills/` (the canonical copies, shared with other agent tools). Edit them in `.agents/skills/`.
- Subagents in `.claude/agents/`. Use them proactively:
  - `sql-reviewer`: after any SQL is written or changed, before the owner runs it
  - `dax-reviewer`: after measures in `powerbi/measures.dax` change, before pasting them into Power BI
  - `app-reviewer`: before running a new app feature locally or deploying it
- `.claude/settings.json` blocks reads of secrets files. Don't work around it.
- Track the work in `TODO.md`. Don't create a separate plan file.
