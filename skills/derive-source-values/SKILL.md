---
name: derive-source-values
description: Derive data from one canonical source—filesystems, JSON/TOML/YAML, databases, or build-time manifests; never hardcode lists, registries, configs, or duplicate literals. Use for hand-maintained copies. Skip one-off constants, test fixtures, migrations; for cross-service wire schemas, use verify-boundary-contracts.
license: Apache-2.0
metadata:
  author: ez-minzel
  author-url: https://github.com/ez-minzel
  repository: https://github.com/ez-minzel/llm-microskills
  version: "1.0.0"
---

Active callers share environment-dependent or external data; derive it from one canonical source: at runtime, scan directories, read JSON/TOML/YAML or manifests, or query databases; at build time, generate. Load it; delete hardcoded copies. Inline one-off constants; keep protocol literals, scalars (`0`, `1`, `-1`), migrations, test fixtures; skip config frameworks. Parse and validate schemas (`json.loads` rejecting `NaN`/`Infinity`, `tomllib`, `yaml.safe_load`, or Standard Schema, Zod, Valibot, Pydantic, or `jsonschema` with `FormatChecker`); reject invalid shapes. For secure file I/O, resolve paths under the allowed root (prefer `openat2`/`os.Root` or `O_NOFOLLOW`); reject symlinks and path traversal, cap recursion depth, ignore symlink loops. Write artifacts atomically: create then rename a same-directory temp file. Explain missing required files or secrets, and failed lookups; never silently fall back (`catch { return [] }`, `env.SECRET || "dev"`). Verify: grep duplicate literals, fail on invalid canonical sources, confirm editing the source changes output without code edits.
