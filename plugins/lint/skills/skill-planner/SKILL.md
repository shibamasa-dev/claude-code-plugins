---
name: skill-planner
description: Plans a Claude Code skill, or a plugin and the skills in it, before it is built. Decides whether a request should become a skill at all, picks the smallest useful implementation level, plans references / scripts / CLI / persistence / evals and how to validate them, then hands off to skill-creator (and skill-lint after it). Use before creating or upgrading a skill or a plugin, when the user asks "should this be a skill?", "plan a skill", "plan a plugin", or in Japanese 「スキルにすべき？」「スキルの設計から」「スキルを作る前に計画して」「スキルの計画を立てて」「プラグインを作る前に計画して」「プラグインの構成を考えて」. Not for installing, updating or configuring an existing plugin.
---

# Skill Planner

Use this skill before creating or upgrading a skill, or a plugin, when the request may become a reusable workflow, technique, project operation, decision procedure, mini app, CLI, or persistent knowledge workflow.

The goal is not to over-design. The goal is to pick the smallest implementation that makes the workflow reliable, inspectable, and reusable.

## Workflow

1. Decide whether the request should become a skill or remain a one-off task.
2. Select the minimum implementation level.
3. Identify required skill contents: `SKILL.md`, `references/`, `assets/`, `scripts/`, CLI/mini app code, SQLite, or remote persistence.
4. Check whether the work belongs to a field with named techniques you already know (film techniques, chart forms, persuasion structures, test design techniques). If it does, and nothing in the plan makes the model choose among them, propose a step to the user such as "pick the techniques that fit this case and say why"; without one, those techniques may never show up in the result. The user decides, so ask with the plan instead of adding it silently. Don't bring it up when the work has no real choice of technique (renaming files, for example). Don't plan a catalog of techniques the model already knows; a list is worth it only for what it doesn't know (the user's own rules, a tool's own functions).
5. Plan validation: manual review, smoke test, eval cases, persistence checks, or remote store checks.
6. If the user wants to proceed with creation or improvement, hand off to `skill-creator` if it is installed (it ships separately from this plugin); otherwise give the user the plan and build the skill from it directly.

For a plugin, first decide which skills it needs (and any hooks or MCP servers), then go through these steps for each of its skills.

## Read references as needed

- Read `references/implementation-levels.md` when choosing how much to build.
- Read `references/cli-design.md` when the skill may include scripts, CLI commands, a mini app, daemon, service registration, or logs.
- Read `references/persistence.md` when the skill may remember state with SQLite, files, or a remote database. **State never goes into the skill's own directory.** A skill shipped in a plugin keeps state in that plugin's data directory (the `CLAUDE_PLUGIN_DATA` variable, spelled out in the reference); a standalone skill keeps it at a path the user chooses. The plugin root is replaced on update, so anything stored there is lost.
- Read `references/validation.md` when deciding completion criteria, smoke tests, evals, or the skill-creator handoff.

## Planning output

Return a concise plan with these fields:

```md
## Recommendation
- Decision:
- Level:
- Reason:

## Skill Shape
- Name:
- Trigger:
- Files:
- State (plugin skill: the plugin's data directory; standalone skill: a user-chosen path outside the skill directory; or none):
- CLI:
- Validation:

## Handoff
- Use skill-creator:
- Notes for skill-creator:
```

If the request is clearly one-off, say so and do the task directly instead of forcing a skill.

## The chain: plan, build, check

1. **skill-planner** (this skill) produces the plan above.
2. **`skill-creator`** builds the skill, its evals, and optimizes the trigger description.
3. **`skill-lint`** checks that the finished skill is safe to distribute (no personal, company or machine-specific content). The `skill-creator-chain` hook of this plugin reminds Claude to run it after `skill-creator` finishes; if the skill is not meant to be distributed (a project-scoped skill), skip it.

## Handoff to skill-creator

When the plan is accepted and the user wants the skill created or updated, use the `skill-creator` skill, if it is installed, for implementation, evals, improvement loops, and trigger description optimization. If it is not installed, build the skill from the plan yourself and say that no eval loop was run.

Pass this information forward:

- skill name
- trigger description
- selected implementation level
- expected directory structure
- references/assets/scripts requirements
- CLI or daemon requirements
- persistence requirements (state location included)
- validation and eval plan
- the technique-choice step, if the user accepted it

Do not duplicate the entire planning reference content into the new skill. Give the new skill only the operational instructions and bundled resources it needs.
