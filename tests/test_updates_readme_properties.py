"""Hypothesis property-based tests for README catalog rendering and CLI behavior."""

from __future__ import annotations

import contextlib
import io
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile

import conftest as test_conftest
import hypothesis
import hypothesis.strategies as st
import parses_readme_options
import pytest
import renders_readme_catalog

SCRIPT_PATH = test_conftest.SCRIPTS_ROOT / "updates-readme.py"
DIAGNOSTIC_PATTERN = re.compile(r"^[^\r\n]+\. [^\r\n]+\.$")
FORBIDDEN_DIAGNOSTIC_PATTERN = re.compile(
    r"(\x1b\[|\b(?:ERROR|WARN|WARNING|INFO|FATAL):|\bE[0-9]{3,}\b|line [0-9]+|col [0-9]+|\^)"
)
TOKEN_CELL_PATTERN = re.compile(r"^~?[0-9]{1,3}(?:,[0-9]{3})*$")
TIMESTAMP_PATTERN = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")
KEBAB_NAME_STRATEGY = st.from_regex(
    r"\A[a-z][a-z0-9]{0,7}(?:-[a-z0-9]{1,6}){0,2}\Z",
    fullmatch=True,
)
MARKER_KEY_STRATEGY = st.from_regex(r"\A[a-z0-9][a-z0-9._-]{0,15}\Z", fullmatch=True)
HOSTILE_FRAGMENTS = st.sampled_from([
    "|",
    "\\|",
    "\\\\|",
    "<!--",
    "-->",
    "<!-->",
    "<!-- auto:summary -->",
    "<!-- /auto -->",
    "\x1b[31mred\x1b[0m",
    "\x1b]0;title\x07",
    "\x00",
    "\n",
    "\r\n",
    "\u2028",
    "\u2029",
    "\x85",
    "plain text",
    "`code`",
])
HOSTILE_TEXT_STRATEGY = st.lists(
    st.one_of(HOSTILE_FRAGMENTS, st.text(max_size=16)),
    min_size=0,
    max_size=8,
).map("".join)
SAFE_PROSE_STRATEGY = st.text(max_size=40).filter(
    lambda text: (
        (renders_readme_catalog.OPEN_MARKER_PREFIX not in text)
        and (renders_readme_catalog.CLOSE_MARKER not in text)
    )
)


def assert_clean_diagnostic(message: str) -> None:
    lines = [line for line in message.splitlines() if line.strip()]
    assert len(lines) == 1
    line = lines[0]
    assert DIAGNOSTIC_PATTERN.match(line)
    assert "\x1b" not in line
    template_without_quotes = re.sub(r"'[^']*'", "''", line)
    assert not FORBIDDEN_DIAGNOSTIC_PATTERN.search(template_without_quotes)
    assert all((ord(ch) >= 32) and (not (127 <= ord(ch) <= 159)) for ch in line)


def split_gfm_row(row: str) -> list[str]:
    assert row.startswith("| ") and row.endswith(" |")
    inner = row[2:-2]
    cells: list[str] = []
    current: list[str] = []
    backslashes = 0
    for ch in inner:
        if (ch == "|") and ((backslashes % 2) == 0):
            cells.append("".join(current).strip())
            current = []
            backslashes = 0
            continue
        current.append(ch)
        backslashes = (backslashes + 1) if (ch == "\\") else 0
    cells.append("".join(current).strip())
    return cells


def assert_odd_backslashes_before_pipes(text: str) -> None:
    backslashes = 0
    for ch in text:
        if ch == "\\":
            backslashes += 1
        elif ch == "|":
            assert (backslashes % 2) == 1
            backslashes = 0
        else:
            backslashes = 0


def catalog_entries_strategy(
    kind: str,
) -> st.SearchStrategy[list[renders_readme_catalog.Catalog_Entry]]:
    name_pool = (
        st.one_of(st.just("align-contracts"), KEBAB_NAME_STRATEGY)
        if (kind == "skills")
        else KEBAB_NAME_STRATEGY
    )

    @st.composite
    def build_list(draw: st.DrawFn) -> list[renders_readme_catalog.Catalog_Entry]:
        names = draw(st.lists(name_pool, min_size=0, max_size=6, unique=True))
        entries: list[renders_readme_catalog.Catalog_Entry] = []
        for name in names:
            raw_desc = draw(
                st.one_of(
                    HOSTILE_TEXT_STRATEGY,
                    st.text(
                        alphabet=st.characters(min_codepoint=32, max_codepoint=126),
                        min_size=1,
                        max_size=60,
                    ),
                )
            )
            rel_path = f"skills/{name}/SKILL.md" if (kind == "skills") else f"rules/{name}.md"
            entries.append(
                renders_readme_catalog.Catalog_Entry(
                    name=name,
                    relative_path=rel_path,
                    description=f"Desc {raw_desc}",
                    lines=draw(st.integers(min_value=0, max_value=500)),
                    tokens=draw(st.integers(min_value=0, max_value=200000)),
                    is_estimated=draw(st.booleans()),
                )
            )
        return entries

    return build_list()


@hypothesis.given(raw_text=HOSTILE_TEXT_STRATEGY)
def test_escaped_table_cell_invariants_and_idempotence(raw_text: str) -> None:
    try:
        escaped = renders_readme_catalog.escaped_table_cell(raw_text)
    except renders_readme_catalog.Catalog_Error as error:
        assert_clean_diagnostic(str(error))
        return

    assert escaped == escaped.strip()
    assert escaped
    assert "<!--" not in escaped
    assert "-->" not in escaped
    assert all((ord(ch) >= 32) and (not (127 <= ord(ch) <= 159)) for ch in escaped)
    assert not any(ch in escaped for ch in ("\n", "\r", "\t", "\u2028", "\u2029", "\x85"))
    assert_odd_backslashes_before_pipes(escaped)
    assert renders_readme_catalog.escaped_table_cell(escaped) == escaped


@hypothesis.given(
    token_count=st.integers(min_value=0, max_value=10**9),
    is_estimated=st.booleans(),
)
def test_formatted_token_cell_roundtrips(token_count: int, is_estimated: bool) -> None:
    cell = renders_readme_catalog.formatted_token_cell(token_count, is_estimated)
    assert TOKEN_CELL_PATTERN.match(cell)
    assert cell.startswith("~") == is_estimated
    assert int(cell.lstrip("~").replace(",", "")) == token_count


@hypothesis.given(negative_count=st.integers(max_value=-1), is_estimated=st.booleans())
def test_formatted_token_cell_rejects_negatives(
    negative_count: int,
    is_estimated: bool,
) -> None:
    with pytest.raises(renders_readme_catalog.Catalog_Error) as exc_info:
        renders_readme_catalog.formatted_token_cell(negative_count, is_estimated)
    assert_clean_diagnostic(str(exc_info.value))


@hypothesis.given(
    rules=catalog_entries_strategy("rules"),
    skills=catalog_entries_strategy("skills"),
)
def test_rendered_catalog_and_summary_invariants(
    rules: list[renders_readme_catalog.Catalog_Entry],
    skills: list[renders_readme_catalog.Catalog_Entry],
) -> None:
    opt_in_names = frozenset({"align-contracts"})
    summary = renders_readme_catalog.formatted_summary(rules, skills)
    catalog = renders_readme_catalog.rendered_catalog(rules, skills, opt_in_names)

    for text in (summary, catalog):
        assert renders_readme_catalog.OPEN_MARKER_PREFIX not in text
        assert renders_readme_catalog.CLOSE_MARKER not in text

    data_rows = [line for line in catalog.splitlines() if line.startswith("| [`")]
    assert len(data_rows) == (len(rules) + len(skills))

    for row in data_rows:
        cells = split_gfm_row(row)
        assert len(cells) == 4
        assert int(cells[1]) >= 0
        assert TOKEN_CELL_PATTERN.match(cells[2])
        assert cells[3]

    if len(rules) == 1:
        assert "### Always-on rule (1 rule)" in catalog
    else:
        assert f"### Always-on rules ({len(rules)} rules)" in catalog

    ordered_rules = sorted(rules, key=lambda item: (-item.lines, item.name))
    rule_positions = [
        catalog.index(f"[`{item.name}`](rules/{item.name}.md)")
        for item in ordered_rules
    ]
    assert rule_positions == sorted(rule_positions)


@hypothesis.given(
    slot_items=st.lists(
        st.tuples(MARKER_KEY_STRATEGY, SAFE_PROSE_STRATEGY),
        min_size=1,
        max_size=5,
        unique_by=lambda pair: pair[0],
    ),
    data=st.data(),
)
def test_replaced_readme_text_is_idempotent_and_preserves_prose(
    slot_items: list[tuple[str, str]],
    data: st.DataObject,
) -> None:
    slot_values = dict(slot_items)
    separators = [data.draw(SAFE_PROSE_STRATEGY) for _ in range(len(slot_items) + 1)]
    old_bodies = [data.draw(SAFE_PROSE_STRATEGY) for _ in range(len(slot_items))]

    parts = [separators[0]]
    for idx, (key, _) in enumerate(slot_items):
        parts.append(f"<!-- auto:{key} -->{old_bodies[idx]}<!-- /auto -->")
        parts.append(separators[idx + 1])
    template = "".join(parts)

    updated_once, seen_once = renders_readme_catalog.replaced_readme_text(template, slot_values)
    updated_twice, seen_twice = renders_readme_catalog.replaced_readme_text(
        updated_once,
        slot_values,
    )
    assert updated_twice == updated_once
    assert seen_once == [key for key, _ in slot_items]
    assert seen_twice == seen_once

    expected_parts = [separators[0]]
    for idx, (key, value) in enumerate(slot_items):
        expected_parts.append(f"<!-- auto:{key} -->{value}<!-- /auto -->")
        expected_parts.append(separators[idx + 1])
    assert updated_once == "".join(expected_parts)


@hypothesis.given(
    prefix=SAFE_PROSE_STRATEGY,
    suffix=SAFE_PROSE_STRATEGY,
    key=MARKER_KEY_STRATEGY,
    defect=st.sampled_from(["stray_close", "unclosed_open", "nested_open", "bad_key", "duplicate"]),
)
def test_replaced_readme_text_rejects_malformed_markers(
    prefix: str,
    suffix: str,
    key: str,
    defect: str,
) -> None:
    slot_values = {key: "ok"}
    if defect == "stray_close":
        text = f"{prefix}<!-- /auto -->{suffix}"
    elif defect == "unclosed_open":
        text = f"{prefix}<!-- auto:{key} -->{suffix}"
    elif defect == "nested_open":
        text = f"{prefix}<!-- auto:{key} --><!-- auto:{key} --><!-- /auto --><!-- /auto -->{suffix}"
    elif defect == "bad_key":
        text = f"{prefix}<!-- auto:INVALID! --><!-- /auto -->{suffix}"
    else:
        text = (
            f"{prefix}<!-- auto:{key} -->a<!-- /auto -->"
            f"<!-- auto:{key} -->b<!-- /auto -->{suffix}"
        )

    with pytest.raises(renders_readme_catalog.Catalog_Error) as exc_info:
        renders_readme_catalog.replaced_readme_text(text, slot_values)
    assert_clean_diagnostic(str(exc_info.value))


@hypothesis.given(
    argv=st.lists(
        st.one_of(
            st.sampled_from([
                "generate-catalog",
                "verify-catalog",
                "--simulate",
                "--help",
                "--output-format",
                "--output-format=json",
                "--output-format=text",
                "--log-level",
                "--log-level=debug",
                "--log-level=quiet",
                "--target-path",
                "--repository-root",
                "--",
                "-h",
                "-o",
                "--simulat",
                "generat-catalog",
                "README.md",
                "bogus",
            ]),
            HOSTILE_TEXT_STRATEGY,
        ),
        max_size=8,
    )
)
def test_parsed_arguments_enforces_cli_invariants(argv: list[str]) -> None:
    try:
        options = parses_readme_options.parsed_arguments(argv)
    except parses_readme_options.Help_Requested:
        help_output = parses_readme_options.help_text()
        assert re.search(r"(^|\s)-[a-zA-Z]\b", help_output) is None
        examples = [
            line
            for line in help_output.split("Examples:\n", 1)[1].splitlines()
            if line.strip()
        ]
        assert len(examples) == 3
        return
    except parses_readme_options.Cli_Usage_Error as error:
        assert_clean_diagnostic(str(error))
        return

    assert options.command in parses_readme_options.VALID_COMMANDS
    assert options.output_format in parses_readme_options.VALID_OUTPUT_FORMATS
    assert options.log_level in parses_readme_options.VALID_LOG_LEVELS
    assert not ((options.command == "verify-catalog") and options.is_simulated)


@hypothesis.settings(max_examples=15, deadline=None)
@hypothesis.given(
    skill_names=st.lists(
        st.one_of(st.just("align-contracts"), KEBAB_NAME_STRATEGY),
        min_size=0,
        max_size=3,
        unique=True,
    ),
    rule_names=st.lists(KEBAB_NAME_STRATEGY, min_size=0, max_size=3, unique=True),
    desc_suffix=st.text(
        alphabet=st.characters(min_codepoint=33, max_codepoint=125, exclude_characters="\"'"),
        min_size=1,
        max_size=24,
    ),
    output_format=st.sampled_from(["text", "json"]),
    log_level=st.sampled_from(["quiet", "normal", "debug"]),
)
def test_cli_end_to_end_generate_simulate_verify_and_json_contract(
    skill_names: list[str],
    rule_names: list[str],
    desc_suffix: str,
    output_format: str,
    log_level: str,
) -> None:
    env = os.environ.copy()
    env.update({"NO_COLOR": "1", "TERM": "dumb"})
    initial_readme = (
        "# Title\n\n<!-- auto:summary -->stale<!-- /auto -->\n\n"
        "<!-- auto:catalog -->stale<!-- /auto -->\n"
    )
    with tempfile.TemporaryDirectory() as temp_dir:
        repo_path = test_conftest.created_sample_repo(
            pathlib.Path(temp_dir) / "repo",
            skills=[(name, f"Skill {desc_suffix}", f"Body for {name}") for name in skill_names],
            rules=[(name, f"Rule {desc_suffix}", f"Body for {name}") for name in rule_names],
            readme_text=initial_readme,
        )
        base_args = [
            "--repository-root",
            str(repo_path),
            f"--output-format={output_format}",
            f"--log-level={log_level}",
        ]

        sim = subprocess.run(
            [sys.executable, str(SCRIPT_PATH), "generate-catalog", "--simulate", *base_args],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
            env=env,
        )
        assert sim.returncode == 0
        assert sim.stderr == ""
        assert "\x1b" not in sim.stdout
        assert (repo_path / "README.md").read_text(encoding="utf-8") == initial_readme
        assert list(repo_path.glob(".README.md.*")) == []

        stale = subprocess.run(
            [sys.executable, str(SCRIPT_PATH), "verify-catalog", *base_args],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
            env=env,
        )
        assert stale.returncode == 3
        assert_clean_diagnostic(stale.stderr)

        applied = subprocess.run(
            [sys.executable, str(SCRIPT_PATH), "generate-catalog", *base_args],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
            env=env,
        )
        assert applied.returncode == 0
        assert applied.stderr == ""
        if output_format == "json":
            payload = json.loads(applied.stdout)
            assert payload["execution_status"] == "updated"
            assert payload["skill_count"] == len(skill_names)
            assert payload["rule_count"] == len(rule_names)
            assert TIMESTAMP_PATTERN.match(payload["finish_time"])
        elif log_level == "quiet":
            assert applied.stdout == ""

        verified = subprocess.run(
            [sys.executable, str(SCRIPT_PATH), "verify-catalog", *base_args],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
            env=env,
        )
        assert verified.returncode == 0
        assert verified.stderr == ""


@hypothesis.settings(max_examples=12, deadline=None)
@hypothesis.given(
    attack=st.sampled_from([
        "symlink_target",
        "traversal",
        "nul_path",
        "invalid_utf8",
        "symlink_repo",
        "broken_pipe",
    ]),
    log_level=st.sampled_from(["quiet", "normal", "debug"]),
)
def test_cli_security_boundaries_and_broken_pipe(
    attack: str,
    log_level: str,
) -> None:
    if attack == "broken_pipe":
        proc = subprocess.Popen(
            [sys.executable, str(SCRIPT_PATH), "--help"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        assert (proc.stdout is not None) and (proc.stderr is not None)
        proc.stdout.close()
        stderr_text = proc.stderr.read()
        assert proc.wait(timeout=10) == 0
        assert stderr_text == ""
        return

    updater = test_conftest.loaded_updater_module()
    with tempfile.TemporaryDirectory() as temp_dir:
        base = pathlib.Path(temp_dir)
        outside = base / "outside.md"
        outside.write_text("<!-- auto:summary --><!-- /auto -->", encoding="utf-8")
        repo = test_conftest.created_sample_repo(
            base / "repo",
            skills=[],
            rules=[],
            readme_text="<!-- auto:summary --><!-- /auto --><!-- auto:catalog --><!-- /auto -->",
        )
        if attack == "symlink_target":
            (repo / "LINK.md").symlink_to(outside)
            argv = ["--repository-root", str(repo), "--target-path", "LINK.md"]
        elif attack == "traversal":
            argv = ["--repository-root", str(repo), "--target-path", "../outside.md"]
        elif attack == "nul_path":
            argv = ["--repository-root", str(repo), "--target-path", "README.md\x00"]
        elif attack == "invalid_utf8":
            (repo / "BAD.md").write_bytes(b"\xff\xfe<!-- auto:summary --><!-- /auto -->")
            argv = ["--repository-root", str(repo), "--target-path", "BAD.md"]
        else:
            link_repo = base / "link-repo"
            link_repo.symlink_to(repo)
            argv = ["--repository-root", str(link_repo)]

        out_buffer = io.StringIO()
        err_buffer = io.StringIO()
        with (
            contextlib.redirect_stdout(out_buffer),
            contextlib.redirect_stderr(err_buffer),
        ):
            exit_code = updater.main([*argv, f"--log-level={log_level}"])
        assert exit_code == 1
        assert out_buffer.getvalue() == ""
        err_text = err_buffer.getvalue()
        if log_level == "debug":
            assert "Traceback (most recent call last):" in err_text
        else:
            assert "Traceback" not in err_text
            assert_clean_diagnostic(err_text)
