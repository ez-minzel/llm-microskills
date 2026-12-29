"""Automated repository quality, security, and pre-commit verification gates."""

from __future__ import annotations

import pathlib
import subprocess
import sys

REPOSITORY_ROOT = pathlib.Path(__file__).resolve().parent.parent


def run_gate(command: list[str], timeout_seconds: int = 90) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        cwd=REPOSITORY_ROOT,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=timeout_seconds,
        check=False,
    )


def test_ruff_lint_and_security_rules_pass() -> None:
    result = run_gate(["ruff", "check", "scripts", "tests"])
    assert result.returncode == 0, result.stdout + result.stderr


def test_pyright_typecheck_passes() -> None:
    result = run_gate(["pyright"])
    assert result.returncode == 0, result.stdout + result.stderr


def test_bandit_security_scan_passes() -> None:
    result = run_gate(["bandit", "-c", "pyproject.toml", "-q", "-r", "scripts"])
    assert result.returncode == 0, result.stdout + result.stderr


def test_vulture_dead_code_scan_passes() -> None:
    result = run_gate(["vulture"])
    assert result.returncode == 0, result.stdout + result.stderr


def test_pip_audit_dependency_probe_passes_and_excludes_semgrep() -> None:
    lock_text = (REPOSITORY_ROOT / "requirements-dev.txt").read_text(encoding="utf-8")
    precommit_text = (REPOSITORY_ROOT / ".pre-commit-config.yaml").read_text(encoding="utf-8")
    assert "semgrep" not in lock_text.lower()
    assert "semgrep" not in precommit_text.lower()

    result = run_gate([
        "pip-audit",
        "-r",
        "requirements-dev.txt",
        "--require-hashes",
        "--disable-pip",
        "--strict",
    ])
    assert result.returncode == 0, result.stdout + result.stderr


def test_pre_commit_config_and_hooks_pass() -> None:
    validate = run_gate(["pre-commit", "validate-config", ".pre-commit-config.yaml"])
    assert validate.returncode == 0, validate.stdout + validate.stderr

    run_all = run_gate(["pre-commit", "run", "--all-files"], timeout_seconds=120)
    assert run_all.returncode == 0, run_all.stdout + run_all.stderr


def test_repository_validators_pass() -> None:
    skills_res = run_gate([sys.executable, "scripts/validates-skills.py"])
    assert skills_res.returncode == 0, skills_res.stdout + skills_res.stderr

    readme_res = run_gate([
        sys.executable,
        "scripts/updates-readme.py",
        "verify-catalog",
        "--output-format=json",
    ])
    assert readme_res.returncode == 0, readme_res.stdout + readme_res.stderr
