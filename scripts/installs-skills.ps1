<#
.SYNOPSIS
    Install, remove, or list llm-microskills across agent harnesses on Windows.

.EXAMPLE
    .\scripts\installs-skills.ps1 -Harnesses claude,codex,gemini
    .\scripts\installs-skills.ps1 -Harnesses cursor-rules -Scope project
    .\scripts\installs-skills.ps1 -Operation remove -Harnesses claude
#>

[CmdletBinding()]
param(
    [string[]]$Harnesses = @("auto"),
    [ValidateSet("user", "project")]
    [string]$Scope = "user",
    [string]$ProjectDirectory = (Get-Location).Path,
    [string[]]$Skills = @(),
    [ValidateSet("install", "remove", "list")]
    [string]$Operation = "install",
    [ValidateSet("copy", "link")]
    [string]$TransferMode = "copy",
    [ValidateSet("apply", "preview")]
    [string]$ExecutionMode = "apply"
)

$ErrorActionPreference = "Stop"
$REPOSITORY_ROOT = Split-Path -Parent $PSScriptRoot
$SKILLS_ROOT = Join-Path $REPOSITORY_ROOT "skills"
$RULES_ROOT = Join-Path $REPOSITORY_ROOT "rules"
$SUPPORTED_HARNESSES = @(
    "agents",
    "antigravity",
    "claude",
    "codex",
    "gemini",
    "cursor",
    "copilot",
    "windsurf",
    "opencode"
)


$OWNER_MARKER = ".llm-microskills-owner"
$UTF8_NO_BOM = [System.Text.UTF8Encoding]::new($false)
$PATH_COMPARER = if ($IsWindows) {
    [StringComparer]::OrdinalIgnoreCase
} else {
    [StringComparer]::Ordinal
}


function emit_diagnostic([string]$premise, [string]$remediation) {
    throw "$premise. $remediation."
}


function is_valid_skill_name([string]$skill_name) {
    return $skill_name -match '\A[a-z0-9]+(-[a-z0-9]+)*\z'
}


function normalized_path([string]$raw_path) {
    $full = [System.IO.Path]::GetFullPath($raw_path)
    return $full.TrimEnd([System.IO.Path]::DirectorySeparatorChar, [System.IO.Path]::AltDirectorySeparatorChar)
}


function is_within_directory([string]$candidate, [string]$parent) {
    $parent_norm = normalized_path $parent
    $cand_norm = normalized_path $candidate
    $prefix = $parent_norm + [System.IO.Path]::DirectorySeparatorChar
    $comparison = if ($IsWindows) {
        [StringComparison]::OrdinalIgnoreCase
    } else {
        [StringComparison]::Ordinal
    }
    return $cand_norm.StartsWith($prefix, $comparison)
}


function path_exists_literal([string]$target_path) {
    return Test-Path -LiteralPath $target_path
}


function is_reparse_point([string]$target_path) {
    if (-not (path_exists_literal $target_path)) { return $false }
    $item = Get-Item -LiteralPath $target_path -Force
    return [bool]($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint)
}


function resolved_link_target([string]$link_path) {
    $current = normalized_path $link_path
    $hops = 0
    while ((is_reparse_point $current) -and ($hops -lt 40)) {
        $item = Get-Item -LiteralPath $current -Force
        if ($item.PSObject.Methods.Match("ResolveLinkTarget").Count -gt 0) {
            $final_info = $item.ResolveLinkTarget($true)
            if ($null -eq $final_info) { return "" }
            return normalized_path $final_info.FullName
        }
        $target = $item.Target
        if ($target -is [array]) { $target = $target[0] }
        if ([string]::IsNullOrEmpty($target)) { return "" }
        if (-not [System.IO.Path]::IsPathRooted($target)) {
            $target = Join-Path (Split-Path -Parent $current) $target
        }
        $current = normalized_path $target
        $hops += 1
    }
    if (is_reparse_point $current) { return "" }
    return $current
}


function assert_safe_target_root([string]$target_root) {
    $stop_root = if ($Scope -eq "project") {
        normalized_path $ProjectDirectory
    } else {
        normalized_path $HOME
    }
    $current = normalized_path $target_root
    while (-not [string]::IsNullOrEmpty($current)) {
        if (is_reparse_point $current) {
            emit_diagnostic `
                "Target directory '$current' is a symlink" `
                "Replace it with a regular directory before running this script"
        }
        if ($PATH_COMPARER.Equals($current, $stop_root)) { break }
        $parent = Split-Path -Parent $current
        if ([string]::IsNullOrEmpty($parent) -or $PATH_COMPARER.Equals($parent, $current)) {
            break
        }
        $current = normalized_path $parent
    }
}


function is_owned_skill_path([string]$target_path) {
    if (is_reparse_point $target_path) {
        $target_real = resolved_link_target $target_path
        if ([string]::IsNullOrEmpty($target_real)) { return $false }
        return is_within_directory $target_real $SKILLS_ROOT
    }

    $marker_path = Join-Path $target_path $OWNER_MARKER
    if (-not (Test-Path -LiteralPath $target_path -PathType Container)) { return $false }
    if (is_reparse_point $marker_path) { return $false }
    if (-not (Test-Path -LiteralPath $marker_path -PathType Leaf)) { return $false }
    $marker_text = [System.IO.File]::ReadAllText($marker_path, [System.Text.Encoding]::UTF8).Trim()
    return [string]::Equals($marker_text, "llm-microskills", [StringComparison]::Ordinal)
}


function is_owned_rule_file([string]$target_file, [string]$expected_content, [string]$allowed_root) {
    if (is_reparse_point $target_file) {
        $target_real = resolved_link_target $target_file
        if ([string]::IsNullOrEmpty($target_real)) { return $false }
        return is_within_directory $target_real $allowed_root
    }

    if (-not (Test-Path -LiteralPath $target_file -PathType Leaf)) { return $false }
    $existing = [System.IO.File]::ReadAllText($target_file, [System.Text.Encoding]::UTF8)
    return [string]::Equals($existing, $expected_content, [StringComparison]::Ordinal)
}


function available_skills {
    if (is_reparse_point $SKILLS_ROOT) {
        emit_diagnostic `
            "Skills directory '$SKILLS_ROOT' is a symlink" `
            "Replace skills/ with a regular directory inside the repository"
    }
    return @(
        Get-ChildItem -LiteralPath $SKILLS_ROOT -Directory |
            Where-Object { -not (is_reparse_point $_.FullName) } |
            Select-Object -ExpandProperty Name
    )
}


function available_rules {
    if (-not (Test-Path -LiteralPath $RULES_ROOT)) { return @() }
    if (is_reparse_point $RULES_ROOT) {
        emit_diagnostic `
            "Rules directory '$RULES_ROOT' is a symlink" `
            "Replace rules/ with a regular directory inside the repository"
    }
    return @(
        Get-ChildItem -LiteralPath $RULES_ROOT -Filter "*.md" -File |
            Where-Object {
                (-not (is_reparse_point $_.FullName)) -and
                    (is_within_directory $_.FullName $RULES_ROOT)
            } |
            Select-Object -ExpandProperty BaseName
    )
}


function config_home {
    if (-not [string]::IsNullOrWhiteSpace($env:XDG_CONFIG_HOME)) {
        return $env:XDG_CONFIG_HOME.Trim()
    }

    return Join-Path $HOME ".config"
}


function codex_home {
    if (-not [string]::IsNullOrWhiteSpace($env:CODEX_HOME)) {
        return $env:CODEX_HOME.Trim()
    }

    return Join-Path $HOME ".codex"
}


function copilot_home {
    if (-not [string]::IsNullOrWhiteSpace($env:COPILOT_HOME)) {
        return $env:COPILOT_HOME.Trim()
    }

    return Join-Path $HOME ".copilot"
}


function user_target_directory([string]$harness) {
    $opencode_skills = Join-Path (config_home) "opencode\skills"

    switch ($harness) {
        "agents"       { return Join-Path $HOME ".agents\skills" }
        "antigravity"  { return Join-Path $HOME ".gemini\config\skills" }
        "claude"       { return Join-Path $HOME ".claude\skills" }
        "codex"        { return Join-Path $HOME ".agents\skills" }
        "gemini"       { return Join-Path $HOME ".gemini\skills" }
        "cursor"       { return Join-Path $HOME ".agents\skills" }
        "cursor-rules" { return Join-Path $HOME ".cursor\rules" }
        "copilot"      { return Join-Path $HOME ".agents\skills" }
        "windsurf"     { return Join-Path $HOME ".codeium\windsurf\skills" }
        "opencode"     { return $opencode_skills }
        default {
            emit_diagnostic `
                "Harness '$harness' lacks support" `
                "Choose a harness from the supported list"
        }
    }
}


function project_target_directory([string]$harness, [string]$project_root) {
    switch ($harness) {
        "agents"       { return Join-Path $project_root ".agents\skills" }
        "antigravity"  { return Join-Path $project_root ".agents\skills" }
        "claude"       { return Join-Path $project_root ".claude\skills" }
        "codex"        { return Join-Path $project_root ".agents\skills" }
        "gemini"       { return Join-Path $project_root ".agents\skills" }
        "cursor"       { return Join-Path $project_root ".agents\skills" }
        "cursor-rules" { return Join-Path $project_root ".cursor\rules" }
        "copilot"      { return Join-Path $project_root ".agents\skills" }
        "windsurf"     { return Join-Path $project_root ".windsurf\skills" }
        "opencode"     { return Join-Path $project_root ".agents\skills" }
        default {
            emit_diagnostic `
                "Harness '$harness' lacks support" `
                "Choose a harness from the supported list"
        }
    }
}


function target_directory([string]$harness, [string]$scope, [string]$root) {
    if ($scope -eq "user") {
        return user_target_directory $harness
    }

    return project_target_directory $harness $root
}


function rules_directory([string]$harness, [string]$scope, [string]$root) {
    if ($scope -eq "user") {
        $claude_dir = if (-not [string]::IsNullOrWhiteSpace($env:CLAUDE_CONFIG_DIR)) {
            $env:CLAUDE_CONFIG_DIR.Trim()
        } else {
            Join-Path $HOME ".claude"
        }
        switch ($harness) {
            "antigravity"  { return Join-Path $HOME ".gemini\config\rules" }
            "claude"       { return Join-Path $claude_dir "rules" }
            "copilot"      { return Join-Path (copilot_home) "instructions" }
            "cursor"       { return Join-Path $HOME ".cursor\rules" }
            "cursor-rules" { return Join-Path $HOME ".cursor\rules" }
            default        { return "" }
        }
    }

    switch ($harness) {
        "antigravity"  { return Join-Path $root ".agents\rules" }
        "claude"       { return Join-Path $root ".claude\rules" }
        "cursor"       { return Join-Path $root ".cursor\rules" }
        "cursor-rules" { return Join-Path $root ".cursor\rules" }
        "copilot"      { return Join-Path $root ".github\instructions" }
        "windsurf"     { return Join-Path $root ".windsurf\rules" }
        default        { return "" }
    }
}


function detected_harnesses([string]$scope, [string]$project_root) {
    $base_directory = if ($scope -eq "user") { $HOME } else { $project_root }
    $codex_folder = if ($scope -eq "user") {
        codex_home
    } else {
        Join-Path $project_root ".codex"
    }
    $copilot_folder = if ($scope -eq "user") {
        copilot_home
    } else {
        Join-Path $project_root ".github"
    }
    $windsurf_folder = if ($scope -eq "user") {
        ".codeium\windsurf"
    } else {
        ".windsurf"
    }
    $opencode_folder = if ($scope -eq "user") {
        Join-Path (config_home) "opencode"
    } else {
        Join-Path $project_root ".opencode"
    }

    $candidates = [ordered]@{
        claude   = Join-Path $base_directory ".claude"
        codex    = $codex_folder
        gemini   = Join-Path $base_directory ".gemini"
        cursor   = Join-Path $base_directory ".cursor"
        copilot  = $copilot_folder
        windsurf = Join-Path $base_directory $windsurf_folder
        opencode = $opencode_folder
        agents   = Join-Path $base_directory ".agents"
    }

    $found_harnesses = @()
    foreach ($entry in $candidates.GetEnumerator()) {
        if (Test-Path -LiteralPath $entry.Value) { $found_harnesses += $entry.Key }
    }

    if ($scope -eq "user") {
        $agy_paths = @(
            (Join-Path $HOME ".gemini\antigravity"),
            (Join-Path $HOME ".gemini\antigravity-ide"),
            (Join-Path $HOME ".gemini\config\skills"),
            (Join-Path $HOME ".gemini\config\rules"),
            (Join-Path $HOME ".gemini\config\config.json")
        )
        if ($agy_paths | Where-Object { Test-Path -LiteralPath $_ }) {
            $found_harnesses += "antigravity"
        }
    }

    if ($found_harnesses.Count -eq 0) { return @("agents") }
    return $found_harnesses
}


function split_markdown([string]$source_file) {
    $raw_text = [System.IO.File]::ReadAllText($source_file, [System.Text.Encoding]::UTF8)
    if ($null -eq $raw_text) { $raw_text = "" }
    $pattern = '(?s)\A---\r?\n(.*?)\r?\n---\r?\n?(.*)\z'
    $frontmatter_match = [regex]::Match($raw_text, $pattern)

    $description = ""
    $body_text = $raw_text
    if ($frontmatter_match.Success) {
        $frontmatter = $frontmatter_match.Groups[1].Value
        $body_text = $frontmatter_match.Groups[2].Value.TrimStart("`r", "`n")
        $desc_match = [regex]::Match($frontmatter, '(?m)^description:[ \t]*(.+?)[ \t]*\r?$')
        if ($desc_match.Success) {
            $val = $desc_match.Groups[1].Value
            if ($val.Length -ge 2) {
                $first = $val[0]
                $last = $val[$val.Length - 1]
                if (($first -eq '"' -and $last -eq '"') -or ($first -eq "'" -and $last -eq "'")) {
                    $val = $val.Substring(1, $val.Length - 2)
                }
            }
            $description = $val
        }
    }

    return @{ Description = $description; Body = $body_text }
}


function yaml_double_quoted([string]$raw_value) {
    $escaped = $raw_value.Replace('\', '\\').Replace('"', '\"')
    return "`"$escaped`""
}


function formatted_cursor_rule([string]$source_file, [bool]$always_apply = $false) {
    $parts = split_markdown $source_file
    $quoted_desc = yaml_double_quoted $parts.Description
    $flag = if ($always_apply) { "true" } else { "false" }
    return "---`ndescription: $quoted_desc`nalwaysApply: $flag`n---`n`n$($parts.Body)"
}


function formatted_rule_content([string]$harness, [string]$source_file) {
    $parts = split_markdown $source_file
    $quoted_desc = yaml_double_quoted $parts.Description
    switch ($harness) {
        "cursor"       { return formatted_cursor_rule $source_file $true }
        "cursor-rules" { return formatted_cursor_rule $source_file $true }
        "copilot" {
            return "---`ndescription: $quoted_desc`napplyTo: `"**`"`n---`n`n$($parts.Body)"
        }
        "windsurf" {
            return "---`ntrigger: always_on`ndescription: $quoted_desc`n---`n`n$($parts.Body)"
        }
        default { return [System.IO.File]::ReadAllText($source_file, [System.Text.Encoding]::UTF8) }
    }
}


function rule_target_file([string]$harness, [string]$rule_name, [string]$rule_root) {
    switch ($harness) {
        "cursor"       { return Join-Path $rule_root "$rule_name.mdc" }
        "cursor-rules" { return Join-Path $rule_root "$rule_name.mdc" }
        "copilot"      { return Join-Path $rule_root "$rule_name.instructions.md" }
        default        { return Join-Path $rule_root "$rule_name.md" }
    }
}


function apply_rule_action([string]$harness, [string]$rule_name, [string]$rule_root) {
    $source_file = Join-Path $RULES_ROOT "$rule_name.md"
    $target_file = rule_target_file $harness $rule_name $rule_root
    $expected = formatted_rule_content $harness $source_file

    if ($Operation -eq "remove") {
        if ($ExecutionMode -eq "preview") {
            Write-Output "  [preview] remove rule $target_file"
            return
        }
        assert_safe_target_root $rule_root
        if (-not (path_exists_literal $target_file)) { return }
        if (-not (is_owned_rule_file $target_file $expected $RULES_ROOT)) {
            Write-Output "  skipped rule $(Split-Path -Leaf $target_file) (existing target lacks ownership)"
            return
        }
        Remove-Item -LiteralPath $target_file -Force
        Write-Output "  removed rule $(Split-Path -Leaf $target_file)"
        return
    }

    if ($ExecutionMode -eq "preview") {
        Write-Output "  [preview] rule $source_file -> $target_file"
        return
    }

    assert_safe_target_root $rule_root
    if ((path_exists_literal $target_file) -and (-not (is_owned_rule_file $target_file $expected $RULES_ROOT))) {
        Write-Output "  skipped rule $(Split-Path -Leaf $target_file) (existing target lacks ownership)"
        return
    }

    [System.IO.Directory]::CreateDirectory($rule_root) | Out-Null
    if (path_exists_literal $target_file) { Remove-Item -LiteralPath $target_file -Force }

    if (($harness -in @("antigravity", "claude")) -and ($TransferMode -eq "link")) {
        New-Item -ItemType SymbolicLink -Path $target_file -Target $source_file | Out-Null
        Write-Output "  linked rule $rule_name.md"
        return
    }

    [System.IO.File]::WriteAllText($target_file, $expected, $UTF8_NO_BOM)
    Write-Output "  installed rule $(Split-Path -Leaf $target_file)"
}


function write_cursor_rule(
    [string]$skill_name,
    [string]$source_file,
    [string]$target_root
) {
    $target_file = Join-Path $target_root "$skill_name.mdc"
    if ($ExecutionMode -eq "preview") {
        Write-Output "  [preview] write $target_file"
        return
    }

    assert_safe_target_root $target_root
    $rule_content = formatted_cursor_rule $source_file
    if ((path_exists_literal $target_file) -and (-not (is_owned_rule_file $target_file $rule_content $SKILLS_ROOT))) {
        Write-Output "  skipped $skill_name.mdc (existing target lacks ownership)"
        return
    }

    [System.IO.Directory]::CreateDirectory($target_root) | Out-Null
    if (path_exists_literal $target_file) { Remove-Item -LiteralPath $target_file -Force }
    [System.IO.File]::WriteAllText($target_file, $rule_content, $UTF8_NO_BOM)
    Write-Output "  installed $skill_name.mdc"
}


function remove_cursor_rule([string]$skill_name, [string]$source_file, [string]$target_root) {
    $target_file = Join-Path $target_root "$skill_name.mdc"
    if ($ExecutionMode -eq "preview") {
        Write-Output "  [preview] remove $target_file"
        return
    }

    assert_safe_target_root $target_root
    if (-not (path_exists_literal $target_file)) { return }
    $rule_content = formatted_cursor_rule $source_file
    if (-not (is_owned_rule_file $target_file $rule_content $SKILLS_ROOT)) {
        Write-Output "  skipped $skill_name.mdc (existing target lacks ownership)"
        return
    }

    Remove-Item -LiteralPath $target_file -Force
    Write-Output "  removed $skill_name.mdc"
}


function install_skill_directory(
    [string]$skill_name,
    [string]$source_directory,
    [string]$target_root
) {
    $target_path = Join-Path $target_root $skill_name
    if ($ExecutionMode -eq "preview") {
        Write-Output "  [preview] $TransferMode $source_directory -> $target_path"
        return
    }

    assert_safe_target_root $target_root
    if ((path_exists_literal $target_path) -and (-not (is_owned_skill_path $target_path))) {
        Write-Output "  skipped $skill_name (existing target lacks ownership)"
        return
    }

    [System.IO.Directory]::CreateDirectory($target_root) | Out-Null
    if (is_reparse_point $target_path) {
        Remove-Item -LiteralPath $target_path -Force
    } elseif (path_exists_literal $target_path) {
        Remove-Item -LiteralPath $target_path -Recurse -Force
    }

    if ($TransferMode -eq "link") {
        New-Item -ItemType SymbolicLink -Path $target_path -Target $source_directory | Out-Null
        Write-Output "  linked $skill_name"
        return
    }

    Copy-Item -LiteralPath $source_directory -Destination $target_path -Recurse -Force
    $marker_path = Join-Path $target_path $OWNER_MARKER
    [System.IO.File]::WriteAllText($marker_path, "llm-microskills`n", $UTF8_NO_BOM)
    Write-Output "  installed $skill_name"
}


function remove_skill_directory([string]$skill_name, [string]$target_root) {
    $target_path = Join-Path $target_root $skill_name
    if ($ExecutionMode -eq "preview") {
        Write-Output "  [preview] remove $target_path"
        return
    }

    assert_safe_target_root $target_root
    if (-not (path_exists_literal $target_path)) { return }
    if (-not (is_owned_skill_path $target_path)) {
        Write-Output "  skipped $skill_name (existing target lacks ownership)"
        return
    }

    if (is_reparse_point $target_path) {
        Remove-Item -LiteralPath $target_path -Force
    } else {
        Remove-Item -LiteralPath $target_path -Recurse -Force
    }
    Write-Output "  removed $skill_name"
}


function apply_skill_action(
    [string]$harness,
    [string]$skill_name,
    [string]$target_root
) {
    $source_directory = Join-Path $SKILLS_ROOT $skill_name
    $source_file = Join-Path $source_directory "SKILL.md"

    if (($harness -eq "cursor-rules") -and ($Operation -eq "remove")) {
        remove_cursor_rule $skill_name $source_file $target_root
        return
    }

    if ($harness -eq "cursor-rules") {
        write_cursor_rule $skill_name $source_file $target_root
        return
    }

    if ($Operation -eq "remove") {
        remove_skill_directory $skill_name $target_root
        return
    }

    install_skill_directory $skill_name $source_directory $target_root
}


function split_entries([string[]]$entries) {
    return @(
        $entries |
            ForEach-Object { $_.Split(",") } |
            ForEach-Object { $_.Trim() } |
            Where-Object { $_ }
    )
}


function resolved_harnesses {
    if (($Scope -eq "project") -and [string]::IsNullOrWhiteSpace($ProjectDirectory)) {
        emit_diagnostic `
            "Option '-ProjectDirectory' is empty" `
            "Pass a valid directory path to -ProjectDirectory"
    }

    $requested = @(split_entries $Harnesses)
    if ($requested.Count -eq 0) {
        emit_diagnostic `
            "Option '-Harnesses' is empty" `
            "Pass auto, all, or a comma-separated list of supported harnesses"
    }

    if (($requested.Count -eq 1) -and ($requested[0] -eq "auto")) {
        $resolved = @(detected_harnesses $Scope $ProjectDirectory)
    } elseif (($requested.Count -eq 1) -and ($requested[0] -eq "all")) {
        $resolved = @($SUPPORTED_HARNESSES)
    } else {
        $resolved = @($requested)
    }

    foreach ($harness_name in $resolved) {
        target_directory $harness_name $Scope $ProjectDirectory | Out-Null
    }

    return $resolved
}


function resolved_skills {
    $requested_skills = @(split_entries $Skills)
    if ($requested_skills.Count -eq 0) {
        $requested_skills = @(available_skills)
    }

    foreach ($skill_name in $requested_skills) {
        if (-not (is_valid_skill_name $skill_name)) {
            emit_diagnostic `
                "Skill '$skill_name' contains invalid characters" `
                "Use a lowercase kebab-case skill name without paths or slashes"
        }

        $source_dir = Join-Path $SKILLS_ROOT $skill_name
        $manifest_path = Join-Path $source_dir "SKILL.md"
        if ((is_reparse_point $source_dir) -or (is_reparse_point $manifest_path)) {
            emit_diagnostic `
                "Skill '$skill_name' uses a symlink inside skills/" `
                "Replace the symlink with a regular directory and SKILL.md file"
        }

        if (-not (Test-Path -LiteralPath $manifest_path -PathType Leaf)) {
            emit_diagnostic `
                "Skill '$skill_name' lacks a manifest in this repository" `
                "Run with -Operation list to inspect available skill names"
        }

        if (-not (is_within_directory $source_dir $SKILLS_ROOT)) {
            emit_diagnostic `
                "Skill '$skill_name' escapes the repository skills directory" `
                "Use a skill directory stored directly inside skills/"
        }
    }

    return $requested_skills
}


if ($Operation -eq "list") {
    available_skills | ForEach-Object { Write-Output $_ }
    exit 0
}

$target_harnesses = resolved_harnesses
$target_skills = resolved_skills
$has_skill_filter = (split_entries $Skills).Count -gt 0
$target_rules = if ($has_skill_filter) { @() } else { available_rules }
$seen_roots = [System.Collections.Generic.HashSet[string]]::new($PATH_COMPARER)
$seen_rule_roots = [System.Collections.Generic.HashSet[string]]::new($PATH_COMPARER)

foreach ($harness in $target_harnesses) {
    $target_root = target_directory $harness $Scope $ProjectDirectory
    $target_key = normalized_path $target_root
    if (-not $seen_roots.Add($target_key)) {
        Write-Output "[$harness] ($Scope) -> $target_root (already processed)"
    } else {
        Write-Output "[$harness] ($Scope) -> $target_root"

        foreach ($skill_name in $target_skills) {
            apply_skill_action $harness $skill_name $target_root
        }
    }

    if ($target_rules.Count -eq 0) { continue }
    $rule_root = rules_directory $harness $Scope $ProjectDirectory
    if ([string]::IsNullOrEmpty($rule_root)) {
        if ($harness -eq "opencode") {
            Write-Output "[$harness] ($Scope) rules -> skipped (use AGENTS.md or opencode.jsonc instructions)"
        } else {
            Write-Output "[$harness] ($Scope) rules -> skipped (include rules/*.md in AGENTS.md/GEMINI.md)"
        }
        continue
    }
    $rule_key = normalized_path $rule_root
    if (-not $seen_rule_roots.Add($rule_key)) { continue }
    Write-Output "[$harness] ($Scope) rules -> $rule_root"
    foreach ($rule_name in $target_rules) {
        apply_rule_action $harness $rule_name $rule_root
    }
}
