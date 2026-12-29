#!/usr/bin/env python3
"""Generate Jekyll data files for rules and skills from repository sources."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request

REPOSITORY_ROOT = pathlib.Path(__file__).resolve().parent.parent
RULES_ROOT = REPOSITORY_ROOT / "rules"
SKILLS_ROOT = REPOSITORY_ROOT / "skills"
OUTPUT_ROOT = REPOSITORY_ROOT / "docs" / "_data"
TOKEN_CACHE_PATH = REPOSITORY_ROOT / "docs" / "_token-counts.json"
BLOB_BASE = "https://github.com/ez-minzel/llm-microskills/blob/main"
GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
MODEL_PATTERN = re.compile(r"^[A-Za-z0-9._-]+$")


def loaded_validator_module():
    validator_path = pathlib.Path(__file__).resolve().parent / "validates-skills.py"
    spec = importlib.util.spec_from_file_location("validates_skills", validator_path)
    if (spec is None) or (spec.loader is None):
        raise RuntimeError(
            "Validator module failed to load. "
            "Check that scripts/validates-skills.py exists."
        )
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def is_safe_subpath(candidate: pathlib.Path, root: pathlib.Path) -> bool:
    try:
        candidate.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def encoded_blob_url(relative_url_path: str) -> str:
    encoded_segments = [
        urllib.parse.quote(segment, safe="")
        for segment in relative_url_path.split("/")
    ]
    return f"{BLOB_BASE}/{'/'.join(encoded_segments)}"


def frontmatter_section(normalized_text: str) -> str | None:
    if not normalized_text.startswith("---\n"):
        return None
    rest = normalized_text[4:]
    if rest.startswith("---\n") or (rest == "---"):
        return ""
    if "\n---\n" in rest:
        return rest.split("\n---\n", 1)[0]
    if rest.endswith("\n---"):
        return rest[:-4]
    return None


def ensured_source_root(
    root_path: pathlib.Path,
    label: str,
    validator_module,
    repository_root: pathlib.Path | None = None,
) -> bool:
    repo_boundary = repository_root if repository_root is not None else REPOSITORY_ROOT
    if root_path.is_symlink():
        raise validator_module.Validation_Error(
            f"Source directory '{label}' uses a symlink. "
            f"Replace {label} with a regular directory inside the repository."
        )
    if not root_path.exists():
        return False
    if (not root_path.is_dir()) or (not is_safe_subpath(root_path, repo_boundary)):
        raise validator_module.Validation_Error(
            f"Source directory '{label}' is invalid or escapes the repository. "
            f"Store {label} as a regular directory inside the repository."
        )
    return True


def ensured_output_directory(validator_module) -> None:
    for directory in (OUTPUT_ROOT.parent, OUTPUT_ROOT):
        if directory.is_symlink():
            raise validator_module.Validation_Error(
                f"Output path '{directory.name}' uses a symlink. "
                "Replace it with a regular directory inside the repository."
            )
    if OUTPUT_ROOT.exists() and (not OUTPUT_ROOT.is_dir()):
        raise validator_module.Validation_Error(
            "Output path 'docs/_data' is not a directory. "
            "Remove the conflicting file before running the generator."
        )
    if not is_safe_subpath(OUTPUT_ROOT, REPOSITORY_ROOT):
        raise validator_module.Validation_Error(
            "Output path 'docs/_data' escapes the repository root. "
            "Keep output directories inside the repository."
        )
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)


class No_Redirect_Handler(urllib.request.HTTPRedirectHandler):
    """Reject HTTP redirects so API credentials never forward across origins."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        del msg, newurl
        raise urllib.error.HTTPError(
            req.full_url,
            code,
            f"Unexpected HTTP {code} redirect",
            headers,
            fp,
        )


def has_symlink_in_chain(target_path: pathlib.Path, stop_root: pathlib.Path) -> bool:
    current = target_path
    stop_resolved = stop_root.resolve()
    while True:
        if current.is_symlink():
            return True
        if (current in (stop_root, stop_resolved)) or (current.parent == current):
            return False
        current = current.parent


def write_json_file_atomically(
    target_path: pathlib.Path,
    payload: object,
    validator_module,
    allowed_root: pathlib.Path | None = None,
) -> None:
    root_boundary = allowed_root if allowed_root is not None else target_path.parent
    parent_dir = target_path.parent
    if (
        has_symlink_in_chain(target_path, REPOSITORY_ROOT)
        or (not is_safe_subpath(target_path, root_boundary))
        or (not is_safe_subpath(target_path, REPOSITORY_ROOT))
    ):
        raise validator_module.Validation_Error(
            f"Output file '{target_path.name}' uses a symlink or escapes its directory. "
            "Keep output files as regular paths inside the repository."
        )
    encoded_json = json.dumps(payload, indent=2) + "\n"
    temp_path: pathlib.Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=parent_dir,
            prefix=f".{target_path.name}.",
            delete=False,
        ) as temp_file:
            temp_path = pathlib.Path(temp_file.name)
            temp_file.write(encoded_json)
        os.chmod(temp_path, 0o644)
        os.replace(temp_path, target_path)
    finally:
        if (temp_path is not None) and temp_path.exists():
            temp_path.unlink(missing_ok=True)


def write_json_atomically(
    file_name: str,
    payload: list[dict[str, object]],
    validator_module,
) -> None:
    if ("/" in file_name) or ("\\" in file_name) or (file_name in ("", ".", "..")):
        raise validator_module.Validation_Error(
            f"Output file name '{file_name}' contains path traversal tokens. "
            "Pass a plain JSON file name inside docs/_data."
        )
    write_json_file_atomically(
        OUTPUT_ROOT / file_name,
        payload,
        validator_module,
        allowed_root=OUTPUT_ROOT,
    )


def text_digest(normalized_text: str) -> str:
    return hashlib.sha256(normalized_text.encode("utf-8")).hexdigest()


def is_valid_token_count(value: object) -> bool:
    return isinstance(value, int) and (not isinstance(value, bool)) and (value >= 0)


def loaded_token_cache(
    validator_module,
    repository_root: pathlib.Path | None = None,
) -> dict[str, object]:
    repo_boundary = repository_root if repository_root is not None else REPOSITORY_ROOT
    cache_path = (
        TOKEN_CACHE_PATH
        if repository_root is None
        else (repository_root / "docs" / "_token-counts.json")
    )
    if has_symlink_in_chain(cache_path, repo_boundary):
        raise validator_module.Validation_Error(
            "Token cache 'docs/_token-counts.json' uses a symlink. "
            "Replace it with a regular file inside the repository."
        )
    if not cache_path.exists():
        return {"counts": {}}
    if (not cache_path.is_file()) or (
        not is_safe_subpath(cache_path, repo_boundary)
    ):
        raise validator_module.Validation_Error(
            "Token cache 'docs/_token-counts.json' escapes the repository. "
            "Store it as a regular file under docs/."
        )
    try:
        data = json.loads(cache_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise validator_module.Validation_Error(
            f"Token cache failed to parse ({error}). "
            "Fix or regenerate docs/_token-counts.json."
        ) from error
    if (not isinstance(data, dict)) or (not isinstance(data.get("counts"), dict)):
        raise validator_module.Validation_Error(
            "Token cache structure is invalid. "
            "Provide a counts object mapping paths to sha256 and tokens."
        )
    return data


def counted_gemini_tokens(
    normalized_text: str,
    model: str,
    api_key: str,
    validator_module,
) -> int:
    if (not MODEL_PATTERN.fullmatch(model)) or (model in (".", "..")) or (".." in model):
        raise validator_module.Validation_Error(
            f"Model ID '{model}' contains disallowed characters. "
            "Pass a valid Gemini model ID such as gemini-helium."
        )
    url = f"{GEMINI_API_BASE}/{model}:countTokens"
    parsed_url = urllib.parse.urlparse(url)
    if (parsed_url.scheme != "https") or (not parsed_url.netloc):
        raise validator_module.Validation_Error(
            "Gemini countTokens endpoint violates HTTPS scheme rules. "
            "Use an HTTPS endpoint for token counting."
        )
    body = json.dumps({"contents": [{"parts": [{"text": normalized_text}]}]}).encode("utf-8")
    request = urllib.request.Request(
        f"https://{parsed_url.netloc}{parsed_url.path}",
        data=body,
        headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
        method="POST",
    )
    opener = urllib.request.build_opener(No_Redirect_Handler())
    try:
        with opener.open(request, timeout=15) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace").replace(api_key, "<REDACTED>")
        raise validator_module.Validation_Error(
            f"Gemini countTokens returned HTTP {error.code}. "
            f"Check GEMINI_API_KEY and model '{model}': {detail[:200]}"
        ) from error
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
        detail = str(error).replace(api_key, "<REDACTED>")
        raise validator_module.Validation_Error(
            f"Gemini countTokens request failed ({detail}). "
            "Verify network connectivity and retry."
        ) from error
    if not isinstance(payload, dict):
        raise validator_module.Validation_Error(
            "Gemini countTokens returned a non-object JSON payload. "
            "Verify the API response schema before updating the cache."
        )
    if "totalTokens" not in payload:
        raise validator_module.Validation_Error(
            "Gemini countTokens response omitted totalTokens. "
            "Verify the API response schema before updating the cache."
        )
    token_count = payload["totalTokens"]
    if not is_valid_token_count(token_count):
        raise validator_module.Validation_Error(
            "Gemini countTokens returned a non-integer totalTokens field. "
            "Verify the API response schema before updating the cache."
        )
    return token_count


def refreshed_token_cache(
    sources: list[tuple[str, str, pathlib.Path]],
    model: str,
    validator_module,
) -> dict[str, object]:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise validator_module.Validation_Error(
            "GEMINI_API_KEY is unset. "
            "Export GEMINI_API_KEY before passing --refresh-tokens."
        )
    if not model:
        raise validator_module.Validation_Error(
            "Gemini model ID is missing. "
            "Pass --model or export GEMINI_MODEL."
        )
    updated_counts: dict[str, dict[str, object]] = {}
    for _, relative_path, file_path in sources:
        raw_text = file_path.read_bytes().decode("utf-8")
        normalized_text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
        updated_counts[relative_path] = {
            "sha256": text_digest(normalized_text),
            "tokens": counted_gemini_tokens(normalized_text, model, api_key, validator_module),
        }
    return {"counts": updated_counts}


def resolved_token_metrics(
    relative_path: str,
    normalized_text: str,
    raw_bytes: bytes,
    cache: dict[str, object],
) -> tuple[int, bool]:
    counts = cache.get("counts")
    entry = counts.get(relative_path) if isinstance(counts, dict) else None
    digest = text_digest(normalized_text)
    if (
        isinstance(entry, dict)
        and (entry.get("sha256") == digest)
        and is_valid_token_count(entry.get("tokens"))
    ):
        return int(entry["tokens"]), False
    return round(len(raw_bytes) / 4), True


def entry_payload(
    source: tuple[str, str, pathlib.Path],
    cache: dict[str, object],
    validator_module,
) -> dict[str, object]:
    name, relative_url_path, file_path = source
    if not validator_module.is_valid_name(name):
        raise validator_module.Validation_Error(
            f"Entry name '{name}' breaks kebab-case rules. "
            "Use lowercase alphanumeric words joined by single hyphens."
        )
    try:
        raw_bytes = file_path.read_bytes()
        raw_text = raw_bytes.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
    except (UnicodeDecodeError, OSError) as error:
        raise validator_module.Validation_Error(
            f"Entry file '{relative_url_path}' failed UTF-8 reading ({error}). "
            "Save the file as valid UTF-8 text."
        ) from error

    line_count = len(raw_text.splitlines())
    token_count, is_estimated = resolved_token_metrics(
        relative_url_path,
        raw_text,
        raw_bytes,
        cache,
    )

    description = ""
    block = frontmatter_section(raw_text)
    if raw_text.startswith("---\n") and (block is None):
        raise validator_module.Validation_Error(
            f"Entry file '{relative_url_path}' misses closing YAML frontmatter. "
            "Add a closing triple-dash delimiter."
        )
    if block is not None:
        top_entries, _ = validator_module.parsed_frontmatter_block(block)
        description = top_entries.get("description", "")
        if len(description) > validator_module.MAXIMUM_DESCRIPTION_LENGTH:
            raise validator_module.Validation_Error(
                f"Entry '{name}' description exceeds 1024 characters. "
                "Shorten the frontmatter description to 1024 characters or fewer."
            )

    return {
        "name": name,
        "description": description,
        "lines": line_count,
        "bytes": len(raw_bytes),
        "tokens": token_count,
        "is_estimated": is_estimated,
        "url": encoded_blob_url(relative_url_path),
    }


def rule_sources(
    validator_module,
    repository_root: pathlib.Path | None = None,
) -> list[tuple[str, str, pathlib.Path]]:
    repo_boundary = repository_root if repository_root is not None else REPOSITORY_ROOT
    rules_root = RULES_ROOT if repository_root is None else (repository_root / "rules")
    if not ensured_source_root(rules_root, "rules/", validator_module, repo_boundary):
        return []
    sources: list[tuple[str, str, pathlib.Path]] = []
    for rule_file in sorted(rules_root.glob("*.md")):
        if rule_file.is_symlink() or (not rule_file.is_file()):
            continue
        if not is_safe_subpath(rule_file, rules_root):
            continue
        sources.append((rule_file.stem, f"rules/{rule_file.name}", rule_file))
    return sources


def skill_sources(
    validator_module,
    repository_root: pathlib.Path | None = None,
) -> list[tuple[str, str, pathlib.Path]]:
    repo_boundary = repository_root if repository_root is not None else REPOSITORY_ROOT
    skills_root = SKILLS_ROOT if repository_root is None else (repository_root / "skills")
    if not ensured_source_root(skills_root, "skills/", validator_module, repo_boundary):
        return []
    sources: list[tuple[str, str, pathlib.Path]] = []
    for skill_dir in sorted(skills_root.iterdir()):
        if skill_dir.is_symlink() or (not skill_dir.is_dir()):
            continue
        if not is_safe_subpath(skill_dir, skills_root):
            continue
        manifest = skill_dir / "SKILL.md"
        if manifest.is_symlink() or (not manifest.is_file()):
            continue
        if not is_safe_subpath(manifest, skills_root):
            continue
        sources.append((skill_dir.name, f"skills/{skill_dir.name}/SKILL.md", manifest))
    return sources


def parsed_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--refresh-tokens",
        action="store_true",
        help="Refresh docs/_token-counts.json using the Gemini countTokens API.",
    )
    parser.add_argument(
        "--model",
        default=os.environ.get("GEMINI_MODEL", "").strip(),
        help="Gemini model ID for --refresh-tokens (defaults to GEMINI_MODEL).",
    )
    return parser.parse_args()


def loaded_llms_module():
    scripts_dir = str(pathlib.Path(__file__).resolve().parent)
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    import generates_llms_docs
    return generates_llms_docs


def main() -> int:
    try:
        args = parsed_arguments()
        validator_module = loaded_validator_module()
        llms_module = loaded_llms_module()
        rule_items = rule_sources(validator_module)
        skill_items = skill_sources(validator_module)
        cache = loaded_token_cache(validator_module)
        if args.refresh_tokens:
            ensured_output_directory(validator_module)
            cache = refreshed_token_cache(
                rule_items + skill_items,
                args.model,
                validator_module,
            )
            write_json_file_atomically(
                TOKEN_CACHE_PATH,
                cache,
                validator_module,
                allowed_root=TOKEN_CACHE_PATH.parent,
            )
        rules = [entry_payload(item, cache, validator_module) for item in rule_items]
        skills = [entry_payload(item, cache, validator_module) for item in skill_items]
        ensured_output_directory(validator_module)
        write_json_atomically("rules.json", rules, validator_module)
        write_json_atomically("skills.json", skills, validator_module)
        llms_module.write_llms_files(
            OUTPUT_ROOT.parent,
            rules,
            skills,
            rule_items + skill_items,
            validator_module,
        )
    except Exception as error:
        print(str(error), file=sys.stderr)
        return 1

    exact_count = sum(1 for item in (rules + skills) if not item["is_estimated"])
    print(
        f"Generated docs data: {len(rules)} rules, {len(skills)} skills "
        f"({exact_count} exact token counts)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
