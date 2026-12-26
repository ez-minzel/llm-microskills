#!/usr/bin/env bash
# We isolated harness path resolution so installs-skills.sh stays concise.

SUPPORTED_HARNESSES=(
  agents
  antigravity
  claude
  codex
  gemini
  cursor
  copilot
  windsurf
  opencode
)


env_or_default() {
  local raw_value="$1"
  local fallback="$2"
  local trimmed="${raw_value#"${raw_value%%[![:space:]]*}"}"
  trimmed="${trimmed%"${trimmed##*[![:space:]]}"}"

  if [ -z "${trimmed}" ]; then
    printf '%s' "${fallback}"
    return
  fi

  printf '%s' "${trimmed}"
}


canonical_path() {
  local input_path="$1"

  if [ -z "${input_path}" ]; then
    printf ''
    return
  fi

  python3 -c 'import os, sys; print(os.path.realpath(sys.argv[1]))' "${input_path}"
}


extracted_description() {
  local skill_file="$1"

  awk '
    { sub(/\r$/, "") }
    NR == 1 {
      if ($0 !~ /^---[[:space:]]*$/) exit
      in_frontmatter = 1
      next
    }
    in_frontmatter == 1 && /^---[[:space:]]*$/ {
      exit
    }
    in_frontmatter == 1 && /^description:[[:space:]]*/ {
      sub(/^description:[[:space:]]*/, "")
      sub(/[[:space:]]+$/, "")
      len = length($0)
      if (len >= 2) {
        first = substr($0, 1, 1)
        last = substr($0, len, 1)
        if ((first == "\"" && last == "\"") || (first == "\047" && last == "\047")) {
          $0 = substr($0, 2, len - 2)
        }
      }
      print
      exit
    }
  ' < "${skill_file}"
}


stripped_body() {
  local skill_file="$1"

  awk '
    {
      sub(/\r$/, "")
      lines[++n] = $0
    }
    END {
      if (n == 0) exit
      close_idx = 0
      if (lines[1] ~ /^---[[:space:]]*$/) {
        for (i = 2; i <= n; i++) {
          if (lines[i] ~ /^---[[:space:]]*$/) {
            close_idx = i
            break
          }
        }
      }
      start = (close_idx > 0) ? close_idx + 1 : 1
      body_started = 0
      for (i = start; i <= n; i++) {
        if (!body_started && lines[i] ~ /^[[:space:]]*$/) continue
        body_started = 1
        print lines[i]
      }
    }
  ' < "${skill_file}"
}


user_target_directory() {
  local harness="$1"
  local config_base
  config_base="$(env_or_default "${XDG_CONFIG_HOME:-}" "${HOME}/.config")"

  case "${harness}" in
    agents)       printf '%s/.agents/skills' "${HOME}" ;;
    antigravity)  printf '%s/.gemini/config/skills' "${HOME}" ;;
    claude)       printf '%s/.claude/skills' "${HOME}" ;;
    codex)        printf '%s/.agents/skills' "${HOME}" ;;
    gemini)       printf '%s/.gemini/skills' "${HOME}" ;;
    cursor)       printf '%s/.agents/skills' "${HOME}" ;;
    cursor-rules) printf '%s/.cursor/rules' "${HOME}" ;;
    copilot)      printf '%s/.agents/skills' "${HOME}" ;;
    windsurf)     printf '%s/.codeium/windsurf/skills' "${HOME}" ;;
    opencode)     printf '%s/opencode/skills' "${config_base}" ;;
    *)
      emit_diagnostic \
        "Harness '${harness}' lacks support" \
        "Choose a harness from the supported list"
      ;;
  esac
}


project_target_directory() {
  local harness="$1"
  local project_root="$2"
  while [ "${project_root}" != "/" ] \
    && [ "${project_root%/}" != "${project_root}" ]; do
    project_root="${project_root%/}"
  done

  case "${harness}" in
    agents)       printf '%s/.agents/skills' "${project_root}" ;;
    antigravity)  printf '%s/.agents/skills' "${project_root}" ;;
    claude)       printf '%s/.claude/skills' "${project_root}" ;;
    codex)        printf '%s/.agents/skills' "${project_root}" ;;
    gemini)       printf '%s/.agents/skills' "${project_root}" ;;
    cursor)       printf '%s/.agents/skills' "${project_root}" ;;
    cursor-rules) printf '%s/.cursor/rules' "${project_root}" ;;
    copilot)      printf '%s/.agents/skills' "${project_root}" ;;
    windsurf)     printf '%s/.windsurf/skills' "${project_root}" ;;
    opencode)     printf '%s/.agents/skills' "${project_root}" ;;
    *)
      emit_diagnostic \
        "Harness '${harness}' lacks support" \
        "Choose a harness from the supported list"
      ;;
  esac
}


target_directory() {
  local harness="$1"
  local scope="$2"
  local project_root="$3"

  if [ "${scope}" = "user" ]; then
    user_target_directory "${harness}"
    return
  fi

  project_target_directory "${harness}" "${project_root}"
}


user_rules_directory() {
  local harness="$1"
  local claude_base
  local copilot_base
  claude_base="$(env_or_default "${CLAUDE_CONFIG_DIR:-}" "${HOME}/.claude")"
  copilot_base="$(env_or_default "${COPILOT_HOME:-}" "${HOME}/.copilot")"

  case "${harness}" in
    antigravity)         printf '%s/.gemini/config/rules' "${HOME}" ;;
    claude)              printf '%s/rules' "${claude_base}" ;;
    copilot)             printf '%s/instructions' "${copilot_base}" ;;
    cursor|cursor-rules) printf '%s/.cursor/rules' "${HOME}" ;;
    *)                   printf '' ;;
  esac
}


project_rules_directory() {
  local harness="$1"
  local project_root="$2"
  while [ "${project_root}" != "/" ] \
    && [ "${project_root%/}" != "${project_root}" ]; do
    project_root="${project_root%/}"
  done

  case "${harness}" in
    antigravity)         printf '%s/.agents/rules' "${project_root}" ;;
    claude)              printf '%s/.claude/rules' "${project_root}" ;;
    cursor|cursor-rules) printf '%s/.cursor/rules' "${project_root}" ;;
    copilot)             printf '%s/.github/instructions' "${project_root}" ;;
    windsurf)            printf '%s/.windsurf/rules' "${project_root}" ;;
    *)                   printf '' ;;
  esac
}


rules_directory() {
  local harness="$1"
  local scope="$2"
  local project_root="$3"

  if [ "${scope}" = "user" ]; then
    user_rules_directory "${harness}"
    return
  fi

  project_rules_directory "${harness}" "${project_root}"
}


detected_harnesses() {
  local scope="$1"
  local project_root="$2"
  local base_directory="${project_root}"
  local found_harnesses=()

  if [ "${scope}" = "user" ]; then
    base_directory="${HOME}"
  fi

  local codex_base
  local copilot_base
  local config_base
  codex_base="$(env_or_default "${CODEX_HOME:-}" "${HOME}/.codex")"
  copilot_base="$(env_or_default "${COPILOT_HOME:-}" "${HOME}/.copilot")"
  config_base="$(env_or_default "${XDG_CONFIG_HOME:-}" "${HOME}/.config")"

  [ -d "${base_directory}/.claude" ] && found_harnesses+=(claude)
  if [ "${scope}" = "user" ]; then
    if [ -d "${codex_base}" ] || [ -d "/etc/codex" ]; then
      found_harnesses+=(codex)
    fi
  else
    [ -d "${base_directory}/.codex" ] && found_harnesses+=(codex)
  fi
  [ -d "${base_directory}/.gemini" ] && found_harnesses+=(gemini)
  [ -d "${base_directory}/.cursor" ] && found_harnesses+=(cursor)
  [ -d "${base_directory}/.agents" ] && found_harnesses+=(agents)

  if [ "${scope}" = "user" ]; then
    if [ -d "${HOME}/.gemini/antigravity" ] \
      || [ -d "${HOME}/.gemini/antigravity-ide" ] \
      || [ -d "${HOME}/.gemini/config/skills" ] \
      || [ -d "${HOME}/.gemini/config/rules" ] \
      || [ -f "${HOME}/.gemini/config/config.json" ]; then
      found_harnesses+=(antigravity)
    fi
    [ -d "${copilot_base}" ] && found_harnesses+=(copilot)
    [ -d "${HOME}/.codeium/windsurf" ] && found_harnesses+=(windsurf)
    [ -d "${config_base}/opencode" ] \
      && found_harnesses+=(opencode)
  else
    [ -d "${project_root}/.github" ] && found_harnesses+=(copilot)
    [ -d "${project_root}/.windsurf" ] && found_harnesses+=(windsurf)
    [ -d "${project_root}/.opencode" ] && found_harnesses+=(opencode)
  fi

  if [ "${#found_harnesses[@]}" -eq 0 ]; then
    found_harnesses=(agents)
  fi

  printf '%s\n' "${found_harnesses[@]}"
}
