#!/usr/bin/env bash
set -euo pipefail

# We resolved paths relative to this script so invocation works from any folder.
SCRIPT_DIRECTORY="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPOSITORY_ROOT="$(cd "${SCRIPT_DIRECTORY}/.." && pwd)"
SKILLS_ROOT="${REPOSITORY_ROOT}/skills"
RULES_ROOT="${REPOSITORY_ROOT}/rules"

HARNESSES_OPTION="auto"
SCOPE_OPTION="user"
PROJECT_DIRECTORY="$(pwd)"
SKILLS_OPTION=""
OPERATION_OPTION="install"
TRANSFER_MODE="copy"
EXECUTION_MODE="apply"

source "${SCRIPT_DIRECTORY}/resolves-harnesses.sh"


print_usage() {
  cat <<'EOF'
Usage: scripts/installs-skills.sh [OPTIONS]

Install, remove, or list llm-microskills across supported agent harnesses.

Options:
  --harnesses <list>           Comma-separated harnesses, 'auto', or 'all'
                               (default: auto)
                               Supported: agents, antigravity, claude, codex,
                               gemini, cursor, cursor-rules, copilot, windsurf,
                               opencode
  --scope <scope>              Install target: 'user' or 'project'
                               (default: user)
  --project-directory <path>   Project root for project scope (default: pwd)
  --skills <list>              Comma-separated skill names (default: all)
  --operation <action>         Action: 'install', 'remove', or 'list'
                               (default: install)
  --transfer-mode <mode>       Method: 'copy' or 'link' (default: copy)
  --execution-mode <mode>      Run mode: 'apply' or 'preview' (default: apply)
  --help                       Show this help message

Examples:
  ./scripts/installs-skills.sh --harnesses claude,codex,gemini
  ./scripts/installs-skills.sh --harnesses cursor-rules --scope project
  ./scripts/installs-skills.sh --operation remove --harnesses claude
EOF
}


emit_diagnostic() {
  local premise="$1"
  local remediation="$2"

  printf '%s. %s.\n' "${premise}" "${remediation}" >&2
  exit 1
}


list_available_skills() {
  local skill_directory

  for skill_directory in "${SKILLS_ROOT}"/*/; do
    [ -d "${skill_directory}" ] || continue
    basename "${skill_directory}"
  done
}


list_available_rules() {
  local rule_file
  local rules_real

  [ -d "${RULES_ROOT}" ] || return 0
  if [ -L "${RULES_ROOT}" ]; then
    emit_diagnostic \
      "Rules directory '${RULES_ROOT}' is a symlink" \
      "Replace rules/ with a regular directory inside the repository"
  fi
  rules_real="$(canonical_path "${RULES_ROOT}")"
  for rule_file in "${RULES_ROOT}"/*.md; do
    [ -e "${rule_file}" ] || [ -L "${rule_file}" ] || continue
    [ -L "${rule_file}" ] && continue
    [ -f "${rule_file}" ] || continue
    local rule_real
    rule_real="$(canonical_path "${rule_file}")"
    is_within_directory "${rule_real}" "${rules_real}" || continue
    basename "${rule_file}" .md
  done
}


require_value() {
  local option_name="$1"
  local remaining_count="$2"

  if [ "${remaining_count}" -lt 2 ]; then
    emit_diagnostic \
      "Option '${option_name}' lacks a value" \
      "Pass a value after ${option_name} or run with --help"
  fi
}


parse_arguments() {
  while [ "$#" -gt 0 ]; do
    case "$1" in
      --harnesses)
        require_value "$1" "$#"; HARNESSES_OPTION="$2"; shift 2 ;;
      --scope)
        require_value "$1" "$#"; SCOPE_OPTION="$2"; shift 2 ;;
      --project-directory)
        require_value "$1" "$#"; PROJECT_DIRECTORY="$2"; shift 2 ;;
      --skills)
        require_value "$1" "$#"; SKILLS_OPTION="$2"; shift 2 ;;
      --operation)
        require_value "$1" "$#"; OPERATION_OPTION="$2"; shift 2 ;;
      --transfer-mode)
        require_value "$1" "$#"; TRANSFER_MODE="$2"; shift 2 ;;
      --execution-mode)
        require_value "$1" "$#"; EXECUTION_MODE="$2"; shift 2 ;;
      --help)
        print_usage; exit 0 ;;
      *)
        emit_diagnostic \
          "Option '$1' lacks recognition" \
          "Run with --help to inspect valid options"
        ;;
    esac
  done
}


OWNER_MARKER=".llm-microskills-owner"
ACTIVE_TEMP_FILE=""


cleanup_temp_file() {
  if [ -n "${ACTIVE_TEMP_FILE:-}" ]; then
    rm -f -- "${ACTIVE_TEMP_FILE}"
    ACTIVE_TEMP_FILE=""
  fi
}

trap cleanup_temp_file EXIT


yaml_double_quoted() {
  local raw_value="$1"
  local escaped="${raw_value//\\/\\\\}"
  escaped="${escaped//\"/\\\"}"
  printf '"%s"' "${escaped}"
}


is_valid_skill_name() {
  local skill_name="$1"
  [[ "${skill_name}" =~ ^[a-z0-9]+(-[a-z0-9]+)*$ ]]
}


is_within_directory() {
  local candidate="$1"
  local parent="$2"

  case "${candidate}" in
    "${parent}/"*) return 0 ;;
    *) return 1 ;;
  esac
}


assert_safe_target_root() {
  local target_root="$1"
  local stop_root="${HOME}"

  if [ "${SCOPE_OPTION}" = "project" ]; then
    stop_root="${PROJECT_DIRECTORY}"
  fi

  local current="${target_root}"
  while [ -n "${current}" ] && [ "${current}" != "/" ]; do
    if [ -L "${current}" ]; then
      emit_diagnostic \
        "Target directory '${current}' is a symlink" \
        "Replace it with a regular directory before running this script"
    fi
    [ "${current}" = "${stop_root}" ] && break
    local parent
    parent="$(dirname -- "${current}")"
    [ "${parent}" = "${current}" ] && break
    current="${parent}"
  done

  if [ "${SCOPE_OPTION}" = "project" ]; then
    local project_real
    local target_real
    project_real="$(canonical_path "${PROJECT_DIRECTORY}")"
    target_real="$(canonical_path "${target_root}")"
    if [ "${target_real}" != "${project_real}" ] \
      && ! is_within_directory "${target_real}" "${project_real}"; then
      emit_diagnostic \
        "Target directory '${target_root}' escapes project directory" \
        "Use regular directories strictly inside the project directory"
    fi
  fi
}


is_owned_skill_path() {
  local target_path="$1"
  local skills_real
  skills_real="$(canonical_path "${SKILLS_ROOT}")"

  if [ -L "${target_path}" ]; then
    local link_real
    link_real="$(canonical_path "${target_path}")"
    is_within_directory "${link_real}" "${skills_real}"
    return
  fi

  local marker_file="${target_path}/${OWNER_MARKER}"
  [ -d "${target_path}" ] \
    && [ ! -L "${marker_file}" ] \
    && [ -f "${marker_file}" ] \
    && [ "$(cat -- "${marker_file}")" = "llm-microskills" ]
}


is_owned_rule_file() {
  local target_file="$1"
  local expected_file="$2"
  local allowed_root="$3"
  local root_real
  root_real="$(canonical_path "${allowed_root}")"

  if [ -L "${target_file}" ]; then
    local link_real
    link_real="$(canonical_path "${target_file}")"
    is_within_directory "${link_real}" "${root_real}"
    return
  fi

  [ -f "${target_file}" ] && cmp -s -- "${target_file}" "${expected_file}"
}


render_cursor_skill_rule() {
  local source_file="$1"
  local output_file="$2"
  local description
  local quoted_description
  description="$(extracted_description "${source_file}")"
  quoted_description="$(yaml_double_quoted "${description}")"

  {
    printf -- "---\n"
    printf 'description: %s\n' "${quoted_description}"
    printf 'alwaysApply: false\n'
    printf -- "---\n\n"
    stripped_body "${source_file}"
  } > "${output_file}"
}


render_rule_file() {
  local harness="$1"
  local source_file="$2"
  local output_file="$3"
  local description
  local quoted_description
  description="$(extracted_description "${source_file}")"
  quoted_description="$(yaml_double_quoted "${description}")"

  case "${harness}" in
    cursor|cursor-rules)
      {
        printf -- "---\n"
        printf 'description: %s\n' "${quoted_description}"
        printf 'alwaysApply: true\n'
        printf -- "---\n\n"
        stripped_body "${source_file}"
      } > "${output_file}"
      ;;
    copilot)
      {
        printf -- "---\n"
        printf 'description: %s\n' "${quoted_description}"
        printf 'applyTo: "**"\n'
        printf -- "---\n\n"
        stripped_body "${source_file}"
      } > "${output_file}"
      ;;
    windsurf)
      {
        printf -- "---\n"
        printf 'trigger: always_on\n'
        printf 'description: %s\n' "${quoted_description}"
        printf -- "---\n\n"
        stripped_body "${source_file}"
      } > "${output_file}"
      ;;
    *)
      cp -- "${source_file}" "${output_file}"
      ;;
  esac
}


validate_options() {
  if [ "${SCOPE_OPTION}" != "user" ] && [ "${SCOPE_OPTION}" != "project" ]; then
    emit_diagnostic \
      "Scope '${SCOPE_OPTION}' lacks support" \
      "Pass user or project to --scope"
  fi

  if [ "${OPERATION_OPTION}" != "install" ] \
    && [ "${OPERATION_OPTION}" != "remove" ] \
    && [ "${OPERATION_OPTION}" != "list" ]; then
    emit_diagnostic \
      "Operation '${OPERATION_OPTION}' lacks support" \
      "Pass install, remove, or list to --operation"
  fi

  if [ "${TRANSFER_MODE}" != "copy" ] && [ "${TRANSFER_MODE}" != "link" ]; then
    emit_diagnostic \
      "Transfer mode '${TRANSFER_MODE}' lacks support" \
      "Pass copy or link to --transfer-mode"
  fi

  if [ "${EXECUTION_MODE}" != "apply" ] \
    && [ "${EXECUTION_MODE}" != "preview" ]; then
    emit_diagnostic \
      "Execution mode '${EXECUTION_MODE}' lacks support" \
      "Pass apply or preview to --execution-mode"
  fi

  if [ "${OPERATION_OPTION}" != "list" ]; then
    local trimmed_harnesses="${HARNESSES_OPTION#"${HARNESSES_OPTION%%[![:space:]]*}"}"
    trimmed_harnesses="${trimmed_harnesses%"${trimmed_harnesses##*[![:space:]]}"}"
    if [ -z "${trimmed_harnesses}" ]; then
      emit_diagnostic \
        "Option '--harnesses' is empty" \
        "Pass auto, all, or a comma-separated list of supported harnesses"
    fi

    if [ "${SCOPE_OPTION}" = "user" ]; then
      local trimmed_home="${HOME:-}"
      trimmed_home="${trimmed_home#"${trimmed_home%%[![:space:]]*}"}"
      if [ -z "${trimmed_home}" ]; then
        emit_diagnostic \
          "HOME lacks a value" \
          "Set HOME to your user directory before running user-scope actions"
      fi
    else
      local trimmed_project="${PROJECT_DIRECTORY#"${PROJECT_DIRECTORY%%[![:space:]]*}"}"
      if [ -z "${trimmed_project}" ]; then
        emit_diagnostic \
          "Option '--project-directory' is empty" \
          "Pass a valid directory path to --project-directory"
      fi
      while [ "${PROJECT_DIRECTORY}" != "/" ] \
        && [ "${PROJECT_DIRECTORY%/}" != "${PROJECT_DIRECTORY}" ]; do
        PROJECT_DIRECTORY="${PROJECT_DIRECTORY%/}"
      done
    fi
  fi
}


write_cursor_rule() {
  local skill_name="$1"
  local source_file="$2"
  local target_root="$3"
  local target_file="${target_root}/${skill_name}.mdc"

  if [ "${EXECUTION_MODE}" = "preview" ]; then
    printf '  [preview] write %s\n' "${target_file}"
    return
  fi

  assert_safe_target_root "${target_root}"
  local temp_file
  temp_file="$(mktemp)"
  ACTIVE_TEMP_FILE="${temp_file}"
  render_cursor_skill_rule "${source_file}" "${temp_file}"

  if [ -e "${target_file}" ] || [ -L "${target_file}" ]; then
    if ! is_owned_rule_file "${target_file}" "${temp_file}" "${SKILLS_ROOT}"; then
      cleanup_temp_file
      printf '  skipped %s.mdc (existing target lacks ownership)\n' "${skill_name}"
      return
    fi
  fi

  mkdir -p -- "${target_root}"
  rm -f -- "${target_file}"
  mv -- "${temp_file}" "${target_file}"
  ACTIVE_TEMP_FILE=""
  printf '  installed %s.mdc\n' "${skill_name}"
}


remove_cursor_rule() {
  local skill_name="$1"
  local source_file="$2"
  local target_root="$3"
  local target_file="${target_root}/${skill_name}.mdc"

  if [ "${EXECUTION_MODE}" = "preview" ]; then
    printf '  [preview] remove %s\n' "${target_file}"
    return
  fi

  assert_safe_target_root "${target_root}"
  if [ ! -e "${target_file}" ] && [ ! -L "${target_file}" ]; then
    return
  fi

  local temp_file
  temp_file="$(mktemp)"
  ACTIVE_TEMP_FILE="${temp_file}"
  render_cursor_skill_rule "${source_file}" "${temp_file}"
  if ! is_owned_rule_file "${target_file}" "${temp_file}" "${SKILLS_ROOT}"; then
    cleanup_temp_file
    printf '  skipped %s.mdc (existing target lacks ownership)\n' "${skill_name}"
    return
  fi
  cleanup_temp_file

  rm -f -- "${target_file}"
  printf '  removed %s.mdc\n' "${skill_name}"
}


install_skill_directory() {
  local skill_name="$1"
  local source_directory="$2"
  local target_root="$3"
  local target_path="${target_root}/${skill_name}"

  if [ "${EXECUTION_MODE}" = "preview" ]; then
    printf '  [preview] %s %s -> %s\n' \
      "${TRANSFER_MODE}" "${source_directory}" "${target_path}"
    return
  fi

  assert_safe_target_root "${target_root}"
  if [ -e "${target_path}" ] || [ -L "${target_path}" ]; then
    if ! is_owned_skill_path "${target_path}"; then
      printf '  skipped %s (existing target lacks ownership)\n' "${skill_name}"
      return
    fi
  fi

  mkdir -p -- "${target_root}"
  if [ -L "${target_path}" ]; then
    rm -f -- "${target_path}"
  elif [ -d "${target_path}" ]; then
    rm -rf -- "${target_path}"
  fi

  if [ "${TRANSFER_MODE}" = "link" ]; then
    ln -s -- "${source_directory}" "${target_path}"
    printf '  linked %s\n' "${skill_name}"
    return
  fi

  cp -R -- "${source_directory}" "${target_path}"
  printf 'llm-microskills\n' > "${target_path}/${OWNER_MARKER}"
  printf '  installed %s\n' "${skill_name}"
}


remove_skill_directory() {
  local skill_name="$1"
  local target_root="$2"
  local target_path="${target_root}/${skill_name}"

  if [ "${EXECUTION_MODE}" = "preview" ]; then
    printf '  [preview] remove %s\n' "${target_path}"
    return
  fi

  assert_safe_target_root "${target_root}"
  if [ ! -e "${target_path}" ] && [ ! -L "${target_path}" ]; then
    return
  fi

  if ! is_owned_skill_path "${target_path}"; then
    printf '  skipped %s (existing target lacks ownership)\n' "${skill_name}"
    return
  fi

  if [ -L "${target_path}" ]; then
    rm -f -- "${target_path}"
  else
    rm -rf -- "${target_path}"
  fi
  printf '  removed %s\n' "${skill_name}"
}


apply_skill_action() {
  local harness="$1"
  local skill_name="$2"
  local target_root="$3"
  local source_directory="${SKILLS_ROOT}/${skill_name}"

  if [ "${harness}" = "cursor-rules" ] && [ "${OPERATION_OPTION}" = "remove" ]; then
    remove_cursor_rule "${skill_name}" "${source_directory}/SKILL.md" "${target_root}"
    return
  fi

  if [ "${harness}" = "cursor-rules" ]; then
    write_cursor_rule "${skill_name}" "${source_directory}/SKILL.md" "${target_root}"
    return
  fi

  if [ "${OPERATION_OPTION}" = "remove" ]; then
    remove_skill_directory "${skill_name}" "${target_root}"
    return
  fi

  install_skill_directory "${skill_name}" "${source_directory}" "${target_root}"
}


resolve_target_harnesses() {
  TARGET_HARNESSES=()
  local harness

  if [ "${HARNESSES_OPTION}" = "auto" ]; then
    while IFS= read -r harness; do
      [ -n "${harness}" ] && TARGET_HARNESSES+=("${harness}")
    done < <(detected_harnesses "${SCOPE_OPTION}" "${PROJECT_DIRECTORY}")
  elif [ "${HARNESSES_OPTION}" = "all" ]; then
    TARGET_HARNESSES=("${SUPPORTED_HARNESSES[@]}")
  else
    IFS=',' read -r -a TARGET_HARNESSES <<< "${HARNESSES_OPTION}"
  fi

  for harness in "${TARGET_HARNESSES[@]}"; do
    target_directory "${harness}" "${SCOPE_OPTION}" "${PROJECT_DIRECTORY}" > /dev/null
  done
}


resolve_target_skills() {
  TARGET_SKILLS=()
  local skills_real
  skills_real="$(canonical_path "${SKILLS_ROOT}")"

  if [ -z "${SKILLS_OPTION}" ]; then
    local skill
    while IFS= read -r skill; do
      [ -n "${skill}" ] && TARGET_SKILLS+=("${skill}")
    done < <(list_available_skills)
  else
    IFS=',' read -r -a TARGET_SKILLS <<< "${SKILLS_OPTION}"
  fi

  local skill
  for skill in "${TARGET_SKILLS[@]}"; do
    if ! is_valid_skill_name "${skill}"; then
      emit_diagnostic \
        "Skill '${skill}' contains invalid characters" \
        "Use a lowercase kebab-case skill name without paths or slashes"
    fi

    local source_dir="${SKILLS_ROOT}/${skill}"
    local source_manifest="${source_dir}/SKILL.md"
    if [ -L "${source_dir}" ] || [ -L "${source_manifest}" ]; then
      emit_diagnostic \
        "Skill '${skill}' uses a symlink inside skills/" \
        "Replace the symlink with a regular directory and SKILL.md file"
    fi

    if [ ! -d "${source_dir}" ] || [ ! -f "${source_manifest}" ]; then
      emit_diagnostic \
        "Skill '${skill}' lacks a manifest in this repository" \
        "Run with --operation list to inspect available skill names"
    fi

    local source_real
    source_real="$(canonical_path "${source_dir}")"
    if ! is_within_directory "${source_real}" "${skills_real}"; then
      emit_diagnostic \
        "Skill '${skill}' escapes the repository skills directory" \
        "Use a skill directory stored directly inside skills/"
    fi
  done
}


rule_target_file() {
  local harness="$1"
  local rule_name="$2"
  local target_root="$3"

  case "${harness}" in
    cursor|cursor-rules) printf '%s/%s.mdc' "${target_root}" "${rule_name}" ;;
    copilot)             printf '%s/%s.instructions.md' "${target_root}" "${rule_name}" ;;
    *)                   printf '%s/%s.md' "${target_root}" "${rule_name}" ;;
  esac
}


write_rule_file() {
  local harness="$1"
  local rule_name="$2"
  local source_file="$3"
  local target_file="$4"
  local target_root
  target_root="$(dirname -- "${target_file}")"

  if [ "${EXECUTION_MODE}" = "preview" ]; then
    printf '  [preview] rule %s -> %s\n' "${source_file}" "${target_file}"
    return
  fi

  assert_safe_target_root "${target_root}"
  local temp_file
  temp_file="$(mktemp)"
  ACTIVE_TEMP_FILE="${temp_file}"
  render_rule_file "${harness}" "${source_file}" "${temp_file}"

  if [ -e "${target_file}" ] || [ -L "${target_file}" ]; then
    if ! is_owned_rule_file "${target_file}" "${temp_file}" "${RULES_ROOT}"; then
      cleanup_temp_file
      printf '  skipped rule %s (existing target lacks ownership)\n' "$(basename -- "${target_file}")"
      return
    fi
  fi

  mkdir -p -- "${target_root}"
  rm -f -- "${target_file}"

  case "${harness}" in
    cursor|cursor-rules)
      mv -- "${temp_file}" "${target_file}"
      ACTIVE_TEMP_FILE=""
      printf '  installed rule %s.mdc\n' "${rule_name}"
      ;;
    copilot)
      mv -- "${temp_file}" "${target_file}"
      ACTIVE_TEMP_FILE=""
      printf '  installed rule %s.instructions.md\n' "${rule_name}"
      ;;
    windsurf)
      mv -- "${temp_file}" "${target_file}"
      ACTIVE_TEMP_FILE=""
      printf '  installed rule %s.md\n' "${rule_name}"
      ;;
    *)
      cleanup_temp_file
      if [ "${TRANSFER_MODE}" = "link" ]; then
        ln -s -- "${source_file}" "${target_file}"
        printf '  linked rule %s.md\n' "${rule_name}"
        return
      fi
      cp -- "${source_file}" "${target_file}"
      printf '  installed rule %s.md\n' "${rule_name}"
      ;;
  esac
}


apply_rule_action() {
  local harness="$1"
  local rule_name="$2"
  local target_root="$3"
  local source_file="${RULES_ROOT}/${rule_name}.md"
  local target_file
  target_file="$(rule_target_file "${harness}" "${rule_name}" "${target_root}")"

  if [ "${OPERATION_OPTION}" = "remove" ]; then
    if [ "${EXECUTION_MODE}" = "preview" ]; then
      printf '  [preview] remove rule %s\n' "${target_file}"
      return
    fi
    assert_safe_target_root "${target_root}"
    if [ ! -e "${target_file}" ] && [ ! -L "${target_file}" ]; then
      return
    fi
    local temp_file
    temp_file="$(mktemp)"
    ACTIVE_TEMP_FILE="${temp_file}"
    render_rule_file "${harness}" "${source_file}" "${temp_file}"
    if ! is_owned_rule_file "${target_file}" "${temp_file}" "${RULES_ROOT}"; then
      cleanup_temp_file
      printf '  skipped rule %s (existing target lacks ownership)\n' "$(basename -- "${target_file}")"
      return
    fi
    cleanup_temp_file
    rm -f -- "${target_file}"
    printf '  removed rule %s\n' "$(basename -- "${target_file}")"
    return
  fi

  write_rule_file "${harness}" "${rule_name}" "${source_file}" "${target_file}"
}


apply_harness_rules() {
  local harness="$1"
  local rule_root="$2"
  shift 2
  local rule_name

  if [ -z "${rule_root}" ]; then
    if [ "${harness}" = "opencode" ]; then
      printf '[%s] (%s) rules -> skipped (use AGENTS.md or opencode.jsonc instructions)\n' \
        "${harness}" "${SCOPE_OPTION}"
      return
    fi
    printf '[%s] (%s) rules -> skipped (include rules/*.md in AGENTS.md/GEMINI.md)\n' \
      "${harness}" "${SCOPE_OPTION}"
    return
  fi

  printf '[%s] (%s) rules -> %s\n' "${harness}" "${SCOPE_OPTION}" "${rule_root}"
  for rule_name in "$@"; do
    apply_rule_action "${harness}" "${rule_name}" "${rule_root}"
  done
}


main() {
  parse_arguments "$@"
  validate_options

  if [ "${OPERATION_OPTION}" = "list" ]; then
    list_available_skills
    return
  fi

  resolve_target_harnesses
  resolve_target_skills
  local target_rules=()
  if [ -z "${SKILLS_OPTION}" ]; then
    local rule_name
    while IFS= read -r rule_name; do
      [ -n "${rule_name}" ] && target_rules+=("${rule_name}")
    done < <(list_available_rules)
  fi

  local newline=$'\n'
  local seen_roots="${newline}"
  local seen_rule_roots="${newline}"
  local harness
  local skill
  local target_root
  local rule_root
  for harness in "${TARGET_HARNESSES[@]}"; do
    target_root="$(target_directory "${harness}" "${SCOPE_OPTION}" "${PROJECT_DIRECTORY}")"
    local target_key
    target_key="$(canonical_path "${target_root}")"
    case "${seen_roots}" in
      *"${newline}${target_key}${newline}"*)
        printf '[%s] (%s) -> %s (already processed)\n' \
          "${harness}" "${SCOPE_OPTION}" "${target_root}"
        ;;
      *)
        seen_roots="${seen_roots}${target_key}${newline}"
        printf '[%s] (%s) -> %s\n' "${harness}" "${SCOPE_OPTION}" "${target_root}"
        for skill in "${TARGET_SKILLS[@]}"; do
          apply_skill_action "${harness}" "${skill}" "${target_root}"
        done
        ;;
    esac

    [ "${#target_rules[@]}" -eq 0 ] && continue
    rule_root="$(rules_directory "${harness}" "${SCOPE_OPTION}" "${PROJECT_DIRECTORY}")"
    if [ -n "${rule_root}" ]; then
      local rule_key
      rule_key="$(canonical_path "${rule_root}")"
      case "${seen_rule_roots}" in
        *"${newline}${rule_key}${newline}"*) continue ;;
      esac
      seen_rule_roots="${seen_rule_roots}${rule_key}${newline}"
    fi
    apply_harness_rules "${harness}" "${rule_root}" "${target_rules[@]}"
  done
}


main "$@"
