#!/usr/bin/env python3
"""Validate all skills in llm-microskills against the Agent Skills schema."""

from __future__ import annotations

import dataclasses
import pathlib
import re
import sys

REPOSITORY_ROOT = pathlib.Path(__file__).resolve().parent.parent
SKILLS_ROOT = REPOSITORY_ROOT / "skills"
NAME_PATTERN = re.compile(r"\A[a-z0-9]+(?:-[a-z0-9]+)*\Z")
FRONTMATTER_KEY_PATTERN = re.compile(r"\A[A-Za-z0-9_-]+\Z")
FORBIDDEN_LINEBREAKS = ("\u2028", "\u2029", "\x85", "\x0b", "\x0c")
ALLOWED_SKILL_FILES = frozenset({"SKILL.md", "references"})
MAXIMUM_NAME_LENGTH = 64
MAXIMUM_DESCRIPTION_LENGTH = 1024
MAXIMUM_LICENSE_LENGTH = 256


class Validation_Error(Exception):
    """Represent a schema invariant break."""


@dataclasses.dataclass(frozen=True)
class Skill_Metadata:
    name: str
    description: str
    license: str
    metadata: dict[str, str]
    body: str


def unquoted_value(raw_value: str, key_name: str) -> str:
    value = raw_value.strip()
    if not value:
        return ""

    if value[0] in ('"', "'"):
        quote = value[0]
        if (len(value) < 2) or (value[-1] != quote):
            raise Validation_Error(
                f"Frontmatter field '{key_name}' holds an unclosed or mismatched quote. "
                "Wrap the value in matching quotes."
            )
        value = value[1:-1].strip()
    elif value[-1] in ('"', "'"):
        raise Validation_Error(
            f"Frontmatter field '{key_name}' holds an unmatched closing quote. "
            "Wrap the value in matching quotes."
        )

    if any(ch in value for ch in FORBIDDEN_LINEBREAKS):
        raise Validation_Error(
            f"Frontmatter field '{key_name}' contains a forbidden line separator. "
            "Keep the field on a single line."
        )

    if "\x00" in value:
        raise Validation_Error(
            f"Frontmatter field '{key_name}' contains a NUL byte. "
            "Remove control characters from frontmatter values."
        )

    return value


def parsed_frontmatter(raw_text: str) -> Skill_Metadata:
    normalized_text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    if not normalized_text.startswith("---\n"):
        raise Validation_Error(
            "Skill manifest misses opening YAML frontmatter. "
            "Add leading triple-dash delimiters."
        )

    sections = normalized_text.split("\n---\n", 1)
    if len(sections) != 2:
        raise Validation_Error(
            "Skill manifest misses closing YAML frontmatter. "
            "Add a closing triple-dash delimiter."
        )

    top_entries, nested_metadata = parsed_frontmatter_block(sections[0][4:])
    return Skill_Metadata(
        name=top_entries.get("name", ""),
        description=top_entries.get("description", ""),
        license=top_entries.get("license", ""),
        metadata=nested_metadata,
        body=sections[1].strip(),
    )


def parsed_frontmatter_block(block: str) -> tuple[dict[str, str], dict[str, str]]:
    top_entries: dict[str, str] = {}
    nested_metadata: dict[str, str] = {}
    seen_top_keys: set[str] = set()
    active_section = ""

    for line in block.split("\n"):
        stripped_line = line.strip()
        if (not stripped_line) or stripped_line.startswith("#"):
            continue
        if any(ch in line for ch in FORBIDDEN_LINEBREAKS):
            raise Validation_Error(
                "Frontmatter line contains a forbidden Unicode line separator. "
                "Use standard ASCII newlines between fields."
            )
        if "\x00" in line:
            raise Validation_Error(
                "Frontmatter line contains a NUL byte. "
                "Remove control characters from frontmatter lines."
            )
        if ":" not in line:
            raise Validation_Error(
                "Frontmatter line lacks a key-value separator. "
                "Format each entry as key: value."
            )
        is_indented = line.startswith((" ", "\t"))
        key, raw_value = line.split(":", 1)
        clean_key = key.strip()
        if not FRONTMATTER_KEY_PATTERN.fullmatch(clean_key):
            raise Validation_Error(
                f"Frontmatter key '{clean_key}' is empty or uses invalid characters. "
                "Use alphanumeric, underscore, or hyphen characters for keys."
            )
        clean_value = unquoted_value(raw_value, clean_key)

        if is_indented:
            if active_section != "metadata":
                raise Validation_Error(
                    f"Frontmatter field '{clean_key}' uses unexpected indentation. "
                    "Indent fields only beneath the metadata section."
                )
            if clean_key in nested_metadata:
                raise Validation_Error(
                    f"Frontmatter metadata key '{clean_key}' appears more than once. "
                    "Keep each metadata key unique."
                )
            nested_metadata[clean_key] = clean_value
            continue

        if clean_key in seen_top_keys:
            raise Validation_Error(
                f"Frontmatter key '{clean_key}' appears more than once. "
                "Keep each top-level key unique."
            )
        seen_top_keys.add(clean_key)

        if (not clean_value) and (clean_key == "metadata"):
            active_section = "metadata"
            continue

        active_section = ""
        top_entries[clean_key] = clean_value

    return top_entries, nested_metadata


def is_valid_name(skill_name: str) -> bool:
    has_valid_pattern = bool(NAME_PATTERN.fullmatch(skill_name))
    has_valid_length = len(skill_name) <= MAXIMUM_NAME_LENGTH
    return has_valid_pattern and has_valid_length


def is_valid_description(description: str) -> bool:
    return bool(description.strip()) and (len(description) <= MAXIMUM_DESCRIPTION_LENGTH)


def is_within_skills_root(candidate: pathlib.Path, skills_root: pathlib.Path) -> bool:
    try:
        candidate.resolve().relative_to(skills_root.resolve())
        return True
    except ValueError:
        return False


def collected_reference_issues(
    skill_directory: pathlib.Path,
    skills_root: pathlib.Path,
) -> list[str]:
    references_dir = skill_directory / "references"
    if not references_dir.exists() and (not references_dir.is_symlink()):
        return []

    if references_dir.is_symlink() or (
        not is_within_skills_root(references_dir, skills_root)
    ):
        return [
            f"Directory '{skill_directory.name}/references' uses a symlink or escapes skills/. "
            "Store references/ as a regular directory inside the skill folder."
        ]

    if not references_dir.is_dir():
        return [
            f"Entry '{skill_directory.name}/references' is not a directory. "
            "Store reference files inside a regular references/ directory."
        ]

    issues: list[str] = []
    pending_dirs = [references_dir]
    while pending_dirs:
        current_dir = pending_dirs.pop()
        for entry in sorted(current_dir.iterdir()):
            relative_path = entry.relative_to(skills_root)
            if entry.is_symlink() or (
                not is_within_skills_root(entry, skills_root)
            ):
                issues.append(
                    f"Reference entry '{relative_path}' uses a symlink or escapes skills/. "
                    "Store reference entries as regular files or directories."
                )
                continue
            if entry.is_dir():
                pending_dirs.append(entry)

    return issues


def validate_skill_directory(skill_directory: pathlib.Path) -> list[str]:
    skills_root = skill_directory.parent
    if skill_directory.is_symlink() or (
        not is_within_skills_root(skill_directory, skills_root)
    ):
        return [
            f"Directory '{skill_directory.name}' uses a symlink or escapes skills/. "
            "Store each skill as a regular folder directly inside skills/."
        ]

    manifest_file = skill_directory / "SKILL.md"
    if manifest_file.is_symlink() or (
        not is_within_skills_root(manifest_file, skills_root)
    ):
        return [
            f"Manifest '{skill_directory.name}/SKILL.md' uses a symlink or escapes skills/. "
            "Store SKILL.md as a regular file inside the skill folder."
        ]

    if not manifest_file.is_file():
        return [
            f"Directory '{skill_directory.name}' lacks SKILL.md. "
            "Add a SKILL.md manifest inside the folder."
        ]

    extra_entries = sorted(
        entry.name
        for entry in skill_directory.iterdir()
        if entry.name not in ALLOWED_SKILL_FILES
    )
    if extra_entries:
        extras = ", ".join(extra_entries)
        return [
            f"Directory '{skill_directory.name}' contains unexpected entries: {extras}. "
            "Keep only SKILL.md and optional references/ inside each microskill folder."
        ]

    reference_issues = collected_reference_issues(skill_directory, skills_root)
    if reference_issues:
        return reference_issues

    try:
        raw_text = manifest_file.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError) as error:
        return [
            f"Manifest '{skill_directory.name}/SKILL.md' failed UTF-8 decoding ({error}). "
            "Save the file as valid UTF-8 text."
        ]

    try:
        metadata = parsed_frontmatter(raw_text)
    except Validation_Error as error:
        return [str(error)]

    return collected_metadata_issues(skill_directory.name, metadata)


def collected_metadata_issues(
    directory_name: str,
    skill_metadata: Skill_Metadata,
) -> list[str]:
    issues: list[str] = []

    if skill_metadata.name != directory_name:
        issues.append(
            f"Manifest name '{skill_metadata.name}' differs from folder "
            f"'{directory_name}'. Align the frontmatter name with the folder."
        )

    if not is_valid_name(skill_metadata.name):
        issues.append(
            f"Skill name '{skill_metadata.name}' breaks kebab-case rules. "
            "Use lowercase alphanumeric words joined by single hyphens."
        )

    if not is_valid_description(skill_metadata.description):
        issues.append(
            f"Skill '{directory_name}' lacks a valid description. "
            "Provide a description between 1 and 1024 characters."
        )

    if (not skill_metadata.license) or (
        len(skill_metadata.license) > MAXIMUM_LICENSE_LENGTH
    ):
        issues.append(
            f"Skill '{directory_name}' lacks a valid license declaration. "
            "Add a license up to 256 characters such as license: Apache-2.0."
        )

    if not skill_metadata.metadata.get("author"):
        issues.append(
            f"Skill '{directory_name}' lacks author metadata. "
            "Add metadata.author to the YAML frontmatter."
        )

    if not skill_metadata.body:
        issues.append(
            f"Skill '{directory_name}' holds an empty body. "
            "Add actionable instructions after the frontmatter."
        )

    return issues


def validate_repository() -> int:
    if SKILLS_ROOT.is_symlink() or (
        not SKILLS_ROOT.exists()
    ) or (not SKILLS_ROOT.is_dir()) or (
        not is_within_skills_root(SKILLS_ROOT, REPOSITORY_ROOT)
    ):
        print(
            "Skills directory is missing, symlinked, or escapes the repository. "
            "Store skills/ as a regular directory inside the repository.",
            file=sys.stderr,
        )
        return 1

    entries = sorted(SKILLS_ROOT.iterdir())
    issues: list[str] = []
    skill_directories: list[pathlib.Path] = []
    for entry in entries:
        if entry.is_symlink():
            issues.append(
                f"Entry '{entry.name}' in skills/ uses a symlink. "
                "Store each skill as a regular folder directly inside skills/."
            )
            continue
        if not entry.is_dir():
            issues.append(
                f"Entry '{entry.name}' in skills/ is not a directory. "
                "Remove stray files directly under skills/."
            )
            continue
        skill_directories.append(entry)

    if (not skill_directories) and (not issues):
        print(
            "Skills directory contains zero skill folders. "
            "Create at least one skill directory under skills/.",
            file=sys.stderr,
        )
        return 1

    for skill_directory in skill_directories:
        issues.extend(validate_skill_directory(skill_directory))

    if issues:
        for issue in issues:
            print(issue, file=sys.stderr)
        return 1

    skill_names = ", ".join(entry.name for entry in skill_directories)
    print(f"Validated {len(skill_directories)} microskills: {skill_names}")
    return 0


if __name__ == "__main__":
    raise SystemExit(validate_repository())
