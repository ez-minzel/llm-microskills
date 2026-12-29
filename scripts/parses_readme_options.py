# We used snake_case here so scripts and tests import this module directly.
"""Parse and validate command-line options for README catalog updates."""

from __future__ import annotations

import dataclasses
import difflib

import renders_readme_catalog

DEFAULT_COMMAND = "generate-catalog"
VALID_COMMANDS = ("generate-catalog", "verify-catalog")
VALID_OUTPUT_FORMATS = ("text", "json")
VALID_LOG_LEVELS = ("quiet", "normal", "debug")
VALUE_OPTIONS = (
    "--repository-root",
    "--target-path",
    "--output-format",
    "--log-level",
)
FLAG_OPTIONS = ("--simulate", "--help")
ALL_OPTIONS = VALUE_OPTIONS + FLAG_OPTIONS


class Cli_Usage_Error(ValueError):
    """Represent a command-line grammar or option violation."""


class Help_Requested(Exception):
    """Signal that the caller requested help text."""


@dataclasses.dataclass(frozen=True)
class Update_Options:
    command: str
    repository_root: str | None
    target_path: str | None
    is_simulated: bool
    output_format: str
    log_level: str


def help_text() -> str:
    return (
        "Usage: scripts/updates-readme.py [COMMAND] [OPTIONS]\n"
        "\n"
        "Generate or verify full skills and rules catalog tables in README.md.\n"
        "\n"
        "Commands:\n"
        "  generate-catalog          Render skills and rules tables into README.md (default)\n"
        "  verify-catalog            Verify README.md matches repository skills and rules\n"
        "\n"
        "Target options:\n"
        "  --repository-root <path>  Repository root containing skills/ and rules/\n"
        "  --target-path <path>      Target Markdown file inside repository root\n"
        "\n"
        "Execution options:\n"
        "  --simulate                Preview generate-catalog without modifying files\n"
        "\n"
        "Output options:\n"
        "  --output-format <format>  Output format: text or json (default: text)\n"
        "  --log-level <level>       Diagnostic level: quiet, normal, or debug\n"
        "  --help                    Show this help message and exit\n"
        "\n"
        "Examples:\n"
        "  python3 scripts/updates-readme.py generate-catalog\n"
        "  python3 scripts/updates-readme.py generate-catalog --simulate --output-format=json\n"
        "  python3 scripts/updates-readme.py verify-catalog --target-path README.md\n"
    )


def suggested_token(raw_token: str, candidates: tuple[str, ...]) -> str | None:
    matches = difflib.get_close_matches(raw_token, candidates, n=1, cutoff=0.5)
    return matches[0] if matches else None


def validated_choice(value: str, allowed: tuple[str, ...], label: str) -> str:
    if value in allowed:
        return value
    clean_value = renders_readme_catalog.sanitized_terminal_text(value)
    suggestion = suggested_token(clean_value, allowed)
    allowed_text = ", ".join(f"'{item}'" for item in allowed)
    if suggestion is not None:
        raise Cli_Usage_Error(
            f"{label} '{clean_value}' violates allowed values. "
            f"Pass '{suggestion}' or choose from {allowed_text}."
        )
    raise Cli_Usage_Error(
        f"{label} '{clean_value}' violates allowed values. "
        f"Choose from {allowed_text}."
    )


def unknown_option_error(raw_option: str) -> Cli_Usage_Error:
    clean_option = renders_readme_catalog.sanitized_terminal_text(raw_option)
    if (len(clean_option) == 2) and clean_option.startswith("-"):
        if clean_option == "-h":
            return Cli_Usage_Error(
                "Option '-h' uses a single-letter flag. Pass '--help' instead."
            )
        return Cli_Usage_Error(
            f"Option '{clean_option}' uses a single-letter flag. "
            "Pass a full-word option or run with --help."
        )

    suggestion = suggested_token(clean_option, ALL_OPTIONS)
    if suggestion is not None:
        return Cli_Usage_Error(
            f"Option '{clean_option}' matches no known option. "
            f"Pass '{suggestion}' or run with --help."
        )
    return Cli_Usage_Error(
        f"Option '{clean_option}' matches no known option. "
        "Run with --help to inspect supported options."
    )


def parsed_equals_option(token: str) -> tuple[str, str]:
    option_name, option_value = token.split("=", 1)
    if option_name in FLAG_OPTIONS:
        raise Cli_Usage_Error(
            f"Option '{option_name}' accepts no value. "
            f"Pass '{option_name}' without an argument."
        )
    if option_name not in VALUE_OPTIONS:
        raise unknown_option_error(option_name)
    if not option_value:
        raise Cli_Usage_Error(
            f"Option '{option_name}' carries an empty value. "
            f"Pass a non-empty value after '{option_name}='."
        )
    return option_name, option_value


def parsed_option_pair(argv: list[str], index: int) -> tuple[str, str | None, int]:
    token = argv[index]
    if "=" in token:
        option_name, option_value = parsed_equals_option(token)
        return option_name, option_value, index + 1
    if token in FLAG_OPTIONS:
        return token, None, index + 1
    if token not in VALUE_OPTIONS:
        raise unknown_option_error(token)
    if (index + 1) >= len(argv):
        raise Cli_Usage_Error(
            f"Option '{token}' lacks a required value. Pass a value after '{token}'."
        )

    next_value = argv[index + 1]
    if (not next_value) or (next_value in ALL_OPTIONS):
        raise Cli_Usage_Error(
            f"Option '{token}' lacks a valid value. Pass a non-empty value after '{token}'."
        )
    return token, next_value, index + 2


def parsed_command_token(raw_token: str, current_command: str | None) -> str:
    clean_token = renders_readme_catalog.sanitized_terminal_text(raw_token)
    if current_command is not None:
        raise Cli_Usage_Error(
            f"Argument '{clean_token}' matches no positional parameter. "
            "Pass file locations with '--target-path' or '--repository-root'."
        )
    if raw_token in VALID_COMMANDS:
        return raw_token

    suggestion = suggested_token(clean_token, VALID_COMMANDS)
    if suggestion is not None:
        raise Cli_Usage_Error(
            f"Command '{clean_token}' matches no known command. "
            f"Run '{suggestion}' or pass --help."
        )
    raise Cli_Usage_Error(
        f"Command '{clean_token}' matches no known command. "
        "Run 'generate-catalog' or 'verify-catalog'."
    )


def applied_option(
    state: dict[str, object],
    option_name: str,
    option_value: str | None,
) -> None:
    if option_name == "--help":
        raise Help_Requested()
    if option_name == "--simulate":
        state["is_simulated"] = True
        return
    if option_name == "--repository-root":
        state["repository_root"] = str(option_value)
        return
    if option_name == "--target-path":
        state["target_path"] = str(option_value)
        return
    if option_name == "--output-format":
        state["output_format"] = validated_choice(
            str(option_value),
            VALID_OUTPUT_FORMATS,
            "Output format",
        )
        return
    state["log_level"] = validated_choice(
        str(option_value),
        VALID_LOG_LEVELS,
        "Log level",
    )


def built_options(state: dict[str, object]) -> Update_Options:
    raw_command = state["command"]
    chosen_command = raw_command if isinstance(raw_command, str) else DEFAULT_COMMAND
    is_simulated = bool(state["is_simulated"])
    if (chosen_command == "verify-catalog") and is_simulated:
        raise Cli_Usage_Error(
            "Option '--simulate' applies only to 'generate-catalog'. "
            "Omit '--simulate' when running 'verify-catalog'."
        )

    raw_root = state["repository_root"]
    raw_target = state["target_path"]
    return Update_Options(
        command=chosen_command,
        repository_root=raw_root if isinstance(raw_root, str) else None,
        target_path=raw_target if isinstance(raw_target, str) else None,
        is_simulated=is_simulated,
        output_format=str(state["output_format"]),
        log_level=str(state["log_level"]),
    )


def rejected_extra_positional(raw_token: str) -> Cli_Usage_Error:
    extra = renders_readme_catalog.sanitized_terminal_text(raw_token)
    return Cli_Usage_Error(
        f"Argument '{extra}' matches no positional parameter. "
        "Pass file locations with '--target-path' or '--repository-root'."
    )


def parsed_arguments(argv: list[str]) -> Update_Options:
    state: dict[str, object] = {
        "command": None,
        "repository_root": None,
        "target_path": None,
        "is_simulated": False,
        "output_format": "text",
        "log_level": "normal",
    }
    index = 0

    while index < len(argv):
        argument = argv[index]
        if argument == "--":
            if (index + 1) < len(argv):
                raise rejected_extra_positional(argv[index + 1])
            break
        if not argument.startswith("-"):
            current = state["command"]
            state["command"] = parsed_command_token(
                argument,
                current if isinstance(current, str) else None,
            )
            index += 1
            continue
        option_name, option_value, index = parsed_option_pair(argv, index)
        applied_option(state, option_name, option_value)

    return built_options(state)
