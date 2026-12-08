---
name: context-lean-check
description: Checks a skill, rule, CLAUDE.md section, design doc or agent prompt for over-supplied context that constrains a capable model. Use before adding or changing one of them, or when asked 「コンテキスト与えすぎてない？」「書きすぎチェック」「縛りすぎてない？」「このスキル軽くできる？」.
---

Read the target and report each line that breaks a rule below, with the cut or move that fixes it. Edit only when asked.

1. **Derivable**: it restates what code, config or another file already says (paths, function lists, a second copy of a fact). Cut it or point at the single source.
2. **Enforceable**: a tool (linter, test, hook, CI check) could block it. Move the rule into that tool.
3. **Always loaded, rarely needed**: CLAUDE.md, rules or a skill body carry what only some tasks use. Move it to a file looked up on demand.
4. **Procedure instead of criteria**: steps a capable model would work out itself. Replace with the goal and how success is checked.
