<p align="center">
  <img src="docs/assets/logo.svg" alt="LLM Microskills logo" width="72" height="72">
</p>

<h1 align="center">LLM Microskills</h1>

<p align="center">Zero-dependency, token-efficient skills, and rules for harnesses.</p>

## Skills

| Skill | Purpose |
| :--- | :--- |
| [`map-context`](skills/map-context/SKILL.md) | Stops agents from blindly or prematurely editing multiple files. |
| [`complete-research`](skills/complete-research/SKILL.md) | Stops orchestrators from ending research early. |
| [`write-email-prompts`](skills/write-email-prompts/SKILL.md) | Guides subagents to use email-style prompts. |
| [`verify-boundary-contracts`](skills/verify-boundary-contracts/SKILL.md) | Verifies HTTP, event, and RPC boundaries against one schema and violation tests. |
| [`derive-source-values`](skills/derive-source-values/SKILL.md) | Replaces hardcoded mirrors with validated loads from their owning source. |
| [`compress-agent-skills`](skills/compress-agent-skills/SKILL.md) | Compacts skills and rules without dropping triggers, polarity, literals, or recovery branches. |
| [`align-contracts`](skills/align-contracts/SKILL.md) | Requires agents to read, create, and revise `aligns-contracts.yaml` in every code folder. |
| [`run-external-solvers`](skills/run-external-solvers/SKILL.md) | Routes exact math, constraints, and verification to executable solvers with external falsification. |

## Rules

| Rule | Purpose |
| :--- | :--- |
| [`check-process-rules`](rules/check-process-rules.md) | Checks explicit process rules against tool evidence before irreversible actions and at completion. |

## Install

Before installing, inspect files, preview with `--execution-mode preview`, or pin a commit.

### Option 1: Universal Agent Skills CLI
```bash
# Install all
npx skills add ez-minzel/llm-microskills

# Install selected
npx skills add ez-minzel/llm-microskills --skill map-context --skill complete-research
```

### Option 2: Claude Code Plugin Marketplace

The repo includes both plugin manifests. Register the repo as a marketplace and install the plugin:

```bash
# Register marketplace and install plugin
claude plugin marketplace add ez-minzel/llm-microskills
claude plugin install llm-microskills@llm-microskills

# Or run both (Claude Code v2.1.292+)
claude plugin install llm-microskills --marketplace ez-minzel/llm-microskills

# Optional: register repo in `.claude/settings.json`
claude plugin marketplace add ez-minzel/llm-microskills --scope project
```

### Option 3: Multi-harness scripts

**macOS / Linux / WSL:**

```bash
git clone https://github.com/ez-minzel/llm-microskills.git
cd llm-microskills
# Optional: pin a reviewed commit
# git checkout <commit-sha>

# Auto-detect harnesses and install user-scope microskills
./scripts/installs-skills.sh

# Target harnesses
./scripts/installs-skills.sh --harnesses claude,codex,gemini

# Install at project scope
./scripts/installs-skills.sh --harnesses claude,cursor,copilot --scope project

# Install legacy Cursor `.mdc` rules project-wide
./scripts/installs-skills.sh --harnesses cursor-rules --scope project

# Install selected
./scripts/installs-skills.sh --harnesses claude --skills map-context,complete-research

# Symlink, not copy, so edits stay live
./scripts/installs-skills.sh --harnesses all --transfer-mode link

# Preview changes
./scripts/installs-skills.sh --harnesses all --execution-mode preview

# Remove microskills from a harness
./scripts/installs-skills.sh --operation remove --harnesses claude
```

**Windows (PowerShell):**

```powershell
git clone https://github.com/ez-minzel/llm-microskills.git
cd llm-microskills
# Optional: pin a reviewed commit
# git checkout <commit-sha>

# Auto-detect harnesses
.\scripts\installs-skills.ps1

# Set harnesses and scope; remove microskills
.\scripts\installs-skills.ps1 -Harnesses "claude,codex,gemini"
.\scripts\installs-skills.ps1 -Harnesses cursor-rules -Scope project
.\scripts\installs-skills.ps1 -Operation remove -Harnesses claude
```

## Validate

```bash
python3 scripts/validates-skills.py
bash -n scripts/installs-skills.sh scripts/resolves-harnesses.sh
```

## License

Apache-2.0 — see [LICENSE](LICENSE).
