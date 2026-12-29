"""Configure Hypothesis profiles and isolated repository helpers."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import pathlib
import sys
import types

import hypothesis

REPOSITORY_ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPTS_ROOT = REPOSITORY_ROOT / "scripts"
TESTS_ROOT = pathlib.Path(__file__).resolve().parent

for search_root in (str(SCRIPTS_ROOT), str(TESTS_ROOT)):
    if search_root not in sys.path:
        sys.path.insert(0, search_root)

hypothesis.settings.register_profile(
    "default",
    max_examples=100,
    deadline=None,
)
hypothesis.settings.register_profile(
    "hypofuzz",
    backend="hypofuzz",
    max_examples=100,
    deadline=None,
)
hypothesis.settings.register_profile(
    "crosshair",
    backend="crosshair",
    max_examples=25,
    deadline=None,
)


def created_sample_repo(
    root: pathlib.Path,
    skills: list[tuple[str, str, str]],
    rules: list[tuple[str, str, str]],
    readme_text: str,
    cached_tokens: dict[str, int] | None = None,
) -> pathlib.Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / "README.md").write_text(readme_text, encoding="utf-8")

    counts: dict[str, dict[str, object]] = {}
    for name, description, body in skills:
        skill_dir = root / "skills" / name
        skill_dir.mkdir(parents=True, exist_ok=True)
        content = (
            f"---\nname: {name}\ndescription: {description}\n"
            f"license: Apache-2.0\nmetadata:\n  author: tester\n---\n\n{body}\n"
        )
        skill_file = skill_dir / "SKILL.md"
        skill_file.write_text(content, encoding="utf-8")
        rel_path = f"skills/{name}/SKILL.md"
        if (cached_tokens is not None) and (rel_path in cached_tokens):
            digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
            counts[rel_path] = {"sha256": digest, "tokens": cached_tokens[rel_path]}

    for name, description, body in rules:
        rules_dir = root / "rules"
        rules_dir.mkdir(parents=True, exist_ok=True)
        content = f"---\ndescription: {description}\n---\n\n{body}\n"
        rule_file = rules_dir / f"{name}.md"
        rule_file.write_text(content, encoding="utf-8")
        rel_path = f"rules/{name}.md"
        if (cached_tokens is not None) and (rel_path in cached_tokens):
            digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
            counts[rel_path] = {"sha256": digest, "tokens": cached_tokens[rel_path]}

    if cached_tokens is not None:
        docs_dir = root / "docs"
        docs_dir.mkdir(parents=True, exist_ok=True)
        (docs_dir / "_token-counts.json").write_text(
            json.dumps({"counts": counts}, indent=2) + "\n",
            encoding="utf-8",
        )
    return root


def loaded_updater_module() -> types.ModuleType:
    module_name = "updates_readme_cli"
    if module_name in sys.modules:
        return sys.modules[module_name]
    script_path = SCRIPTS_ROOT / "updates-readme.py"
    spec = importlib.util.spec_from_file_location(module_name, script_path)
    if (spec is None) or (spec.loader is None):
        raise RuntimeError("Failed to load scripts/updates-readme.py.")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module
