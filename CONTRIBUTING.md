# Contributing

Keep contributions readable and verifiable in one sitting. Before opening a PR, read the Coffee Rule and validator rules below.

## What belongs here

- **Microskills (`skills/*/SKILL.md`):** patch one documented LLM coding-agent failure mode and state explicit trigger and skip conditions.
- **Rules (`rules/*.md`):** enforce short, session-wide invariants and check them against observable evidence.
- **Installers and validators (`scripts/`):** fix them using stdlib-only Bash, PowerShell, or Python, with no third-party packages.
- **Failure-mode reports:** open an issue with the harness, failing prompt/diff, and expected check.

Skip sprawling multi-domain workflows, persona prompts, coaching filler, or skills that bundle third-party runtime dependencies.

## Coffee Rule and sizing

- Aim for **12–40 lines** in a new `SKILL.md` (max **50** unless the PR description justifies it).
- Move longer examples or reference tables to `skills/<name>/references/` to keep `SKILL.md` compact.
- Compress with `compress-agent-skill.md`.
- If a skill tells an agent to call an external tool (such as `python3`, `rg`, `oasdiff`, `buf`, or a solver), state that plainly in both the file and PR description. Never call a skill dependency-free when it invokes external tools.
- After `v1.0.0`, do not rename skill directory slugs; renaming breaks pinned installs and leaves duplicate legacy entries in external registries such as `skills.sh`.

## Skill schema rules (`scripts/validates-skills.py` enforces them)

The validator checks each directory under `skills/`:

- Keep only `SKILL.md` and `references` at top level inside `skills/<name>/`.
- `name`: kebab-case matching `^[a-z0-9]+(?:-[a-z0-9]+)*$` and its folder name, max **64** characters.
- `description`: non-empty, single-line, max **1024** characters; include both trigger and skip conditions.
- `license`: max **256** characters (`Apache-2.0` recommended).
- Exclude NUL bytes and forbidden linebreaks (`\u2028`, `\u2029`, `\x85`, `\x0b`, `\x0c`).
- Use matching quotes for quoted frontmatter values.

## Before opening a PR

Run both checks locally and include their exit statuses in your PR description:

```bash
python3 scripts/validates-skills.py
bash -n scripts/installs-skills.sh scripts/resolves-harnesses.sh
```

After changing installer behavior, test preview mode:

```bash
./scripts/installs-skills.sh --harnesses all --execution-mode preview
```

## Token-count reference model

`gemini-helium` is the reference model for catalog and `docs/llms.txt` token counts; counts vary by model. Refresh `docs/_token-counts.json` after changing a rule or skill:

```bash
GEMINI_API_KEY=<key> python3 scripts/generates-docs-data.py --refresh-tokens --model gemini-helium
```

Do not commit API keys or fabricate counts when no key is available.

## PR checklist

- [ ] Give each file one job and explicit trigger and skip conditions.
- [ ] Keep the file readable under the Coffee Rule (move long examples to `references/`).
- [ ] Accurately disclose any external tools or runtimes the skill invokes.
- [ ] Keep published skill slugs unchanged.
- [ ] `python3 scripts/validates-skills.py` exits `0`.
- [ ] `bash -n scripts/installs-skills.sh scripts/resolves-harnesses.sh` exits `0`.
- [ ] Keep credentials, personal paths, and unrelated edits out of the diff.

## License

Submitting a contribution licenses it under [Apache-2.0](LICENSE).
