"""Atualiza apenas para o commit inspecionado e compatível com o servidor."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path


_SEMVER = re.compile(
    r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?"
    r"(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?", re.ASCII,
)
CACHE_TTL = 300
RELOAD_ACTION = (
    "STOP: client updated and instructions changed. Re-read every file in reload_files "
    "from disk BEFORE answering the user or running any other command, then state which files were reloaded."
)


def semver(value):
    match = _SEMVER.fullmatch(value) if isinstance(value, str) else None
    if not match:
        raise ValueError("Versão SemVer inválida")
    major, minor, patch, prerelease = match.groups()
    labels = []
    if prerelease:
        for label in prerelease.split("."):
            numeric = label.isdecimal()
            if numeric and len(label) > 1 and label.startswith("0"):
                raise ValueError("Identificador numérico SemVer inválido")
            labels.append((not numeric, int(label) if numeric else label))
    return int(major), int(minor), int(patch), prerelease is None, tuple(labels)


def local_version(root):
    return json.loads((root / "version.json").read_text(encoding="utf-8"))


def compatible(version, health):
    try:
        return (
            semver(health.get("engine_version")) >= semver(version["min_server_version"])
            and semver(version["version"]) >= semver(health.get("min_client_version"))
        )
    except (ValueError, KeyError):
        return False


def below_minimum(version, health):
    try:
        return semver(version) < semver(health.get("min_client_version"))
    except ValueError:
        return False


def ordered_result(result):
    paths = result.get("reload_files", []) if result.get("updated") and result.get("reload_skills") else []
    action = RELOAD_ACTION if paths else None
    if not paths and result.get("client_below_minimum"):
        action = "STOP: client below the server minimum. Run python m8.py update before using the client."
    reason = (
        f"updated {result['previous_client_version']} -> {result['client_version']}; "
        f"{len(paths)} instruction file(s) changed"
    ) if paths else None
    return {
        "reload_required": bool(paths), "action_required": action, "reload_files": paths,
        "reload_reason": reason, "cli_changed": result.get("cli_changed", False),
        **{key: value for key, value in result.items() if key != "reload_files"},
    }


def git(root, *args, timeout=5):
    return subprocess.run(
        ["git", *args], cwd=root, text=True, encoding="utf-8", errors="replace",
        capture_output=True, check=True, timeout=timeout,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
    ).stdout.strip()


def workspace_status(root):
    if git(root, "branch", "--show-current") != "main":
        return "blocked_branch"
    if git(root, "status", "--porcelain"):
        return "blocked_dirty"
    return None


def candidate(root, *, timeout, cache_key=None):
    cache = root / ".m8-update-cache.json"
    head = git(root, "rev-parse", "HEAD")
    if cache_key:
        try:
            saved = json.loads(cache.read_text(encoding="utf-8"))
            if (
                saved["server"] == cache_key and saved["head"] == head
                and 0 <= time.time() - saved["time"] < CACHE_TTL
            ):
                return saved["candidate"]
        except (OSError, ValueError, KeyError, TypeError):
            pass
    git(root, "fetch", "origin", "main", timeout=timeout)
    commit = git(root, "rev-parse", "origin/main")
    remote = json.loads(git(root, "show", f"{commit}:version.json"))
    record = {"commit": commit, "local_commit": head, **remote}
    if cache_key:
        temp = cache.with_name(cache.name + f".{time.time_ns()}.part")
        try:
            temp.write_text(json.dumps({
                "server": cache_key, "head": head, "time": time.time(), "candidate": record,
            }), encoding="utf-8")
            temp.replace(cache)
        finally:
            temp.unlink(missing_ok=True)
    return record


_REMOTE_URL = re.compile(r'''[a-z][a-z0-9+.-]*://[^\s'"<>]+''', re.IGNORECASE)
_SENSITIVE_ENV = re.compile(r"KEY|TOKEN|SECRET|PASS(?:WORD|WD|PHRASE)?|CREDENTIAL|AUTH", re.IGNORECASE)
_SECRET_TEXT = re.compile(
    r"\b(?:gh[pousr]_[\w-]+|github_pat_[\w-]+)\b"
    r"|\b(?:Bearer|Basic)[ \t]+[^\s,;'\"<>]+"
    r'''|\b(?:[\w-]*token|[\w-]*password|[\w-]*secret|[\w-]*api[_-]?key)'''
    r'''\s*[:=]\s*(?:"[^"]*"|'[^']*'|[^\s,;]+)''',
    re.IGNORECASE,
)
_ABSOLUTE_PATH = re.compile(
    r'''(?i)(?<![\w:/])(?:["'](?:[a-z]:[\\/]|[\\/])[^"'\r\n]+["']'''
    r'''|(?:[a-z]:[\\/]|[\\/])[^\s'"><,;]+)'''
)
_SCP_REMOTE = re.compile(r'''(?<![\w/:*])[^@:/\s'"]+@([\w.-]+):[^\s'"<>]*''')


def _redact_remote_url(match):
    scheme, _, rest = match.group().partition("://")
    authority = re.split(r"[/?#]", rest, maxsplit=1)[0]
    _, at, host = authority.rpartition("@")
    suffix = "/***" if len(authority) < len(rest) else ""
    return f"{scheme}://{'***@' if at else ''}{host}{suffix}"


def _update_error(exc):
    if isinstance(exc, subprocess.TimeoutExpired):
        return "Tempo limite excedido ao consultar ou atualizar o repositório Git."
    if isinstance(exc, subprocess.CalledProcessError):
        detail = exc.stderr or f"Git terminou com código {exc.returncode}."
    else:
        detail = str(exc)
    for name, value in os.environ.items():
        if value and _SENSITIVE_ENV.search(name):
            detail = detail.replace(value, "***")
    line = next((line.strip() for line in detail.splitlines() if line.strip()), "")
    line = _ABSOLUTE_PATH.sub("***", line)
    line = _REMOTE_URL.sub(_redact_remote_url, line)
    line = _SECRET_TEXT.sub("***", line)
    line = _SCP_REMOTE.sub(r"***@\1:***", line)
    return line[:200] or "Falha ao consultar ou atualizar o repositório Git."


def inspect(root, health, *, timeout=5, cache_key=None):
    installed = local_version(root)
    result = {
        "client_version": installed["version"], "engine_version": health.get("engine_version"),
        "min_server_version": installed["min_server_version"], "min_client_version": health.get("min_client_version"),
        "compatible": compatible(installed, health), "updated": False, "reload_skills": False,
    }
    try:
        if not health.get("engine_version") or not health.get("min_client_version"):
            return {**result, "status": "server_version_unavailable"}
        result["client_below_minimum"] = semver(installed["version"]) < semver(health["min_client_version"])
        remote = candidate(root, timeout=timeout, cache_key=cache_key)
        result.update(remote_version=remote["version"], remote_min_server_version=remote["min_server_version"])
        if semver(health["engine_version"]) < semver(remote["min_server_version"]):
            return {**result, "status": "blocked_server_older"}
        if semver(remote["version"]) < semver(health["min_client_version"]):
            return {**result, "status": "blocked_client_older"}
        if remote["commit"] == remote["local_commit"]:
            return {**result, "status": "up_to_date"}
        return {**result, "status": "update_available", "commit": remote["commit"], "local_commit": remote["local_commit"]}
    except (OSError, subprocess.SubprocessError, ValueError, KeyError) as exc:
        return {**result, "status": "update_check_unavailable", "update_error": _update_error(exc)}


def update(root: Path, health, *, inspected=None):
    try:
        blocked = workspace_status(root)
        if blocked:
            return {"status": blocked, "updated": False, "reload_skills": False}
        result = inspected or inspect(root, health)
        if result["status"] != "update_available":
            return result
        old, target = result["local_commit"], result["commit"]
        if git(root, "rev-parse", "HEAD") != old or workspace_status(root):
            return {**result, "status": "blocked_workspace_changed"}
        try:
            git(root, "merge-base", "--is-ancestor", old, target)
        except subprocess.CalledProcessError:
            return {**result, "status": "blocked_non_fast_forward"}
        paths = git(root, "diff", "--name-only", "--no-renames", "-z", f"{old}..{target}").split("\0")
        reload_files = sorted({p for p in paths if p == "AGENTS.md" or p.startswith(".agents/skills/")})
        # A origem local fixa o objeto inspecionado. Um segundo fetch do remoto poderia trocar a versão.
        git(root, "pull", "--ff-only", ".", target, timeout=30)
        try:
            tests = subprocess.run(
                [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
                cwd=root, capture_output=True, timeout=180,
            )
            tests_ok = tests.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            tests_ok = False
        return {
            **result, "status": "updated" if tests_ok else "updated_tests_failed", "updated": True,
            "previous_client_version": result["client_version"], "client_version": result["remote_version"],
            "min_server_version": result["remote_min_server_version"], "compatible": True,
            "reload_skills": bool(reload_files), "reload_files": reload_files,
            "cli_changed": "m8.py" in paths, "tests_ok": tests_ok,
            "client_below_minimum": False,
        }
    except (OSError, subprocess.SubprocessError, ValueError, KeyError) as exc:
        return {
            "status": "update_unavailable", "updated": False, "reload_skills": False,
            "update_error": _update_error(exc),
        }
