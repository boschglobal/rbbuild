<!--
SPDX-FileCopyrightText: 2026 Tolga Dalman
SPDX-FileContributor: Tolga Dalman

SPDX-License-Identifier: MIT
-->

# Skills for AI coding assistants

Despite its name, this folder is not only for Claude Code: GitHub Copilot also
[reads the skills](https://docs.github.com/en/copilot/concepts/customizations/agent-skills)
in `.claude/skills`. Do not copy them to `.github/skills`.

| Skill | Purpose |
|-------|---------|
| [prepare-release](skills/prepare-release/SKILL.md) | Guides through the [release checklist](../CONTRIBUTING.md#releases) |

Skills with `disable-model-invocation: true` only run when a user calls them,
e.g., with `/prepare-release`, and are never started by the assistant itself
(see the documentation of
[Claude Code](https://code.claude.com/docs/en/skills) and
[VS Code](https://code.visualstudio.com/docs/agents/reference/agent-skills-reference)).

The rules for all contributions are in [AGENTS.md](../AGENTS.md).
