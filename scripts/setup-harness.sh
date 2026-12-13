#!/usr/bin/env bash
# One-time setup of the Claude Code harness for this repo. Safe to re-run.
#   1. Installs .claude/settings.json and .claude/agents/ from bootstrap/claude/
#   2. Links each project skill in .agents/skills/ into .claude/skills/
#   3. Removes the bootstrap folder and the old link-skills.sh once installed
# Run from anywhere:  bash scripts/setup-harness.sh
set -euo pipefail
cd "$(dirname "$0")/.."

mkdir -p .claude/agents .claude/skills

# 1. settings + subagents
if [ -d bootstrap/claude ]; then
  [ -e .claude/settings.json ] || cp bootstrap/claude/settings.json .claude/settings.json
  for f in bootstrap/claude/agents/*.md; do
    [ -e ".claude/agents/$(basename "$f")" ] || cp "$f" ".claude/agents/$(basename "$f")"
    echo "agent:  .claude/agents/$(basename "$f")"
  done
fi

# 2. skills (canonical copies stay in .agents/skills, shared with other agent tools)
for dir in .agents/skills/*/; do
  name="$(basename "$dir")"
  link=".claude/skills/$name"
  if [ -L "$link" ] || [ -e "$link" ]; then
    echo "skill:  $link (exists)"
  else
    ln -s "../../.agents/skills/$name" "$link"
    echo "skill:  $link -> .agents/skills/$name"
  fi
done

# 3. tidy up one-time files
if [ -f .claude/settings.json ] && [ -d bootstrap ]; then
  rm -rf bootstrap
  echo "removed bootstrap/"
fi
[ -f scripts/link-skills.sh ] && rm -f scripts/link-skills.sh && echo "removed scripts/link-skills.sh"

echo "Claude Code harness ready: $(ls .claude/agents | wc -l | tr -d ' ') agents, $(ls .claude/skills | wc -l | tr -d ' ') skills."
