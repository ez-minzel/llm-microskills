"""CrossHair-backed Hypothesis symbolic execution tests for catalog core and CLI."""

from __future__ import annotations

import hypothesis
import hypothesis.strategies as st
import parses_readme_options
import pytest
import renders_readme_catalog

CROSSHAIR_SETTINGS = hypothesis.settings(
    backend="crosshair",
    max_examples=25,
    deadline=None,
)


@CROSSHAIR_SETTINGS
@hypothesis.given(key=st.text(max_size=24))
def test_crosshair_marker_key_predicate(key: str) -> None:
    valid = renders_readme_catalog.is_valid_marker_key(key)
    if valid:
        assert 1 <= len(key) <= renders_readme_catalog.MAXIMUM_KEY_LENGTH
        assert all(ch in renders_readme_catalog.MARKER_KEY_CHARS for ch in key)
    else:
        assert (
            (not key)
            or (len(key) > renders_readme_catalog.MAXIMUM_KEY_LENGTH)
            or any(ch not in renders_readme_catalog.MARKER_KEY_CHARS for ch in key)
        )


@CROSSHAIR_SETTINGS
@hypothesis.given(count=st.integers(min_value=-10, max_value=100))
def test_crosshair_pluralized_label_boundaries(count: int) -> None:
    if count < 0:
        with pytest.raises(renders_readme_catalog.Catalog_Error):
            renders_readme_catalog.pluralized_label(count, "rule", "rules")
        return

    label = renders_readme_catalog.pluralized_label(count, "rule", "rules")
    if count == 1:
        assert label == "1 rule"
    else:
        assert label == f"{count} rules"


@CROSSHAIR_SETTINGS
@hypothesis.given(
    token_count=st.integers(min_value=-5, max_value=100000),
    is_estimated=st.booleans(),
)
def test_crosshair_token_cell_symbolic_roundtrip(
    token_count: int,
    is_estimated: bool,
) -> None:
    if token_count < 0:
        with pytest.raises(renders_readme_catalog.Catalog_Error):
            renders_readme_catalog.formatted_token_cell(token_count, is_estimated)
        return

    cell = renders_readme_catalog.formatted_token_cell(token_count, is_estimated)
    assert cell.startswith("~") == is_estimated
    stripped = cell[1:] if is_estimated else cell
    assert int(stripped.replace(",", "")) == token_count


@CROSSHAIR_SETTINGS
@hypothesis.given(raw_text=st.text(max_size=24))
def test_crosshair_escaped_table_cell_blocks_comments_and_newlines(raw_text: str) -> None:
    try:
        escaped = renders_readme_catalog.escaped_table_cell(raw_text)
    except renders_readme_catalog.Catalog_Error:
        return

    assert len(escaped) > 0
    assert "<!--" not in escaped
    assert "-->" not in escaped
    assert "\n" not in escaped
    assert "\r" not in escaped
    assert "\x00" not in escaped
    assert renders_readme_catalog.escaped_table_cell(escaped) == escaped


@CROSSHAIR_SETTINGS
@hypothesis.given(
    prefix=st.text(max_size=12),
    old_body=st.text(max_size=12),
    new_body=st.text(max_size=12),
    suffix=st.text(max_size=12),
)
def test_crosshair_marker_replacement_roundtrip(
    prefix: str,
    old_body: str,
    new_body: str,
    suffix: str,
) -> None:
    for chunk in (prefix, old_body, new_body, suffix):
        hypothesis.assume(renders_readme_catalog.OPEN_MARKER_PREFIX not in chunk)
        hypothesis.assume(renders_readme_catalog.CLOSE_MARKER not in chunk)

    readme = f"{prefix}<!-- auto:summary -->{old_body}<!-- /auto -->{suffix}"
    slots = {"summary": new_body}

    first, keys_first = renders_readme_catalog.replaced_readme_text(readme, slots)
    second, keys_second = renders_readme_catalog.replaced_readme_text(first, slots)

    assert keys_first == ["summary"]
    assert keys_second == ["summary"]
    assert first == f"{prefix}<!-- auto:summary -->{new_body}<!-- /auto -->{suffix}"
    assert second == first


@CROSSHAIR_SETTINGS
@hypothesis.given(
    prefix=st.text(max_size=12),
    suffix=st.text(max_size=12),
)
def test_crosshair_stray_close_marker_always_rejected(
    prefix: str,
    suffix: str,
) -> None:
    hypothesis.assume(renders_readme_catalog.OPEN_MARKER_PREFIX not in prefix)
    readme = f"{prefix}<!-- /auto -->{suffix}"
    with pytest.raises(renders_readme_catalog.Catalog_Error):
        renders_readme_catalog.replaced_readme_text(readme, {})


@CROSSHAIR_SETTINGS
@hypothesis.given(
    flag_char=st.sampled_from(list("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"))
)
def test_crosshair_single_letter_flags_always_rejected(flag_char: str) -> None:
    with pytest.raises(parses_readme_options.Cli_Usage_Error) as exc_info:
        parses_readme_options.parsed_arguments([f"-{flag_char}"])
    assert "single-letter flag" in str(exc_info.value)


@CROSSHAIR_SETTINGS
@hypothesis.given(
    output_format=st.sampled_from(["text", "json"]),
    log_level=st.sampled_from(["quiet", "normal", "debug"]),
)
def test_crosshair_verify_with_simulate_always_rejected(
    output_format: str,
    log_level: str,
) -> None:
    argv = [
        "verify-catalog",
        "--simulate",
        "--output-format",
        output_format,
        "--log-level",
        log_level,
    ]
    with pytest.raises(parses_readme_options.Cli_Usage_Error):
        parses_readme_options.parsed_arguments(argv)
