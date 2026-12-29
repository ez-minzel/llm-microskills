"""Hypothesis Fuzz (HypoFuzz backend and CLI) coverage-guided fuzz tests."""

from __future__ import annotations

import re
import shutil
import signal
import subprocess
import time

import hypothesis
import hypothesis.strategies as st
import parses_readme_options
import renders_readme_catalog

DIAGNOSTIC_PATTERN = re.compile(r"^[^\r\n]+\. [^\r\n]+\.$")
HYPOFUZZ_SETTINGS = hypothesis.settings(
    backend="hypofuzz",
    max_examples=80,
    deadline=None,
)
MARKER_TOKENS = (
    "<!-- auto:summary -->",
    "<!-- auto:catalog -->",
    "<!-- auto:bad! -->",
    "<!-- auto: -->",
    "<!-- /auto -->",
    "<!-- auto:",
    " -->",
    "|",
    "\\|",
    "\\\\|",
    "\x1b[31m",
    "\x00",
    "\n",
)
CLI_TOKENS = (
    "generate-catalog",
    "verify-catalog",
    "--simulate",
    "--help",
    "--output-format",
    "--output-format=json",
    "--output-format=text",
    "--log-level",
    "--log-level=debug",
    "--target-path",
    "--repository-root",
    "--",
    "-h",
    "-o",
    "--simulat",
    "generat-catalog",
)


def assert_clean_diagnostic(message: str) -> None:
    assert DIAGNOSTIC_PATTERN.match(message)
    assert "\x1b" not in message
    assert all((ord(ch) >= 32) and (not (127 <= ord(ch) <= 159)) for ch in message)


@HYPOFUZZ_SETTINGS
@hypothesis.given(
    raw_text=st.lists(
        st.one_of(st.sampled_from(MARKER_TOKENS), st.text(max_size=12)),
        max_size=8,
    ).map("".join)
)
def test_hypofuzz_table_escaping_oracle(raw_text: str) -> None:
    try:
        escaped = renders_readme_catalog.escaped_table_cell(raw_text)
    except renders_readme_catalog.Catalog_Error as error:
        assert_clean_diagnostic(str(error))
        return

    assert escaped
    assert "<!--" not in escaped
    assert "-->" not in escaped
    assert not any(ch in escaped for ch in ("\n", "\r", "\t", "\x00", "\u2028", "\u2029"))
    assert renders_readme_catalog.escaped_table_cell(escaped) == escaped


@HYPOFUZZ_SETTINGS
@hypothesis.given(
    readme_text=st.lists(
        st.one_of(st.sampled_from(MARKER_TOKENS), st.text(max_size=12)),
        max_size=10,
    ).map("".join),
    summary_body=st.text(max_size=24),
    catalog_body=st.text(max_size=24),
)
def test_hypofuzz_marker_replacement_oracle(
    readme_text: str,
    summary_body: str,
    catalog_body: str,
) -> None:
    slots = {"summary": summary_body, "catalog": catalog_body}
    try:
        first, keys_first = renders_readme_catalog.replaced_readme_text(readme_text, slots)
    except renders_readme_catalog.Catalog_Error as error:
        assert_clean_diagnostic(str(error))
        return

    second, keys_second = renders_readme_catalog.replaced_readme_text(first, slots)
    assert second == first
    assert keys_second == keys_first
    assert set(keys_first) == set(slots)


@HYPOFUZZ_SETTINGS
@hypothesis.given(
    argv=st.lists(
        st.one_of(st.sampled_from(CLI_TOKENS), st.text(max_size=16)),
        max_size=8,
    )
)
def test_hypofuzz_cli_parser_oracle(argv: list[str]) -> None:
    try:
        options = parses_readme_options.parsed_arguments(argv)
    except parses_readme_options.Help_Requested:
        return
    except parses_readme_options.Cli_Usage_Error as error:
        assert_clean_diagnostic(str(error))
        return

    assert options.command in parses_readme_options.VALID_COMMANDS
    assert options.output_format in parses_readme_options.VALID_OUTPUT_FORMATS
    assert options.log_level in parses_readme_options.VALID_LOG_LEVELS
    assert not ((options.command == "verify-catalog") and options.is_simulated)


def test_hypothesis_fuzz_cli_runs_property_campaign() -> None:
    hypothesis_bin = shutil.which("hypothesis")
    assert hypothesis_bin is not None
    process = subprocess.Popen(
        [
            hypothesis_bin,
            "fuzz",
            "--no-dashboard",
            "-n",
            "1",
            "--",
            "tests/test_updates_readme_properties.py",
            "-k",
            "escaped_table_cell_invariants_and_idempotence",
        ],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    assert process.stdout is not None
    captured_lines: list[str] = []
    started = False
    deadline = time.monotonic() + 25.0
    while time.monotonic() < deadline:
        line = process.stdout.readline()
        if not line:
            break
        captured_lines.append(line)
        if "using 1 process to fuzz 1 test" in line:
            started = True
            break

    if started:
        time.sleep(2)
    process.send_signal(signal.SIGINT)
    remaining_out, stderr_text = process.communicate(timeout=15)
    stdout_text = "".join(captured_lines) + remaining_out
    assert started, stdout_text + stderr_text
    assert "collecting tests... done" in stdout_text
    assert "Falsifying example" not in stdout_text
    assert "Falsifying example" not in stderr_text
