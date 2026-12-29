"""Configure Hypothesis profiles, generative strategies, and repo helpers."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import pathlib
import sys
import types

import hypothesis
import hypothesis.strategies as st
import parses_readme_options
import renders_readme_catalog

REPOSITORY_ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPTS_ROOT = REPOSITORY_ROOT / "scripts"
TESTS_ROOT = pathlib.Path(__file__).resolve().parent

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

KEBAB_NAME_STRATEGY = st.from_regex(
    renders_readme_catalog.NAME_PATTERN,
    fullmatch=True,
).filter(lambda text: len(text) <= 24)
MARKER_KEY_STRATEGY = st.text(
    alphabet=sorted(renders_readme_catalog.MARKER_KEY_CHARS),
    min_size=1,
    max_size=16,
)


@st.composite
def sliced_token(draw: st.DrawFn, base: str) -> str:
    start = draw(st.integers(min_value=0, max_value=len(base)))
    end = draw(st.integers(min_value=start, max_value=len(base)))
    return base[start:end]


@st.composite
def mutated_token(draw: st.DrawFn, base: str) -> str:
    if not base:
        return draw(st.text(max_size=4))
    mutation = draw(st.integers(min_value=0, max_value=3))
    index = draw(st.integers(min_value=0, max_value=len(base) - 1))
    if mutation == 0:
        return base[:index] + base[index + 1 :]
    if mutation == 1:
        extra = draw(st.characters(categories=("Ll", "Lu", "Nd", "Pd", "Po")))
        return base[:index] + extra + base[index:]
    if (mutation == 2) and (len(base) >= 2):
        swap_index = draw(st.integers(min_value=0, max_value=len(base) - 2))
        chars = list(base)
        chars[swap_index], chars[swap_index + 1] = chars[swap_index + 1], chars[swap_index]
        return "".join(chars)
    return base[:index]


def marker_fragment_strategy() -> st.SearchStrategy[str]:
    open_prefix = renders_readme_catalog.OPEN_MARKER_PREFIX
    open_suffix = renders_readme_catalog.OPEN_MARKER_SUFFIX
    close_marker = renders_readme_catalog.CLOSE_MARKER
    comment_open = open_prefix[:4]
    comment_close = close_marker[-3:]
    delimiters = (open_prefix, open_suffix, close_marker, comment_open, comment_close)

    key_part = st.one_of(
        st.sampled_from(["summary", "catalog"]),
        MARKER_KEY_STRATEGY,
        st.text(max_size=8),
    )
    open_tag = st.builds(
        lambda key: f"{open_prefix}{key}{open_suffix}",
        key_part,
    )
    partial_delimiter = st.sampled_from(delimiters).flatmap(sliced_token)
    return st.one_of(
        open_tag,
        st.sampled_from(delimiters),
        partial_delimiter,
    )


def hostile_text_strategy() -> st.SearchStrategy[str]:
    hostile_chars = st.text(
        alphabet=st.characters(categories=("Cc", "Cf", "Zl", "Zp", "Zs", "Po", "Sm")),
        min_size=1,
        max_size=8,
    )
    ansi_seq = st.from_regex(renders_readme_catalog.ANSI_ESCAPE_PATTERN, fullmatch=True)
    ws_run = st.from_regex(renders_readme_catalog.WHITESPACE_PATTERN, fullmatch=True)
    pipe_run = st.from_regex(renders_readme_catalog.PIPE_RUN_PATTERN, fullmatch=True)
    fragment = st.one_of(
        ansi_seq,
        ws_run,
        pipe_run,
        marker_fragment_strategy(),
        hostile_chars,
        st.text(max_size=16),
    )
    return st.lists(fragment, min_size=0, max_size=8).map("".join)


def cli_argv_strategy() -> st.SearchStrategy[list[str]]:
    canonical_tokens = (
        parses_readme_options.VALID_COMMANDS
        + parses_readme_options.ALL_OPTIONS
        + parses_readme_options.VALID_OUTPUT_FORMATS
        + parses_readme_options.VALID_LOG_LEVELS
        + ("--",)
    )
    short_flag = st.characters(categories=("Ll", "Lu")).map(lambda ch: f"-{ch}")
    option_equals = st.builds(
        lambda opt, val: f"{opt}={val}",
        st.sampled_from(parses_readme_options.ALL_OPTIONS),
        st.one_of(
            st.sampled_from(
                parses_readme_options.VALID_OUTPUT_FORMATS
                + parses_readme_options.VALID_LOG_LEVELS
            ),
            st.text(max_size=12),
        ),
    )
    mutated_canonical = st.sampled_from(canonical_tokens).flatmap(mutated_token)
    token = st.one_of(
        st.sampled_from(canonical_tokens),
        short_flag,
        option_equals,
        mutated_canonical,
        hostile_text_strategy(),
    )
    return st.lists(token, max_size=8)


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
