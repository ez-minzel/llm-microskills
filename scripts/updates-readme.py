#!/usr/bin/env python3
"""Update paired auto-comment metric slots in README.md from repository sources."""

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
OPEN_MARKER_PREFIX = "<!-- auto:"
CLOSE_MARKER = "<!-- /auto -->"
MARKER_PATTERN = re.compile(
    r"(<!-- auto:([a-z0-9._-]+) -->)(.*?)(<!-- /auto -->)",
    re.DOTALL,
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


def collected_slot_values(generator_module) -> dict[str, str]:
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

    slots: dict[str, str] = {}
    if skills:
        skill_lines = [int(item["lines"]) for item in skills]
        label = "skill" if len(skills) == 1 else "skills"
        slots["summary"] = (
            f"{len(skills)} {label}, {sum(skill_lines)} lines "
            f"({min(skill_lines)}–{max(skill_lines)} each)"
        )

    for group_name, entries in (("rules", rules), ("skills", skills)):
        for entry in entries:
            name = str(entry["name"])
            slots[f"{group_name}.{name}.lines"] = str(int(entry["lines"]))
            slots[f"{group_name}.{name}.tokens"] = formatted_token_cell(
                int(entry["tokens"]),
                bool(entry["is_estimated"]),
            )
    return slots


def replaced_readme_text(
    readme_text: str,
    slot_values: dict[str, str],
    validator_module,
) -> tuple[str, int]:
    open_count = readme_text.count(OPEN_MARKER_PREFIX)
    close_count = readme_text.count(CLOSE_MARKER)
    matches = list(MARKER_PATTERN.finditer(readme_text))
    if (open_count != close_count) or (len(matches) != open_count):
        raise validator_module.Validation_Error(
            "README.md holds malformed or unclosed auto markers. "
            "Pair every <!-- auto:KEY --> with <!-- /auto -->."
        )

    seen_keys: list[str] = []
    unknown_keys: list[str] = []

    def replace_slot(match: re.Match[str]) -> str:
        key = match.group(2)
        seen_keys.append(key)
        if key not in slot_values:
            unknown_keys.append(key)
            return match.group(0)
        return f"{match.group(1)}{slot_values[key]}{match.group(4)}"

    updated_text = MARKER_PATTERN.sub(replace_slot, readme_text)
    if unknown_keys:
        unknown = ", ".join(sorted(set(unknown_keys)))
        raise validator_module.Validation_Error(
            f"README.md contains unknown auto markers: {unknown}. "
            "Remove obsolete markers or add their source entries."
        )
    if len(seen_keys) != len(set(seen_keys)):
        raise validator_module.Validation_Error(
            "README.md contains duplicate auto markers. "
            "Keep one paired marker per metric key."
        )

    missing_keys = sorted(set(slot_values) - set(seen_keys))
    if missing_keys:
        missing = ", ".join(missing_keys)
        raise validator_module.Validation_Error(
            f"README.md misses auto markers: {missing}. "
            "Add paired <!-- auto:KEY --><!-- /auto --> markers for each entry."
        )
    return updated_text, len(seen_keys)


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
        help="Verify README.md markers match current metrics without modifying it.",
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
        slot_values = collected_slot_values(generator_module)
        original_text = README_PATH.read_bytes().decode("utf-8").replace("\r\n", "\n")
        updated_text, slot_count = replaced_readme_text(
            original_text,
            slot_values,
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
            print(f"README.md is up to date ({slot_count} markers checked)")
            return 0
        if updated_text != original_text:
            write_text_atomically(README_PATH, updated_text, generator_module, validator_module)
            print(f"Updated README.md metrics for {slot_count} markers")
            return 0
        print(f"README.md metrics already match ({slot_count} markers checked)")
        return 0
    except Exception as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
