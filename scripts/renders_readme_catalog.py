# We used snake_case here so scripts and tests import this module directly.
"""Render README catalog sections and replace paired auto markers."""

from __future__ import annotations

import dataclasses
import re

OPEN_MARKER_PREFIX = "<!-- auto:"
OPEN_MARKER_SUFFIX = " -->"
CLOSE_MARKER = "<!-- /auto -->"
MARKER_KEY_CHARS = frozenset("abcdefghijklmnopqrstuvwxyz0123456789._-")
MAXIMUM_KEY_LENGTH = 128
MAXIMUM_NAME_LENGTH = 64
NAME_PATTERN = re.compile(r"\A[a-z0-9]+(?:-[a-z0-9]+)*\Z")
PATH_SEGMENT_PATTERN = re.compile(r"\A[A-Za-z0-9._-]+\Z")
ANSI_ESCAPE_PATTERN = re.compile(
    r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(?:\x07|\x1b\\)|[@-Z\\-_])"
)
WHITESPACE_PATTERN = re.compile(r"[\t\n\r\x0b\x0c\x85\u2028\u2029]+")
PIPE_RUN_PATTERN = re.compile(r"(\\*)(\|)")
EMPTY_SECTION_NOTE = "No entries currently published."


class Catalog_Error(ValueError):
    """Represent a README catalog or marker invariant break."""


@dataclasses.dataclass(frozen=True)
class Catalog_Entry:
    name: str
    relative_path: str
    description: str
    lines: int
    tokens: int
    is_estimated: bool


@dataclasses.dataclass(frozen=True)
class Section_Spec:
    singular_title: str
    plural_title: str
    singular_noun: str
    plural_noun: str
    column_label: str
    intro_text: str


@dataclasses.dataclass(frozen=True)
class Marker_Span:
    body_start: int
    key: str
    close_index: int


DROP_IN_SECTION = Section_Spec(
    singular_title="Drop-in microskills",
    plural_title="Drop-in microskills",
    singular_noun="skill",
    plural_noun="skills",
    column_label="Skill",
    intro_text="They create no repository files; pick only the failure mode to patch.",
)
OPT_IN_SECTION = Section_Spec(
    singular_title="Opt-in repository convention",
    plural_title="Opt-in repository convention",
    singular_noun="skill",
    plural_noun="skills",
    column_label="Skill",
    intro_text="Install separately only for per-folder static contract files.",
)
RULES_SECTION = Section_Spec(
    singular_title="Always-on rule",
    plural_title="Always-on rules",
    singular_noun="rule",
    plural_noun="rules",
    column_label="Rule",
    intro_text="Always-on rules load every session; skills load only when invoked.",
)


def is_non_negative_int(value: object) -> bool:
    return isinstance(value, int) and (not isinstance(value, bool)) and (value >= 0)


def is_valid_marker_key(key: str) -> bool:
    if (not key) or (len(key) > MAXIMUM_KEY_LENGTH):
        return False
    return all(character in MARKER_KEY_CHARS for character in key)


def is_valid_entry_name(entry_name: str) -> bool:
    if (not entry_name) or (len(entry_name) > MAXIMUM_NAME_LENGTH):
        return False
    return bool(NAME_PATTERN.fullmatch(entry_name))


def is_valid_relative_path(relative_path: str) -> bool:
    if (not relative_path) or relative_path.startswith("/") or relative_path.endswith("/"):
        return False
    for segment in relative_path.split("/"):
        if (segment in ("", ".", "..")) or (not PATH_SEGMENT_PATTERN.fullmatch(segment)):
            return False
    return True


def sanitized_terminal_text(raw_text: str) -> str:
    stripped = WHITESPACE_PATTERN.sub(" ", ANSI_ESCAPE_PATTERN.sub("", raw_text))
    cleaned = [
        " " if ((ord(ch) < 32) or (127 <= ord(ch) <= 159)) else ch
        for ch in stripped
    ]
    return "".join(cleaned).strip()


def pluralized_label(count: int, singular: str, plural: str) -> str:
    if not is_non_negative_int(count):
        raise Catalog_Error(
            "Count metric holds a negative or non-integer value. "
            "Supply a non-negative integer count."
        )
    noun = singular if (count == 1) else plural
    return f"{count} {noun}"


def formatted_token_cell(token_count: int, is_estimated: bool) -> str:
    if not is_non_negative_int(token_count):
        raise Catalog_Error(
            "Token count holds a negative or non-integer value. "
            "Supply a non-negative integer token count."
        )
    if not isinstance(is_estimated, bool):
        raise Catalog_Error(
            "Estimation flag holds a non-boolean value. "
            "Pass a boolean estimation flag."
        )
    prefix = "~" if is_estimated else ""
    return f"{prefix}{token_count:,}"


def escaped_table_cell(raw_text: str) -> str:
    stripped = ANSI_ESCAPE_PATTERN.sub("", raw_text)
    single_line = WHITESPACE_PATTERN.sub(" ", stripped)
    filtered = "".join(
        ch for ch in single_line if (ord(ch) >= 32) and (not (127 <= ord(ch) <= 159))
    ).strip()
    if not filtered:
        raise Catalog_Error(
            "Catalog description holds no visible text. "
            "Provide a non-empty description in YAML frontmatter."
        )

    # We escaped comment tags after control stripping so split tags cannot bypass checks.
    safe_html = filtered.replace("<!--", "&lt;!--").replace("-->", "--&gt;")
    return PIPE_RUN_PATTERN.sub(
        lambda match: match.group(1) + ("\\|" if ((len(match.group(1)) % 2) == 0) else "|"),
        safe_html,
    )


def validated_catalog_entry(entry: Catalog_Entry) -> Catalog_Entry:
    if not is_valid_entry_name(entry.name):
        raise Catalog_Error(
            f"Catalog entry '{sanitized_terminal_text(entry.name)}' breaks kebab-case rules. "
            "Use lowercase alphanumeric words joined by single hyphens."
        )
    if not is_valid_relative_path(entry.relative_path):
        raise Catalog_Error(
            f"Catalog entry '{entry.name}' points to an invalid path. "
            "Use a normalized repository-relative path."
        )
    if not is_non_negative_int(entry.lines):
        raise Catalog_Error(
            f"Catalog entry '{entry.name}' carries an invalid line count. "
            "Provide a non-negative integer line count."
        )
    formatted_token_cell(entry.tokens, entry.is_estimated)
    escaped_table_cell(entry.description)
    return entry


def sorted_catalog_entries(entries: list[Catalog_Entry]) -> list[Catalog_Entry]:
    validated: list[Catalog_Entry] = []
    seen_names: set[str] = set()
    for entry in entries:
        checked = validated_catalog_entry(entry)
        if checked.name in seen_names:
            raise Catalog_Error(
                f"Catalog group contains duplicate entry '{checked.name}'. "
                "Keep every entry name unique within its catalog group."
            )
        seen_names.add(checked.name)
        validated.append(checked)
    return sorted(validated, key=lambda item: (-item.lines, item.name))


def rendered_catalog_row(entry: Catalog_Entry) -> str:
    checked = validated_catalog_entry(entry)
    token_cell = formatted_token_cell(checked.tokens, checked.is_estimated)
    purpose_cell = escaped_table_cell(checked.description)
    return (
        f"| [`{checked.name}`]({checked.relative_path}) | "
        f"{checked.lines} | {token_cell} | {purpose_cell} |"
    )


def rendered_catalog_section(
    section_spec: Section_Spec,
    entries: list[Catalog_Entry],
) -> str:
    ordered = sorted_catalog_entries(entries)
    title = section_spec.singular_title if (len(ordered) == 1) else section_spec.plural_title
    count_label = pluralized_label(
        len(ordered),
        section_spec.singular_noun,
        section_spec.plural_noun,
    )

    lines = [f"### {title} ({count_label})", "", section_spec.intro_text, ""]
    if not ordered:
        lines.append(EMPTY_SECTION_NOTE)
        return "\n".join(lines)

    lines.append(f"| {section_spec.column_label} | Lines | Tokens | Purpose |")
    lines.append("| :--- | ---: | ---: | :--- |")
    lines.extend(rendered_catalog_row(entry) for entry in ordered)
    return "\n".join(lines)


def formatted_summary(
    rules: list[Catalog_Entry],
    skills: list[Catalog_Entry],
) -> str:
    ordered_rules = sorted_catalog_entries(rules)
    ordered_skills = sorted_catalog_entries(skills)
    parts: list[str] = []

    if ordered_skills:
        skill_lines = [entry.lines for entry in ordered_skills]
        label = pluralized_label(len(ordered_skills), "skill", "skills")
        parts.append(
            f"{label} ({sum(skill_lines)} lines, {min(skill_lines)}–{max(skill_lines)} each)"
        )
    if ordered_rules:
        rule_lines = sum(entry.lines for entry in ordered_rules)
        label = pluralized_label(len(ordered_rules), "rule", "rules")
        parts.append(f"{label} ({rule_lines} lines)")
    return " and ".join(parts) if parts else "0 skills and 0 rules"


def rendered_catalog(
    rules: list[Catalog_Entry],
    skills: list[Catalog_Entry],
    opt_in_names: frozenset[str],
) -> str:
    ordered_skills = sorted_catalog_entries(skills)
    drop_in = [entry for entry in ordered_skills if entry.name not in opt_in_names]
    opt_in = [entry for entry in ordered_skills if entry.name in opt_in_names]
    sections = [
        rendered_catalog_section(DROP_IN_SECTION, drop_in),
        rendered_catalog_section(OPT_IN_SECTION, opt_in),
        rendered_catalog_section(RULES_SECTION, rules),
    ]
    return "\n" + "\n\n".join(sections) + "\n"


def validated_slot_values(slot_values: dict[str, str]) -> None:
    for key, value in slot_values.items():
        if not is_valid_marker_key(key):
            raise Catalog_Error(
                f"Auto marker key '{sanitized_terminal_text(key)}' violates key rules. "
                "Use lowercase alphanumeric, dot, underscore, or hyphen characters."
            )
        if (OPEN_MARKER_PREFIX in value) or (CLOSE_MARKER in value):
            raise Catalog_Error(
                f"Rendered slot '{key}' contains raw auto marker tags. "
                "Escape comment delimiters before writing slot content."
            )


def next_marker_span(readme_text: str, cursor: int) -> Marker_Span | None:
    open_index = readme_text.find(OPEN_MARKER_PREFIX, cursor)
    close_index = readme_text.find(CLOSE_MARKER, cursor)
    if (open_index == -1) and (close_index == -1):
        return None
    if (close_index != -1) and ((open_index == -1) or (close_index < open_index)):
        raise Catalog_Error(
            "README holds an unmatched closing auto marker. "
            "Pair every '<!-- auto:KEY -->' with '<!-- /auto -->'."
        )

    key_start = open_index + len(OPEN_MARKER_PREFIX)
    header_end = readme_text.find(OPEN_MARKER_SUFFIX, key_start)
    if header_end == -1:
        raise Catalog_Error(
            "README holds an unclosed opening auto marker. "
            "Close every opening marker with ' -->'."
        )

    key = readme_text[key_start:header_end]
    if not is_valid_marker_key(key):
        raise Catalog_Error(
            "README holds an invalid auto marker key. "
            "Use lowercase alphanumeric, dot, underscore, or hyphen characters."
        )

    body_start = header_end + len(OPEN_MARKER_SUFFIX)
    next_close = readme_text.find(CLOSE_MARKER, body_start)
    if next_close == -1:
        raise Catalog_Error(
            f"README misses a closing marker for '{key}'. "
            "Append '<!-- /auto -->' after the marker body."
        )

    if readme_text.find(OPEN_MARKER_PREFIX, body_start, next_close) != -1:
        raise Catalog_Error(
            f"README nests another auto marker inside '{key}'. "
            "Close each marker before opening the next one."
        )
    return Marker_Span(body_start=body_start, key=key, close_index=next_close)


def verified_marker_coverage(
    slot_values: dict[str, str],
    seen_keys: list[str],
    unknown_keys: list[str],
) -> None:
    if unknown_keys:
        unknown = ", ".join(sorted(set(unknown_keys)))
        raise Catalog_Error(
            f"README contains unknown auto markers: {unknown}. "
            "Remove obsolete markers or supply their source slots."
        )
    if len(seen_keys) != len(set(seen_keys)):
        raise Catalog_Error(
            "README contains duplicate auto markers. "
            "Keep one paired marker for each slot key."
        )
    missing_keys = sorted(set(slot_values) - set(seen_keys))
    if missing_keys:
        missing = ", ".join(missing_keys)
        raise Catalog_Error(
            f"README misses required auto markers: {missing}. "
            "Add paired '<!-- auto:KEY --><!-- /auto -->' markers."
        )


def replaced_readme_text(
    readme_text: str,
    slot_values: dict[str, str],
) -> tuple[str, list[str]]:
    validated_slot_values(slot_values)
    chunks: list[str] = []
    seen_keys: list[str] = []
    unknown_keys: list[str] = []
    cursor = 0

    while True:
        span = next_marker_span(readme_text, cursor)
        if span is None:
            chunks.append(readme_text[cursor:])
            break
        chunks.append(readme_text[cursor:span.body_start])
        seen_keys.append(span.key)
        if span.key not in slot_values:
            unknown_keys.append(span.key)
            chunks.append(readme_text[span.body_start:span.close_index])
        else:
            chunks.append(slot_values[span.key])
        chunks.append(CLOSE_MARKER)
        cursor = span.close_index + len(CLOSE_MARKER)

    verified_marker_coverage(slot_values, seen_keys, unknown_keys)
    return "".join(chunks), seen_keys
