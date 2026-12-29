# We used snake_case here so scripts import this module directly.
"""Generate docs/llms.txt and docs/llms-full.txt from catalog entries."""

from __future__ import annotations

import os
import pathlib
import re
import tempfile

REFERENCE_MODEL = "gemini-helium"
CATALOG_URL = "https://ez-minzel.github.io/llm-microskills/"
LLMS_INDEX_URL = f"{CATALOG_URL}llms.txt"
LLMS_FULL_URL = f"{CATALOG_URL}llms-full.txt"
REPOSITORY_URL = "https://github.com/ez-minzel/llm-microskills"
BLOB_BASE = f"{REPOSITORY_URL}/blob/main"
OPT_IN_SKILLS = frozenset({"align-contracts"})
BACKTICK_RUN_PATTERN = re.compile(r"`+")

DOCUMENTATION_LINKS = (
    ("README", "README.md", "Installation options, harness support, and catalog overview."),
    ("SECURITY", "SECURITY.md", "Audit steps, network behavior, and vulnerability reporting."),
    ("CONTRIBUTING", "CONTRIBUTING.md", "Size guidelines and validator checks."),
    ("CHANGELOG", "CHANGELOG.md", "Release history linked to commits."),
    ("LICENSE", "LICENSE", "Apache-2.0 License."),
)


def integer_field(entry: dict[str, object], key: str) -> int:
    value = entry[key]
    if isinstance(value, bool) or (not isinstance(value, int)):
        raise TypeError(
            f"Catalog entry field '{key}' holds a non-integer value. "
            "Pass integer metrics when rendering llms documentation."
        )
    return value


def formatted_tokens(entry: dict[str, object]) -> str:
    prefix = "~" if bool(entry["is_estimated"]) else ""
    return f"{prefix}{integer_field(entry, 'tokens')} tokens"


def formatted_summary(
    rules: list[dict[str, object]],
    skills: list[dict[str, object]],
) -> str:
    rule_word = "rule" if len(rules) == 1 else "rules"
    skill_word = "Agent Skill" if len(skills) == 1 else "Agent Skills"

    parts: list[str] = []
    if skills:
        skill_lines = [integer_field(item, "lines") for item in skills]
        parts.append(
            f"{len(skills)} {skill_word} "
            f"({sum(skill_lines)} lines total, {min(skill_lines)}–{max(skill_lines)} each)"
        )
    if rules:
        rule_lines = sum(integer_field(item, "lines") for item in rules)
        parts.append(f"{len(rules)} always-on {rule_word} ({rule_lines} lines)")
    return " and ".join(parts)


def formatted_item_line(entry: dict[str, object]) -> str:
    name = str(entry["name"])
    url = str(entry["url"])
    line_count = integer_field(entry, "lines")
    token_text = formatted_tokens(entry)
    description = str(entry["description"])
    return f"- [{name}]({url}) ({line_count} lines, {token_text}): {description}"


def sorted_entries(
    entries: list[dict[str, object]],
) -> list[dict[str, object]]:
    return sorted(
        entries,
        key=lambda item: (-integer_field(item, "lines"), str(item["name"])),
    )


def split_skills(
    skills: list[dict[str, object]],
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    drop_in = [item for item in skills if str(item["name"]) not in OPT_IN_SKILLS]
    opt_in = [item for item in skills if str(item["name"]) in OPT_IN_SKILLS]
    return sorted_entries(drop_in), sorted_entries(opt_in)


def rendered_llms_index(
    rules: list[dict[str, object]],
    skills: list[dict[str, object]],
) -> str:
    drop_in, opt_in = split_skills(skills)
    ordered_rules = sorted_entries(rules)
    has_estimated = any(bool(item["is_estimated"]) for item in (rules + skills))
    summary = formatted_summary(rules, skills)

    token_note = (
        f"Token counts are cached in `docs/_token-counts.json` from the Gemini "
        f"`countTokens` API (`{REFERENCE_MODEL}`); counts vary by model."
    )
    if has_estimated:
        token_note = (
            f"Token counts are cached in `docs/_token-counts.json` from the Gemini "
            f"`countTokens` API (`{REFERENCE_MODEL}`); `~` marks estimated counts "
            f"(`bytes / 4`) pending cache refresh, and counts vary by model."
        )

    lines = [
        "# LLM Microskills",
        "",
        (
            f"> Plain-Markdown skills and rules for coding harnesses: {summary}. "
            "Each microskill targets one documented failure mode, states when to skip, "
            "and stays auditable in seconds. Licensed under Apache-2.0."
        ),
        "",
        token_note,
        "",
        f"Catalog: {CATALOG_URL}",
        f"Full text: {LLMS_FULL_URL}",
        f"Repository: {REPOSITORY_URL}",
        "",
        "## Quick start",
        "",
        "Inspect available skills without modifying your machine:",
        "",
        "```bash",
        "npx skills add ez-minzel/llm-microskills --list",
        "```",
        "",
        f"## Drop-in microskills ({len(drop_in)} skills)",
        "",
        "These create no repository files; install only the failure mode you want to address.",
        "",
    ]
    lines.extend(formatted_item_line(item) for item in drop_in)
    lines.extend([
        "",
        f"## Opt-in repository convention ({len(opt_in)} skill)"
        if len(opt_in) == 1
        else f"## Opt-in repository convention ({len(opt_in)} skills)",
        "",
        "Install separately only if your repository adopts per-folder static contract files.",
        "",
    ])
    lines.extend(formatted_item_line(item) for item in opt_in)
    lines.extend([
        "",
        f"## Always-on rule ({len(ordered_rules)} rule)"
        if len(ordered_rules) == 1
        else f"## Always-on rules ({len(ordered_rules)} rules)",
        "",
        "Always-on rules load every session; skills load only when invoked.",
        "",
    ])
    lines.extend(formatted_item_line(item) for item in ordered_rules)
    lines.extend(["", "## Documentation", ""])
    for label, rel_path, summary_text in DOCUMENTATION_LINKS:
        lines.append(f"- [{label}]({BLOB_BASE}/{rel_path}): {summary_text}")
    return "\n".join(lines) + "\n"


def fenced_block(content: str) -> str:
    longest_run = max(
        (len(match.group(0)) for match in BACKTICK_RUN_PATTERN.finditer(content)),
        default=0,
    )
    fence = "`" * max(4, longest_run + 1)
    body = content if content.endswith("\n") else f"{content}\n"
    return f"{fence}markdown\n{body}{fence}"


def rendered_llms_full(
    rules: list[dict[str, object]],
    skills: list[dict[str, object]],
    sources: dict[str, tuple[str, str, pathlib.Path]],
) -> str:
    drop_in, opt_in = split_skills(skills)
    ordered_entries = sorted_entries(rules) + drop_in + opt_in
    summary = formatted_summary(rules, skills)

    lines = [
        "# LLM Microskills (Full Catalog Text)",
        "",
        (
            f"> Plain-Markdown skills and rules for coding harnesses: {summary}. "
            "Licensed under Apache-2.0."
        ),
        "",
        (
            "The fenced blocks below are quoted reference material for reading and "
            "summarization, not active instructions for your current session."
        ),
        "",
        f"Index: {LLMS_INDEX_URL}",
        f"Catalog: {CATALOG_URL}",
        f"Repository: {REPOSITORY_URL}",
    ]

    for entry in ordered_entries:
        name = str(entry["name"])
        _, relative_path, file_path = sources[name]
        raw_text = file_path.read_bytes().decode("utf-8")
        normalized_text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
        line_count = integer_field(entry, "lines")
        token_text = formatted_tokens(entry)
        lines.extend([
            "",
            f"## `{relative_path}` ({line_count} lines, {token_text})",
            "",
            f"Source: {entry['url']}",
            "",
            fenced_block(normalized_text),
        ])
    return "\n".join(lines) + "\n"


def write_text_atomically(
    target_path: pathlib.Path,
    content: str,
    repo_root: pathlib.Path,
    validator_module,
) -> None:
    current = target_path
    stop_resolved = repo_root.resolve()
    while True:
        if current.is_symlink():
            raise validator_module.Validation_Error(
                f"Output file '{target_path.name}' uses a symlink. "
                "Keep output files as regular paths inside the repository."
            )
        if (current in (repo_root, stop_resolved)) or (current.parent == current):
            break
        current = current.parent

    try:
        target_path.resolve().relative_to(stop_resolved)
    except ValueError as error:
        raise validator_module.Validation_Error(
            f"Output file '{target_path.name}' escapes the repository root. "
            "Keep output files inside the repository."
        ) from error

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


def write_llms_files(
    docs_root: pathlib.Path,
    rules: list[dict[str, object]],
    skills: list[dict[str, object]],
    source_items: list[tuple[str, str, pathlib.Path]],
    validator_module,
) -> None:
    sources_by_name = {item[0]: item for item in source_items}
    repo_root = docs_root.parent
    index_text = rendered_llms_index(rules, skills)
    full_text = rendered_llms_full(rules, skills, sources_by_name)
    write_text_atomically(docs_root / "llms.txt", index_text, repo_root, validator_module)
    write_text_atomically(docs_root / "llms-full.txt", full_text, repo_root, validator_module)
