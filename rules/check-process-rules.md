---
description: Extract explicit process rules from prompts, active SKILL.md files, AGENTS.md/CLAUDE.md, specs, and system instructions into a testable checklist; verify each rule with observable evidence before irreversible actions and at completion.
---

# Check Process Rules

Check work against explicit rules. Memory- or outcome-based tests cannot verify that work followed process.

## Sources
Use sources named in the description and user prompt.

## Loop
1. **List rules:** When work starts or rules arrive, extract each process rule into a numbered, testable checklist: ordering, scope, approval gates, forbidden actions, style, and required checks.
2. **At each gate:** Recheck the checklist before irreversible actions (out-of-scope edits, deletes, commits, pushes, external calls) and at completion.
3. **Require evidence:** command output, diff hunk, file read, or tool result.
   - `MET` — evidence supports the rule.
   - `VIOLATED` — work broke the rule.
   - `UNVERIFIED` — no observable evidence yet.
   - `N/A` — not applicable.
4. **Fix and recheck:** Never claim completion with any rule VIOLATED or UNVERIFIED. Fix or verify each unmet rule; recheck only those. If blocked, stop and report the blocking rule.

## Output
Report only when work violates a rule, is blocked, or the user asks for one:

| # | Rule | Status | Evidence/Action |
|---|---|---|---|
| 1 | … | MET / VIOLATED / UNVERIFIED / N/A | command output, diff hunk, or fix |
