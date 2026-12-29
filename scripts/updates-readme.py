#!/usr/bin/env python3
"""Generate or verify full skills and rules catalog tables inside README.md."""

from __future__ import annotations

import dataclasses
import datetime
import importlib.util
import json
import os
import pathlib
import sys
import tempfile
import traceback

import parses_readme_options
import renders_readme_catalog

SCRIPTS_DIRECTORY = pathlib.Path(__file__).resolve().parent
REPOSITORY_ROOT = SCRIPTS_DIRECTORY.parent

EXIT_OK = 0
EXIT_RUNTIME_ERROR = 1
EXIT_USAGE_ERROR = 2
EXIT_VERIFICATION_FAILED = 3
EXIT_INTERRUPTED = 130


@dataclasses.dataclass(frozen=True)
class Update_Report:
    command: str
    target_path: str
    execution_status: str
    is_simulated: bool
    has_changes: bool
    skill_count: int
    rule_count: int
    drop_in_skill_count: int
    opt_in_skill_count: int
    replaced_markers: tuple[str, ...]
    finish_time: str


def loaded_generator_module():
    generator_path = SCRIPTS_DIRECTORY / "generates-docs-data.py"
    spec = importlib.util.spec_from_file_location("generates_docs_data", generator_path)
    if (spec is None) or (spec.loader is None):
        raise RuntimeError(
            "Generator module fails to load. "
            "Confirm that scripts/generates-docs-data.py exists."
        )
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def resolved_repository_root(raw_root: str | None) -> pathlib.Path:
    if (raw_root is not None) and (("\x00" in raw_root) or (not raw_root.strip())):
        raise renders_readme_catalog.Catalog_Error(
            "Repository root path contains invalid characters. "
            "Pass a valid directory path to '--repository-root'."
        )
    candidate = REPOSITORY_ROOT if (raw_root is None) else pathlib.Path(raw_root).expanduser()
    if candidate.is_symlink():
        raise renders_readme_catalog.Catalog_Error(
            "Repository root uses a symlink. "
            "Pass a regular directory path to '--repository-root'."
        )
    if (not candidate.exists()) or (not candidate.is_dir()):
        raise renders_readme_catalog.Catalog_Error(
            "Repository root misses an existing directory. "
            "Pass a valid directory path to '--repository-root'."
        )
    return candidate.resolve()


def resolved_target_path(
    repo_root: pathlib.Path,
    raw_target: str | None,
    generator_module,
) -> pathlib.Path:
    if raw_target is None:
        candidate = repo_root / "README.md"
    else:
        if ("\x00" in raw_target) or (not raw_target.strip()):
            raise renders_readme_catalog.Catalog_Error(
                "Target path contains invalid characters. "
                "Pass a valid file path to '--target-path'."
            )
        parsed_target = pathlib.Path(raw_target)
        if ".." in parsed_target.parts:
            raise renders_readme_catalog.Catalog_Error(
                "Target path contains parent traversal segments. "
                "Keep '--target-path' inside the repository root."
            )
        candidate = parsed_target if parsed_target.is_absolute() else (repo_root / parsed_target)

    if (
        generator_module.has_symlink_in_chain(candidate, repo_root)
        or (not generator_module.is_safe_subpath(candidate, repo_root))
    ):
        raise renders_readme_catalog.Catalog_Error(
            "Target file uses a symlink or escapes the repository. "
            "Keep the target file as a regular path inside the repository."
        )
    if not candidate.is_file():
        raise renders_readme_catalog.Catalog_Error(
            "Target file misses an existing regular file. "
            "Create README.md or pass an existing file with '--target-path'."
        )
    return candidate


def built_catalog_entry(
    source: tuple[str, str, pathlib.Path],
    cache: dict[str, object],
    generator_module,
    validator_module,
) -> renders_readme_catalog.Catalog_Entry:
    _, relative_path, _ = source
    payload = generator_module.entry_payload(source, cache, validator_module)
    return renders_readme_catalog.Catalog_Entry(
        name=str(payload["name"]),
        relative_path=relative_path,
        description=str(payload["description"]),
        lines=int(payload["lines"]),
        tokens=int(payload["tokens"]),
        is_estimated=bool(payload["is_estimated"]),
    )


def collected_catalog_entries(
    repo_root: pathlib.Path,
    generator_module,
    validator_module,
) -> tuple[list[renders_readme_catalog.Catalog_Entry], list[renders_readme_catalog.Catalog_Entry]]:
    cache = generator_module.loaded_token_cache(validator_module, repo_root)
    rule_items = generator_module.rule_sources(validator_module, repo_root)
    skill_items = generator_module.skill_sources(validator_module, repo_root)

    rules = [
        built_catalog_entry(item, cache, generator_module, validator_module)
        for item in rule_items
    ]
    skills = [
        built_catalog_entry(item, cache, generator_module, validator_module)
        for item in skill_items
    ]
    return rules, skills


def write_text_atomically(
    target_path: pathlib.Path,
    content: str,
    repo_root: pathlib.Path,
    generator_module,
) -> None:
    if (
        generator_module.has_symlink_in_chain(target_path, repo_root)
        or (not generator_module.is_safe_subpath(target_path, repo_root))
    ):
        raise renders_readme_catalog.Catalog_Error(
            "Target file uses a symlink or escapes the repository. "
            "Keep the target file as a regular path inside the repository."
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
            temp_file.flush()
        os.chmod(temp_path, 0o644)
        os.replace(temp_path, target_path)
    finally:
        if (temp_path is not None) and temp_path.exists():
            temp_path.unlink(missing_ok=True)


def resolved_execution_outcome(
    options: parses_readme_options.Update_Options,
    has_changes: bool,
) -> tuple[str, int, bool]:
    if options.command == "verify-catalog":
        status = "outdated" if has_changes else "verified"
        exit_code = EXIT_VERIFICATION_FAILED if has_changes else EXIT_OK
        return status, exit_code, False
    if options.is_simulated:
        return ("simulated" if has_changes else "unchanged"), EXIT_OK, False
    if has_changes:
        return "updated", EXIT_OK, True
    return "unchanged", EXIT_OK, False


def formatted_output(
    report: Update_Report,
    options: parses_readme_options.Update_Options,
) -> str:
    if options.output_format == "json":
        payload = {
            "command": report.command,
            "target_path": report.target_path,
            "execution_status": report.execution_status,
            "is_simulated": report.is_simulated,
            "has_changes": report.has_changes,
            "skill_count": report.skill_count,
            "rule_count": report.rule_count,
            "drop_in_skill_count": report.drop_in_skill_count,
            "opt_in_skill_count": report.opt_in_skill_count,
            "replaced_markers": list(report.replaced_markers),
            "finish_time": report.finish_time,
        }
        return json.dumps(payload, indent=2) + "\n"

    if options.log_level == "quiet":
        return ""

    marker_count = len(report.replaced_markers)
    return (
        f"{report.execution_status.capitalize()} {report.target_path}: "
        f"{report.skill_count} skills, {report.rule_count} rules "
        f"({marker_count} markers)\n"
    )


def write_stdout_safely(content: str) -> None:
    if not content:
        return
    try:
        sys.stdout.write(content)
        sys.stdout.flush()
    except BrokenPipeError:
        try:
            devnull = os.open(os.devnull, os.O_WRONLY)
            os.dup2(devnull, sys.stdout.fileno())
            os.close(devnull)
        except (OSError, ValueError):
            pass


def emit_diagnostic(
    message: str,
    log_level: str,
    error: Exception | None = None,
) -> None:
    clean_message = renders_readme_catalog.sanitized_terminal_text(message)
    try:
        sys.stderr.write(f"{clean_message}\n")
        if (log_level == "debug") and (error is not None):
            traceback.print_exception(error, file=sys.stderr)
        sys.stderr.flush()
    except BrokenPipeError:
        pass


def utc_timestamp() -> str:
    now = datetime.datetime.now(datetime.UTC)
    return now.strftime("%Y-%m-%dT%H:%M:%SZ")


def read_target_utf8(target_path: pathlib.Path) -> str:
    try:
        return target_path.read_bytes().decode("utf-8").replace("\r\n", "\n")
    except (UnicodeDecodeError, OSError) as error:
        raise renders_readme_catalog.Catalog_Error(
            "Target file fails UTF-8 decoding. "
            "Save the target file as valid UTF-8 text."
        ) from error


def run_command(options: parses_readme_options.Update_Options) -> tuple[Update_Report, int]:
    generator_module = loaded_generator_module()
    validator_module = generator_module.loaded_validator_module()
    llms_module = generator_module.loaded_llms_module()

    repo_root = resolved_repository_root(options.repository_root)
    target_path = resolved_target_path(repo_root, options.target_path, generator_module)
    rules, skills = collected_catalog_entries(repo_root, generator_module, validator_module)
    opt_in_names = frozenset(llms_module.OPT_IN_SKILLS)

    slot_values = {
        "summary": renders_readme_catalog.formatted_summary(rules, skills),
        "catalog": renders_readme_catalog.rendered_catalog(rules, skills, opt_in_names),
    }
    original_text = read_target_utf8(target_path)
    updated_text, seen_keys = renders_readme_catalog.replaced_readme_text(
        original_text,
        slot_values,
    )

    has_changes = updated_text != original_text
    status, exit_code, should_write = resolved_execution_outcome(options, has_changes)
    if should_write:
        write_text_atomically(target_path, updated_text, repo_root, generator_module)

    opt_in_count = sum(1 for item in skills if item.name in opt_in_names)
    report = Update_Report(
        command=options.command,
        target_path=target_path.resolve().relative_to(repo_root).as_posix(),
        execution_status=status,
        is_simulated=options.is_simulated,
        has_changes=has_changes,
        skill_count=len(skills),
        rule_count=len(rules),
        drop_in_skill_count=len(skills) - opt_in_count,
        opt_in_skill_count=opt_in_count,
        replaced_markers=tuple(seen_keys),
        finish_time=utc_timestamp(),
    )
    return report, exit_code


def main(argv: list[str] | None = None) -> int:
    raw_argv = list(sys.argv[1:] if (argv is None) else argv)
    log_level = "normal"
    try:
        options = parses_readme_options.parsed_arguments(raw_argv)
        log_level = options.log_level
        report, exit_code = run_command(options)
        write_stdout_safely(formatted_output(report, options))
        if exit_code == EXIT_VERIFICATION_FAILED:
            emit_diagnostic(
                "README catalog lags behind repository sources. "
                "Run 'python3 scripts/updates-readme.py generate-catalog' to refresh it.",
                log_level,
            )
        return exit_code
    except parses_readme_options.Help_Requested:
        write_stdout_safely(parses_readme_options.help_text())
        return EXIT_OK
    except parses_readme_options.Cli_Usage_Error as error:
        emit_diagnostic(str(error), log_level, error)
        return EXIT_USAGE_ERROR
    except KeyboardInterrupt:
        emit_diagnostic(
            "Execution received an interrupt signal. Re-run the command when ready.",
            log_level,
        )
        return EXIT_INTERRUPTED
    except Exception as error:
        emit_diagnostic(str(error), log_level, error)
        return EXIT_RUNTIME_ERROR


if __name__ == "__main__":
    raise SystemExit(main())
