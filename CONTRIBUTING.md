# Contributing

Keep contributions small, readable, and verifiable in one sitting. Pull requests are welcome across the entire repository—skills, rules, scripts, tests, docs, migrations, plugin manifests, and CI workflows.

## What belongs here

- **Microskills (`skills/*/SKILL.md`):** patch one documented LLM coding-agent failure mode with explicit trigger and skip conditions; place longer examples or tables in `skills/<name>/references/`.
- **Always-on rules (`rules/*.md`):** enforce short, session-wide invariants checked against observable evidence.
- **Scripts (`scripts/`):** installers, validators, and README/docs generators written in stdlib-only Python, Bash, or PowerShell (no third-party runtime packages).
- **Tests (`tests/`):** Hypothesis property, Hypothesis Fuzz (`hypothesis[fuzz]`), CrossHair symbolic, and automated quality-gate tests covering repository scripts (third-party test and quality tools stay dev-only in `requirements-dev.txt`, never imported by `scripts/`).
- **Docs and GitHub Pages (`docs/`):** catalog templates, styles, SEO metadata, and generated `docs/llms.txt` / `docs/llms-full.txt` files.
- **Migrations (`migrations/`):** numbered SQLite migrations (for example `migrations/0001-initial.sql`) with explicit `CHECK` constraints and `PRAGMA user_version` updates.
- **Plugin and extension manifests:** `.claude-plugin/{marketplace,plugin}.json`, `.cursor-plugin/plugin.json`, and `gemini-extension.json`.
- **Workflows, contracts, and root docs:** `.github/workflows/`, per-folder `aligns-contracts.yaml` contracts (`scripts/`, `docs/`, `tests/`), `README.md`, `CHANGELOG.md`, `SECURITY.md`, and failure-mode issue reports (include harness, failing prompt/diff, and expected check).

Skip sprawling multi-domain workflows, persona prompts, coaching filler, or skills and runtime scripts that bundle third-party dependencies.

## Skills and rules guidelines

### Coffee Rule and sizing

- Aim for **12–40 lines** in a new `SKILL.md` (max **50** unless the PR description justifies it).
- Move longer examples or reference tables to `skills/<name>/references/` to keep `SKILL.md` compact.
- Compress bloated skill or rule files with `skills/compress-agent-skills/SKILL.md`.
- If a skill or rule tells an agent to invoke an external tool (such as `python3`, `rg`, `sqlite3`, `oasdiff`, `buf`, or a solver), state that plainly in both the file and PR description. Never call a skill dependency-free when it calls external tools.
- After `v1.0.0`, do not rename published skill directory slugs; renaming breaks pinned installs and leaves duplicate legacy entries in external registries such as `skills.sh`.

### Schema rules

`scripts/validates-skills.py` enforces each directory under `skills/`:

- Keep only `SKILL.md` and optional `references/` at top level inside `skills/<name>/` (no symlinks or path escapes).
- `name`: kebab-case matching `^[a-z0-9]+(?:-[a-z0-9]+)*$` and its folder name, max **64** characters.
- `description`: non-empty, single-line, max **1024** characters; include both trigger and skip conditions.
- `license`: non-empty, max **256** characters (`Apache-2.0` recommended).
- `metadata.author`: non-empty author string under `metadata:`.
- Body: non-empty actionable instructions after the closing `---`.
- Exclude NUL bytes and forbidden linebreaks (`\u2028`, `\u2029`, `\x85`, `\x0b`, `\x0c`), and use matching quotes for quoted frontmatter values.

`scripts/generates-docs-data.py`, `scripts/updates-readme.py`, and `.github/workflows/pages.yml` enforce each file under `rules/*.md`:

- Store each rule as a regular file with a kebab-case filename stem matching `^[a-z0-9]+(?:-[a-z0-9]+)*$` (max **64** characters, no symlinks).
- Include YAML frontmatter with a non-empty, single-line `description` (max **1024** characters).

## Scripts, docs, migrations, manifests, and contracts

- **Stdlib-only runtime scripts:** keep `scripts/` free of third-party packages; avoid shell injection, confine file paths inside their allowed roots, reject symlinks and traversal, and write files atomically.
- **Generated catalog files:** `README.md` auto-generates its summary and full skills/rules catalog tables between `<!-- auto:summary -->` and `<!-- auto:catalog -->` markers via `scripts/updates-readme.py`. Do not hand-edit generated rows; run the updater instead.
- **Static contracts:** when adding, renaming, or changing modules, functions, types, or boundaries in a code folder (`scripts/`, `docs/`, `tests/`, or any new code folder), update that folder's `aligns-contracts.yaml` in the same PR.
- **Migrations:** prefix new files in `migrations/` with zero-padded ascending numbers (`0002-...sql`), update `PRAGMA user_version`, and verify clean application from version `0` and from the previous schema version.
- **Plugin manifests:** keep versions and metadata synchronized across `.claude-plugin/marketplace.json`, `.claude-plugin/plugin.json`, `.cursor-plugin/plugin.json`, and `gemini-extension.json` when releasing or changing manifest fields.

## Before opening a PR

Run the checks relevant to your changes locally and include their exit statuses in your PR description.

### Always run

```bash
python3 scripts/validates-skills.py
python3 scripts/updates-readme.py verify-catalog
bash -n scripts/installs-skills.sh scripts/resolves-harnesses.sh
```

### When changing skills, rules, or docs generators

Refresh the auto-generated `README.md` catalog and docs data (`docs/_data/`, `docs/llms.txt`, `docs/llms-full.txt`):

```bash
python3 scripts/updates-readme.py generate-catalog
python3 scripts/generates-docs-data.py
```

### When changing scripts or tests

Install the pinned, hash-verified dev toolchain (`requirements-dev.txt`) and run the pytest suite (executes Hypothesis properties, Hypothesis Fuzz, CrossHair symbolic checks, Ruff, Pyright, Bandit, Vulture, `pip-audit`, and `pre-commit` hooks):

```bash
python3 -m pip install --require-hashes -r requirements-dev.txt
python3 -m pytest -v tests/
```

Run an extended adaptive coverage-guided fuzzing campaign with `hypothesis fuzz`:

```bash
hypothesis fuzz --no-dashboard -- tests/test_updates_readme_properties.py
```

Run all configured pre-commit checks directly:

```bash
pre-commit run --all-files
```

### When changing installers

Preview changes without modifying harness directories:

```bash
./scripts/installs-skills.sh --harnesses all --execution-mode preview
```

On Windows (PowerShell):

```powershell
.\scripts\installs-skills.ps1 -Harnesses all -ExecutionMode preview
```

### When changing migrations

Apply the migration sequence in ascending order against a fresh SQLite database (using `sqlite3` or Python's stdlib `sqlite3`) and verify `PRAGMA user_version` and `CHECK` constraints.

## Token-count reference model

`gemini-helium` is the reference model for catalog and `docs/llms.txt` token counts; counts vary by model. Refresh `docs/_token-counts.json` after changing a rule or skill:

```bash
GEMINI_API_KEY=<key> python3 scripts/generates-docs-data.py --refresh-tokens --model gemini-helium
```

Do not commit API keys or fabricate counts when no key is available (`~` estimated counts are used until refreshed).

## PR checklist

### All PRs
- [ ] Keep changes focused, readable, and free of credentials, personal paths, or unrelated edits.
- [ ] `python3 scripts/validates-skills.py` exits `0`.
- [ ] `python3 scripts/updates-readme.py verify-catalog` exits `0`.
- [ ] `bash -n scripts/installs-skills.sh scripts/resolves-harnesses.sh` exits `0`.

### If changing skills or rules
- [ ] Give each file one job with explicit trigger and skip conditions (skills) or observable checks (rules).
- [ ] Keep `SKILL.md` readable under the Coffee Rule (move long examples to `references/`).
- [ ] Accurately disclose any external tools or runtimes invoked.
- [ ] Keep published skill slugs unchanged.
- [ ] Refresh `README.md` (`updates-readme.py generate-catalog`) and `docs/` (`generates-docs-data.py`).

### If changing scripts, tests, docs, migrations, or manifests
- [ ] Keep `scripts/` stdlib-only and verify changes with `python3 -m pytest -v tests/` (and preview mode for installer edits).
- [ ] Update the affected folder's `aligns-contracts.yaml` when interfaces or shapes change.
- [ ] Verify SQL migrations and `PRAGMA user_version` on a fresh database (if changing `migrations/`).
- [ ] Keep plugin and extension manifest versions/fields aligned (if changing manifests).

## License

Submitting a contribution licenses it under [Apache-2.0](LICENSE).
