#!/usr/bin/env python3
"""Update line and token counts in README.md from repository sources."""

from __future__ import annotations

import argparse
import importlib.util
import os
import pathlib
import re
import sys
import tempfile

REPOSITORY_ROOT = pathlib.Path(__file__).resolve().parent.parent
README_PATH = REPOSITORY_ROOT / "README.md"
SUMMARY_PATTERN = re.compile(
    r"\d+ skills?, \d+ lines \(\d+[–-]\d+ each\)"
)
ROW_PATTERN = re.compile(
    r"^(\|\s*\[`([a-z0-9]+(?:-[a-z0-9]+)*)`\]\([^)]+\)\s*\|\s*)"
    r"(\d+)(\s*\|\s*)(~?[\d,]+)(\s*\|.*)$",
    re.MULTILINE,
)


def loaded_generator_module():
    generator_path = pathlib.Path(__file__).resolve().parent / "generates-docs-data.py"
    spec = importlib.util.spec_from_file_location("generates_docs_data", generator_path)
    if (spec is None) or (spec.loader is None):
        raise RuntimeError(
            "Generator module failed to load. "
            "Check that scripts/generates-docs-data.py exists."
        )
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def formatted_token_cell(token_count: int, is_estimated: bool) -> str:
    prefix = "~" if is_estimated else ""
    return f"{prefix}{token_count:,}"


def collected_metrics(
    generator_module,
) -> tuple[list[dict[str, object]], dict[str, dict[str, object]]]:
    validator_module = generator_module.loaded_validator_module()
    cache = generator_module.loaded_token_cache(validator_module)
    rule_items = generator_module.rule_sources(validator_module)
    skill_items = generator_module.skill_sources(validator_module)

    rules = [
        generator_module.entry_payload(item, cache, validator_module)
        for item in rule_items
    ]
    skills = [
        generator_module.entry_payload(item, cache, validator_module)
        for item in skill_items
    ]
    entries = {str(item["name"]): item for item in (rules + skills)}
    return skills, entries


def replaced_readme_text(
    readme_text: str,
    skills: list[dict[str, object]],
    entries: dict[str, dict[str, object]],
    validator_module,
) -> tuple[str, int]:
    updated_text = readme_text
    if skills:
        skill_lines = [int(item["lines"]) for item in skills]
        total_lines = sum(skill_lines)
        label = "skill" if len(skills) == 1 else "skills"
        summary = (
            f"{len(skills)} {label}, {total_lines} lines "
            f"({min(skill_lines)}–{max(skill_lines)} each)"
        )
        updated_text, summary_hits = SUMMARY_PATTERN.subn(summary, updated_text, count=1)
        if summary_hits != 1:
            raise validator_module.Validation_Error(
                "README.md lacks the catalog summary phrase. "
                "Restore the summary line before running updates-readme.py."
            )

    matched_names: list[str] = []

    def replace_row(match: re.Match[str]) -> str:
        name = match.group(2)
        entry = entries.get(name)
        if entry is None:
            return match.group(0)
        matched_names.append(name)
        token_text = formatted_token_cell(int(entry["tokens"]), bool(entry["is_estimated"]))
        return f"{match.group(1)}{int(entry['lines'])}{match.group(4)}{token_text}{match.group(6)}"

    updated_text = ROW_PATTERN.sub(replace_row, updated_text)
    missing_names = sorted(set(entries) - set(matched_names))
    if missing_names:
        missing = ", ".join(missing_names)
        raise validator_module.Validation_Error(
            f"README.md misses catalog rows for: {missing}. "
            "Add the missing rows before running updates-readme.py."
        )
    if len(matched_names) != len(set(matched_names)):
        raise validator_module.Validation_Error(
            "README.md contains duplicate catalog rows. "
            "Keep one row per rule or skill before running updates-readme.py."
        )
    return updated_text, len(matched_names)


def write_text_atomically(
    target_path: pathlib.Path,
    content: str,
    generator_module,
    validator_module,
) -> None:
    if (
        generator_module.has_symlink_in_chain(target_path, REPOSITORY_ROOT)
        or (not generator_module.is_safe_subpath(target_path, REPOSITORY_ROOT))
    ):
        raise validator_module.Validation_Error(
            "README.md uses a symlink or escapes the repository. "
            "Keep README.md as a regular file inside the repository."
        )

    temp_path: pathlib.Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=target_path.parent,
            prefix=f".{target_path.name}.",
            delete=False,
        ) as temp_file:
            temp_path = pathlib.Path(temp_file.name)
            temp_file.write(content)
        os.chmod(temp_path, 0o644)
        os.replace(temp_path, target_path)
    finally:
        if (temp_path is not None) and temp_path.exists():
            temp_path.unlink(missing_ok=True)


def parsed_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify README.md matches current metrics without modifying it.",
    )
    return parser.parse_args()


def main() -> int:
    try:
        args = parsed_arguments()
        generator_module = loaded_generator_module()
        validator_module = generator_module.loaded_validator_module()
        if (
            generator_module.has_symlink_in_chain(README_PATH, REPOSITORY_ROOT)
            or (not README_PATH.is_file())
        ):
            raise validator_module.Validation_Error(
                "README.md is missing or uses a symlink. "
                "Keep README.md as a regular file at the repository root."
            )
        skills, entries = collected_metrics(generator_module)
        original_text = README_PATH.read_bytes().decode("utf-8").replace("\r\n", "\n")
        updated_text, row_count = replaced_readme_text(
            original_text,
            skills,
            entries,
            validator_module,
        )
        if args.check:
            if updated_text != original_text:
                print(
                    "README.md metrics are out of date. "
                    "Run python3 scripts/updates-readme.py to refresh them.",
                    file=sys.stderr,
                )
                return 1
            print(f"README.md is up to date ({row_count} entries checked)")
            return 0
        if updated_text != original_text:
            write_text_atomically(README_PATH, updated_text, generator_module, validator_module)
            print(f"Updated README.md metrics for {row_count} entries")
            return 0
        print(f"README.md metrics already match ({row_count} entries checked)")
        return 0
    except Exception as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
