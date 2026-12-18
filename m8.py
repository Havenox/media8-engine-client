#!/usr/bin/env python3
"""Cliente CLI fino (zero dependências externas) para o servidor media8-engine (:8780)."""

from __future__ import annotations

import argparse
import base64
import io
import zipfile
import hashlib
import http.client
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from uuid import uuid4
from pathlib import Path

from download_batch import download_one, run_batch
from typing import Any

import library_cli
import m8_update
import voice_cli

REPO_ROOT = Path(__file__).resolve().parent
ENV_FILE = REPO_ROOT / ".env"
CACHE_DIR = REPO_ROOT / ".cache"
DEFAULT_URL = "http://192.168.18.18:8780"
DEFAULT_BRAND_KIT = ""
CHUNK_SIZE = 1 << 20  # 1 MiB
LARGE_UPLOAD_BYTES = 2 * 1024**3
GIGABIT_BYTES_PER_SECOND = 1_000_000_000 // 8
_UPLOAD_TARGETS = {
    "inbox": ("inbox", "inbox"),
    "references": ("reference", "inbox/references"),
    "recipe": ("recipe", "recipe"),
    "hf_assets": ("asset", "hf/assets"),
}
_VIDEO_EXT = {".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi"}
_MEDIA_EXT = _VIDEO_EXT | {".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".opus",
                           ".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp", ".svg", ".avif"}
_LINK_EXT = {".txt", ".url", ".md"}
_URL_RE = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)


def _read_env_dict() -> dict[str, str]:
    data: dict[str, str] = {}
    if not ENV_FILE.is_file():
        return data
    for raw in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        data[k.strip()] = v.strip().strip('"').strip("'")
    return data


def _load_env() -> None:
    for k, v in _read_env_dict().items():
        if v:
            os.environ.setdefault(k, v)


def _write_env_dict(data: dict[str, str]) -> None:
    lines = [
        f"M8_ENGINE_URL={data.get('M8_ENGINE_URL') or DEFAULT_URL}",
        f"M8_API_KEY={data.get('M8_API_KEY', '')}",
        f"M8_PROJECTS_ROOT={data.get('M8_PROJECTS_ROOT', '')}",
        f"M8_EXPORTS_ROOT={data.get('M8_EXPORTS_ROOT', '')}",
        f"M8_DEFAULT_BRAND_KIT={data.get('M8_DEFAULT_BRAND_KIT', '')}",
    ]
    if data.get("M8_AUTO_UPDATE"):
        lines.append(f"M8_AUTO_UPDATE={data['M8_AUTO_UPDATE']}")
    if data.get("M8_INPUT_DIR"):
        lines.append(f"M8_INPUT_DIR={data['M8_INPUT_DIR']}")
    if data.get("M8_OUTPUT_DIR"):
        lines.append(f"M8_OUTPUT_DIR={data['M8_OUTPUT_DIR']}")
    ENV_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _base_url() -> str:
    return (os.environ.get("M8_ENGINE_URL") or DEFAULT_URL).rstrip("/")


def _api_key() -> str:
    return (os.environ.get("M8_API_KEY") or "").strip()


def _projects_root() -> Path | None:
    raw = (os.environ.get("M8_PROJECTS_ROOT") or os.environ.get("M8_INPUT_DIR") or "").strip()
    return Path(raw).expanduser().resolve() if raw else None


def _exports_root() -> Path | None:
    raw = (os.environ.get("M8_EXPORTS_ROOT") or os.environ.get("M8_OUTPUT_DIR") or "").strip()
    return Path(raw).expanduser().resolve() if raw else None


def _input_dir() -> Path | None:
    return _projects_root()


def _output_dir() -> Path | None:
    return _exports_root()


def _default_brand_kit() -> str:
    return (os.environ.get("M8_DEFAULT_BRAND_KIT") or DEFAULT_BRAND_KIT).strip()


def _queue_requested(args: argparse.Namespace) -> bool:
    return bool(args.no_wait or (args.batch or "").strip() or args.request_id)


def _parse_json_arg(raw: str | None) -> Any:
    if raw is None or not raw.strip():
        return None
    text = raw.strip()
    if text.startswith("@"):
        return json.loads(Path(text[1:]).expanduser().read_text(encoding="utf-8"))
    if not text.startswith(("{", "[")):
        cand = Path(text).expanduser()
        if cand.is_file():
            return json.loads(cand.read_text(encoding="utf-8"))
    return json.loads(text)


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9._-]+", "-", name.lower())
    slug = re.sub(r"-{2,}", "-", slug).strip("-.")
    return slug or "projeto"


def _curl_bin() -> str | None:
    candidates = ["curl.exe", "curl"] if platform.system() == "Windows" else ["curl"]
    for c in candidates:
        found = shutil.which(c)
        if found:
            return found
    return None


def _auth_headers() -> dict[str, str]:
    key = _api_key()
    return {"X-API-Key": key} if key else {}


class EngineHTTPError(RuntimeError):
    def __init__(self, status_code, path, response):
        super().__init__(f"HTTP {status_code} em {path}: {response}")
        self.status_code = status_code
        try:
            self.detail = json.loads(response).get("detail")
        except (ValueError, AttributeError):
            self.detail = None


def _http_json(method: str, path: str, body: dict[str, Any] | None = None, timeout: int = 1800) -> dict[str, Any]:
    url = f"{_base_url()}{path}"
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Accept": "application/json", **_auth_headers()}
    if path.startswith("/v1/admin/"):
        key = os.environ.get("M8_ADMIN_API_KEY")
        if not key:
            raise RuntimeError("Defina M8_ADMIN_API_KEY para operações administrativas")
        headers["X-Admin-Key"] = key
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        err = exc.read().decode("utf-8", errors="replace")
        raise EngineHTTPError(exc.code, path, err) from exc


class JobWaitInterrupted(Exception):
    """The local wait stopped without cancelling the server job."""


def _transient_http(error: Exception) -> bool:
    if isinstance(error, EngineHTTPError):
        return error.status_code in (408, 429, 502, 503, 504)
    if isinstance(error, urllib.error.URLError):
        return not isinstance(error.reason, (ValueError, PermissionError))
    return isinstance(error, (TimeoutError, ConnectionError, http.client.RemoteDisconnected))


def _retry_request(send, *, before_retry=None):
    for delay in (0.0, 0.5, 1.0):
        if delay:
            time.sleep(delay)
        try:
            return send()
        except (EngineHTTPError, OSError, http.client.RemoteDisconnected) as exc:
            if not _transient_http(exc) or delay == 1.0:
                raise
            if delay == 0.0 and before_retry is not None:
                before_retry()


def _confirm_idempotent_server() -> None:
    health = _http_json("GET", "/health", timeout=4)
    try:
        supported = m8_update.semver(health.get("engine_version")) >= m8_update.semver("1.8.0")
    except ValueError:
        supported = False
    if not supported:
        raise ValueError("Submissão incerta. Confirme o estado do job antes de reenviar. A repetição segura exige engine 1.8.0.")


def _wait_job(job_id: str) -> dict[str, Any]:
    route = f"/v1/jobs/{urllib.parse.quote(job_id, safe='')}"
    previous = None
    delay = 0.5
    try:
        while True:
            job = _retry_request(lambda: _http_json("GET", route, timeout=10))
            status = job.get("status")
            result = job.get("result")
            if status == "completed":
                if not isinstance(result, dict):
                    raise RuntimeError(f"Job {job_id} concluído sem resultado JSON.")
                return result
            if status in ("failed", "cancelled"):
                if isinstance(result, dict) and isinstance(result.get("status_code"), int):
                    detail = result.get("detail", {key: value for key, value in result.items() if key != "status_code"})
                    raise EngineHTTPError(result["status_code"], route, json.dumps({"detail": detail}, ensure_ascii=False))
                raise RuntimeError(f"Job {job_id} {status}. {job.get('error') or 'Consulte o status do job.'}")
            if status not in ("queued", "waiting_resource", "running", "cancelling"):
                raise RuntimeError(f"Estado desconhecido para job {job_id}.")
            snapshot = (status, job.get("stage"), job.get("progress"))
            if snapshot != previous:
                print(f"Job {job_id} · {status} · {snapshot[1] or '-'}"
                      + (f" · {json.dumps(snapshot[2], ensure_ascii=False)}" if snapshot[2] is not None else ""),
                      file=sys.stderr, flush=True)
                previous = snapshot
                delay = 0.5
            time.sleep(delay)
            delay = min(2.0, delay * 2)
    except KeyboardInterrupt:
        print(f"Espera interrompida para job {job_id}. Acompanhe com python m8.py job {job_id}. "
              f"Para cancelar, execute python m8.py cancel {job_id}.", file=sys.stderr, flush=True)
        raise JobWaitInterrupted from None


def _heavy_job(args: argparse.Namespace, path: str, body: dict[str, Any]) -> dict[str, Any]:
    request_id = args.request_id if args.request_id is not None else uuid4().hex
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", request_id):
        raise ValueError("--request-id inválido.")
    query = {"async_job": "true", "request_id": request_id}
    batch = (args.batch or "").strip()
    if batch:
        query["batch_id"] = batch
    route = f"{path}?{urllib.parse.urlencode(query)}"
    try:
        ticket = _retry_request(lambda: _http_json("POST", route, body, timeout=15),
                                before_retry=_confirm_idempotent_server)
    except (EngineHTTPError, OSError, http.client.RemoteDisconnected) as exc:
        if not _transient_http(exc):
            raise
        raise RuntimeError(f"Submissão incerta. Repita com --request-id {request_id}.") from exc
    job_id = ticket.get("job_id")
    if not job_id:
        raise RuntimeError(f"A engine não devolveu o ticket de job para {path}.")
    print(f"Job {job_id} aceito.", file=sys.stderr, flush=True)
    if args.no_wait or batch:
        return ticket
    return _wait_job(job_id)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(CHUNK_SIZE), b""):
            h.update(chunk)
    return h.hexdigest()


def _stream_upload_raw(
    project_id: str,
    local_file: Path,
    *,
    target: str = "inbox",
    subdir: str = "",
    overwrite: bool = False,
    preflight: bool = False,
    normalize: str = "auto",
    ref_resolution: str = "720p",
    allow_sdr_master_transcode: bool = False,
) -> dict[str, Any]:
    sha = _sha256_file(local_file)
    size = local_file.stat().st_size
    project_url = f"/v1/projects/{urllib.parse.quote(project_id, safe='')}"
    if preflight:
        role, root = _UPLOAD_TARGETS[target]
        relative = "/".join(part for part in (root, subdir, local_file.name) if part)
        if target == "inbox" and relative.casefold().startswith("inbox/references/"):
            role = "reference"
        result = _http_json("POST", f"{project_url}/media/preflight", {
            "role": role, "target_rel": relative, "size_bytes": size, "sha256": sha, "overwrite": overwrite,
            "normalize": normalize, "ref_resolution": ref_resolution,
            **({"allow_sdr_master_transcode": True} if allow_sdr_master_transcode else {}),
        })
        if result["status"] == "reused":
            return {**result, "body_bytes_sent": 0}
        if result["status"] != "upload_required":
            raise RuntimeError(f"Status de preflight inesperado: {result['status']}")
        if size >= LARGE_UPLOAD_BYTES:
            seconds = size / GIGABIT_BYTES_PER_SECOND
            print(f"Upload de {local_file.name}: {size / 1024**3:.2f} GiB. "
                  f"Tempo mínimo estimado em LAN gigabit: {seconds:.0f} s.", file=sys.stderr)
    params = urllib.parse.urlencode(
        {
            "filename": local_file.name,
            "target": target,
            "subdir": subdir,
            "overwrite": str(overwrite).lower(),
            "normalize": normalize,
            "ref_resolution": ref_resolution,
            **({"allow_sdr_master_transcode": "true"} if allow_sdr_master_transcode else {}),
        }
    )
    path = f"{project_url}/upload-raw?{params}"
    parsed = urllib.parse.urlsplit(_base_url())
    conn_cls = http.client.HTTPSConnection if parsed.scheme == "https" else http.client.HTTPConnection
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    base_prefix = parsed.path.rstrip("/")
    full_path = f"{base_prefix}{path}"

    conn = conn_cls(parsed.hostname or "localhost", port, timeout=1800)
    try:
        headers = {
            "Host": parsed.netloc,
            "Content-Type": "application/octet-stream",
            "Content-Length": str(size),
            "X-Expected-SHA256": sha,
            **_auth_headers(),
        }
        conn.putrequest("POST", full_path)
        for k, v in headers.items():
            conn.putheader(k, v)
        conn.endheaders()
        with local_file.open("rb") as fh:
            for chunk in iter(lambda: fh.read(CHUNK_SIZE), b""):
                conn.send(chunk)
        resp = conn.getresponse()
        raw = resp.read().decode("utf-8", errors="replace")
        if resp.status >= 400:
            raise EngineHTTPError(resp.status, path, raw)
        receipt = json.loads(raw)
        if preflight:
            receipt["body_bytes_sent"] = size
        return receipt
    finally:
        conn.close()


def _download_file(project_id: str, remote_path: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(f"{dest.name}.part")
    q = urllib.parse.urlencode({"path": remote_path})
    url = f"{_base_url()}/v1/projects/{urllib.parse.quote(project_id)}/download?{q}"
    curl = _curl_bin()
    if curl:
        cmd = [curl, "-f", "-sS", "-L", "-C", "-", "-o", str(part)]
        key = _api_key()
        if key:
            cmd += ["-H", f"X-API-Key: {key}"]
        cmd.append(url)
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f"Download falhou ({proc.returncode}): {proc.stderr.strip()}")
    else:
        req = urllib.request.Request(url, headers=_auth_headers(), method="GET")
        try:
            with urllib.request.urlopen(req, timeout=1800) as resp, part.open("wb") as out:
                shutil.copyfileobj(resp, out, CHUNK_SIZE)
        except urllib.error.HTTPError as exc:
            part.unlink(missing_ok=True)
            raise RuntimeError(f"HTTP {exc.code} baixando {remote_path}: {exc.read().decode('utf-8', 'replace')}") from exc
    part.replace(dest)
    return dest


def _emit(payload: Any) -> None:
    print(json.dumps(payload, indent=2, ensure_ascii=False))


def cmd_config(args: argparse.Namespace) -> int:
    data = _read_env_dict()
    changed = False
    if args.url is not None:
        data["M8_ENGINE_URL"] = args.url.rstrip("/")
        changed = True
    elif not data.get("M8_ENGINE_URL"):
        data["M8_ENGINE_URL"] = DEFAULT_URL

    if args.api_key is not None:
        data["M8_API_KEY"] = args.api_key
        changed = True

    if args.brand_kit is not None:
        data["M8_DEFAULT_BRAND_KIT"] = args.brand_kit.strip()
        changed = True

    proj_arg = getattr(args, "projects_root", None)
    if proj_arg is None:
        proj_arg = args.input_dir
    if proj_arg is not None:
        p_proj = Path(proj_arg).expanduser().resolve()
        if args.create_dirs:
            p_proj.mkdir(parents=True, exist_ok=True)
        elif not p_proj.is_dir():
            raise FileNotFoundError(f"Pasta raiz de projetos não existe: {p_proj}")
        data["M8_PROJECTS_ROOT"] = str(p_proj)
        if args.input_dir is not None:
            data["M8_INPUT_DIR"] = str(p_proj)
        changed = True

    exp_arg = getattr(args, "exports_root", None)
    if exp_arg is None:
        exp_arg = args.output_dir
    if exp_arg is not None:
        if exp_arg.strip() == "":
            data["M8_EXPORTS_ROOT"] = ""
            data.pop("M8_OUTPUT_DIR", None)
        else:
            p_exp = Path(exp_arg).expanduser().resolve()
            if args.create_dirs:
                p_exp.mkdir(parents=True, exist_ok=True)
            elif not p_exp.is_dir():
                raise FileNotFoundError(f"Pasta de saída não existe: {p_exp}")
            data["M8_EXPORTS_ROOT"] = str(p_exp)
            if args.output_dir is not None:
                data["M8_OUTPUT_DIR"] = str(p_exp)
        changed = True

    if changed:
        _write_env_dict(data)

    projects_root = data.get("M8_PROJECTS_ROOT") or data.get("M8_INPUT_DIR", "")
    exports_root = data.get("M8_EXPORTS_ROOT") or data.get("M8_OUTPUT_DIR", "")
    _emit(
        {
            "env_file": str(ENV_FILE),
            "M8_ENGINE_URL": data.get("M8_ENGINE_URL") or DEFAULT_URL,
            "M8_PROJECTS_ROOT": projects_root,
            "M8_EXPORTS_ROOT": exports_root,
            "M8_DEFAULT_BRAND_KIT": data.get("M8_DEFAULT_BRAND_KIT", ""),
            "configured": bool(projects_root),
        }
    )
    return 0


_NETWORK_HINT = (
    "Falha ao conectar na Media8 Engine pela rede local. Se você está executando em sandbox sem rede "
    "(ex.: Codex/Claude/Cursor em modo restrito), reexecute fora do sandbox com acesso à LAN e ao Git remoto "
    "antes de declarar o servidor offline."
)


def _emit_update_result(result: dict) -> None:
    payload = m8_update.ordered_result(result)
    if payload["reload_required"]:
        print("STOP: reload the updated instructions before replying or running another command.", file=sys.stderr)
        print("See reload_files in the JSON and confirm which files were reloaded.", file=sys.stderr)
    elif payload.get("health_error"):
        print(
            f"server_unreachable: {payload['health_error']} "
            "(verifique se o comando rodou em sandbox sem rede; reexecute fora do sandbox com acesso a LAN e ao Git remoto)",
            file=sys.stderr,
        )
    elif payload.get("update_error"):
        print(f"{payload['status']}: {payload['update_error']}", file=sys.stderr)
    _emit(payload)


def cmd_update(_args: argparse.Namespace) -> int:
    health_error = None
    try:
        health = _http_json("GET", "/health", timeout=4)
    except (RuntimeError, OSError) as exc:
        health = {}
        health_error = m8_update.sanitize_error(exc)
    result = m8_update.update(
        REPO_ROOT,
        health,
        timeout=m8_update.fetch_timeout(m8_update.DEFAULT_UPDATE_FETCH_TIMEOUT),
    )
    if health_error:
        result["health_error"] = health_error
        result["network_hint"] = _NETWORK_HINT
    if "client_below_minimum" not in result:
        installed = m8_update.local_version(REPO_ROOT)
        result["client_below_minimum"] = m8_update.below_minimum(installed["version"], health)
    _emit_update_result(result)
    return 0 if result["status"] in ("up_to_date", "updated") else 1


def cmd_check(_args: argparse.Namespace) -> int:
    health_error = None
    try:
        health = _http_json("GET", "/health", timeout=4)
    except (RuntimeError, OSError) as exc:
        health = {}
        health_error = m8_update.sanitize_error(exc)
    installed = m8_update.local_version(REPO_ROOT)
    versions = {
        "client_version": installed["version"], "engine_version": health.get("engine_version"),
        "min_server_version": installed["min_server_version"], "min_client_version": health.get("min_client_version"),
        "compatible": m8_update.compatible(installed, health),
        "client_below_minimum": m8_update.below_minimum(installed["version"], health),
        "reload_skills": False,
    }
    mode = os.environ.get("M8_AUTO_UPDATE", "on").strip().lower()
    if mode not in ("off", "notify", "on"):
        raise ValueError("M8_AUTO_UPDATE aceita off, notify ou on")
    try:
        sats = _http_json("GET", "/v1/satellites", timeout=4) if health else {}
    except (RuntimeError, OSError):
        sats = {}
    try:
        sched = _http_json("GET", "/v1/scheduler", timeout=4) if health else {}
    except Exception:
        sched = {}
    proj_root = _projects_root()
    exp_root = _exports_root()
    all_sats_ok = bool(sats) and all(bool(v.get("reachable")) for v in sats.values()) if isinstance(sats, dict) else False
    payload = {
        **versions,
        "ok": health.get("status") == "ok" and all_sats_ok,
        "url": _base_url(),
        "curl": _curl_bin() or "",
        "gpu": (health.get("gpu") or {}).get("gpu_name"),
        "vram_free_mb": (health.get("gpu") or {}).get("vram_free_mb"),
        "gpu_lock_busy": (health.get("gpu_lock") or {}).get("busy"),
        "storage_backend": health.get("storage_backend"),
        "satellites_ok": all_sats_ok,
        "satellites": {k: bool(v.get("reachable")) for k, v in sats.items()} if isinstance(sats, dict) else {},
        "scheduler": sched,
        "projects_root": str(proj_root) if proj_root else "",
        "projects_root_exists": bool(proj_root and proj_root.is_dir()),
        "exports_root": str(exp_root) if exp_root else "",
        "exports_root_exists": bool(exp_root and exp_root.is_dir()),
        "default_brand_kit": _default_brand_kit(),
    }
    if health_error:
        payload["health_error"] = health_error
        payload["network_hint"] = _NETWORK_HINT
    if mode != "off":
        candidate = m8_update.inspect(REPO_ROOT, health, timeout=m8_update.fetch_timeout(), cache_key=_base_url())
        update = candidate
        if mode == "on" and candidate["status"] == "update_available":
            update = m8_update.update(REPO_ROOT, health, inspected=candidate)
        payload.update(update)
    _emit_update_result(payload)
    return 0 if health.get("status") == "ok" else 1


def _find_subdir(proj_dir: Path, candidates: tuple[str, ...]) -> Path | None:
    by_lower = {p.name.lower(): p for p in proj_dir.iterdir() if p.is_dir() and not p.name.startswith(".")}
    for c in candidates:
        if c in by_lower:
            return by_lower[c]
    return None


def _extract_links_from_file(path: Path) -> list[str]:
    if path.suffix.lower() not in _LINK_EXT:
        return []
    try:
        content = path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return []
    return list(dict.fromkeys(_URL_RE.findall(content)))


def _inspect_project_dir(proj_dir: Path) -> dict[str, Any]:
    brutos_dir = _find_subdir(proj_dir, ("brutos", "raw", "inbox"))
    assets_dir = _find_subdir(proj_dir, ("assets", "brolls", "overlays", "images"))
    refs_dir = _find_subdir(proj_dir, ("referencias", "references", "refs"))
    prontos_dir = _find_subdir(proj_dir, ("prontos", "exports", "renders"))

    brutos = sorted(str(f.relative_to(proj_dir).as_posix()) for f in brutos_dir.rglob("*") if f.is_file() and not f.name.startswith(".")) if brutos_dir else []
    loose_media = sorted(
        f.name for f in proj_dir.iterdir() if f.is_file() and f.suffix.lower() in _MEDIA_EXT and not f.name.startswith(".")
    )
    brutos.extend(loose_media)
    assets = sorted(str(f.relative_to(proj_dir).as_posix()) for f in assets_dir.rglob("*") if f.is_file() and not f.name.startswith(".")) if assets_dir else []
    ref_files: list[str] = []
    ref_urls: list[str] = []
    if refs_dir:
        for f in sorted(refs_dir.rglob("*")):
            if not f.is_file() or f.name.startswith("."):
                continue
            urls = _extract_links_from_file(f)
            if urls:
                ref_urls.extend(urls)
            if f.suffix.lower() != ".url":
                ref_files.append(str(f.relative_to(proj_dir).as_posix()))

    return {
        "name": proj_dir.name,
        "slug": _slugify(proj_dir.name),
        "local_path": str(proj_dir),
        "brutos_count": len(brutos),
        "brutos": brutos,
        "assets_count": len(assets),
        "assets": assets,
        "reference_files": ref_files,
        "reference_urls": list(dict.fromkeys(ref_urls)),
        "prontos_dir": str(prontos_dir or (proj_dir / "prontos")),
        "has_brief": any((proj_dir / fn).is_file() for fn in ("brief.txt", "brief.md", "projeto.json")),
    }


def cmd_scan(args: argparse.Namespace) -> int:
    target = Path(args.path).expanduser().resolve() if args.path else _projects_root()
    if target is None:
        raise RuntimeError("Informe um caminho ou configure M8_PROJECTS_ROOT com 'm8.py config --projects-root ...'.")
    if not target.is_dir():
        raise FileNotFoundError(f"Pasta não encontrada: {target}")

    looks_like_single = (
        args.single
        or _find_subdir(target, ("brutos", "raw", "inbox", "assets", "referencias", "references")) is not None
        or any(f.is_file() and f.suffix.lower() in _MEDIA_EXT for f in target.iterdir())
    )
    if looks_like_single:
        projects = [_inspect_project_dir(target)]
    else:
        projects = [
            _inspect_project_dir(d)
            for d in sorted(target.iterdir())
            if d.is_dir() and not d.name.startswith(".")
        ]
    _emit({"root": str(target), "count": len(projects), "projects": projects})
    return 0


def cmd_upload_project(args: argparse.Namespace) -> int:
    proj_dir = Path(args.local_dir).expanduser().resolve()
    if not proj_dir.is_dir():
        raise FileNotFoundError(f"Pasta do projeto não encontrada: {proj_dir}")

    _http_json("POST", f"/v1/projects/{urllib.parse.quote(args.project_id)}/init")
    uploaded: list[dict[str, Any]] = []
    ref_urls: list[str] = []
    options = {"overwrite": args.overwrite, "preflight": True, "normalize": args.normalize,
               "ref_resolution": args.ref_resolution}
    if args.allow_sdr_master_transcode:
        options["allow_sdr_master_transcode"] = True

    def _upload_tree(base_dir: Path, target_name: str, skip_links: bool = False) -> None:
        for f in sorted(base_dir.rglob("*")):
            if not f.is_file() or f.name.startswith("."):
                continue
            urls = _extract_links_from_file(f) if skip_links else []
            if urls:
                ref_urls.extend(urls)
                if f.suffix.lower() == ".url":
                    continue
            rel_parent = f.relative_to(base_dir).parent.as_posix()
            sub = "" if rel_parent == "." else rel_parent
            uploaded.append(
                _stream_upload_raw(args.project_id, f, target=target_name, subdir=sub, **options)
            )

    brutos_dir = _find_subdir(proj_dir, ("brutos", "raw", "inbox"))
    if brutos_dir:
        _upload_tree(brutos_dir, "inbox")
    for f in sorted(proj_dir.iterdir()):
        if f.is_file() and f.suffix.lower() in _MEDIA_EXT and not f.name.startswith("."):
            uploaded.append(_stream_upload_raw(args.project_id, f, target="inbox", **options))

    assets_dir = _find_subdir(proj_dir, ("assets", "brolls", "overlays", "images"))
    if assets_dir:
        _upload_tree(assets_dir, "hf_assets")

    refs_dir = _find_subdir(proj_dir, ("referencias", "references", "refs"))
    if refs_dir:
        _upload_tree(refs_dir, "references", skip_links=True)

    _emit(
        {
            "project_id": args.project_id,
            "local_dir": str(proj_dir),
            "uploaded_count": sum(item.get("status") != "reused" for item in uploaded),
            "reused_count": sum(bool(item.get("reused")) for item in uploaded),
            "body_bytes_sent": sum(item.get("body_bytes_sent", 0) for item in uploaded),
            "bytes_saved": sum(item.get("bytes_saved", 0) for item in uploaded if not item.get("reused")),
            "reference_urls": list(dict.fromkeys(ref_urls)),
            "files": uploaded,
        }
    )
    return 0


def cmd_projects(args: argparse.Namespace) -> int:
    query = urllib.parse.urlencode({"tier": args.tier, "include_sizes": str(args.sizes).lower()})
    payload = _http_json("GET", f"/v1/projects?{query}")
    if payload.get("degraded"):
        tiers = ", ".join(payload.get("unavailable_tiers", []))
        print(f"Catálogo degradado. Tiers indisponíveis: {tiers}. {payload.get('storage_warning', '')}", file=sys.stderr)
    for project in payload.get("projects", []):
        if project.get("sizes_partial") or project.get("unreadable_entries"):
            print(f"{project['project_id']}: {project.get('unreadable_entries', 0)} entradas ilegíveis.",
                  file=sys.stderr)
    _emit(payload)
    return 0


def cmd_init(args: argparse.Namespace) -> int:
    _emit(_http_json("POST", f"/v1/projects/{urllib.parse.quote(args.project_id)}/init"))
    return 0


def cmd_upload(args: argparse.Namespace) -> int:
    src = Path(args.path).expanduser().resolve() if args.path else _input_dir()
    if src is None:
        raise RuntimeError("Informe um caminho ou configure M8_INPUT_DIR com 'm8.py config'.")
    if not src.exists():
        raise FileNotFoundError(f"Caminho não encontrado: {src}")

    results: list[dict[str, Any]] = []
    if src.is_file():
        results.append(
            _stream_upload_raw(
                args.project_id, src, target=args.target, subdir=args.subdir, overwrite=args.overwrite
            )
        )
    else:
        files = sorted(f for f in src.rglob("*") if f.is_file() and not f.name.startswith("."))
        if not files:
            raise RuntimeError(f"Nenhum arquivo encontrado em {src}")
        for f in files:
            rel_parent = f.relative_to(src).parent.as_posix()
            sub = "/".join(p for p in (args.subdir.strip("/"), "" if rel_parent == "." else rel_parent) if p)
            results.append(
                _stream_upload_raw(
                    args.project_id, f, target=args.target, subdir=sub, overwrite=args.overwrite
                )
            )
    _emit({"project_id": args.project_id, "uploaded_count": len(results), "files": results})
    return 0


def cmd_files(args: argparse.Namespace) -> int:
    q = urllib.parse.urlencode({"scope": args.scope})
    _emit(_http_json("GET", f"/v1/projects/{urllib.parse.quote(args.project_id)}/files?{q}"))
    return 0


def _resolve_render_dest(args: argparse.Namespace, filename: str) -> Path | None:
    if getattr(args, "out_dir", None):
        return Path(args.out_dir).expanduser().resolve() / filename
    exp = _exports_root()
    if exp is not None:
        return exp / args.project_id / filename
    proj_root = _projects_root()
    if proj_root is not None:
        return proj_root / args.project_id / "prontos" / filename
    return None


def cmd_download(args: argparse.Namespace) -> int:
    remote_path = args.remote_path or "renders/final.mp4"
    if args.out:
        dest = Path(args.out).expanduser().resolve()
    else:
        dest = _resolve_render_dest(args, Path(remote_path).name)
        if dest is None:
            raise RuntimeError("Informe --out, --out-dir ou configure M8_PROJECTS_ROOT/M8_EXPORTS_ROOT.")
    saved = _download_file(args.project_id, remote_path, dest)
    _emit({"project_id": args.project_id, "remote_path": remote_path, "local_path": str(saved), "size_bytes": saved.stat().st_size})
    return 0


def cmd_noise_check(args: argparse.Namespace) -> int:
    q = f"?{urllib.parse.urlencode({'target_rel': args.target})}" if args.target else ""
    _emit(_http_json("POST", f"/v1/projects/{urllib.parse.quote(args.project_id)}/noise-check{q}"))
    return 0


def cmd_wave_cut(args: argparse.Namespace) -> int:
    edl = json.loads(Path(args.edl).expanduser().read_text(encoding="utf-8"))
    body: dict[str, Any] = {"edl_manual": edl, "grade": args.grade, "crf": args.crf, "fps": args.fps}
    if args.limiar is not None:
        body["limiar"] = args.limiar
    _emit(_heavy_job(args, f"/v1/projects/{urllib.parse.quote(args.project_id)}/wave-cut", body))
    return 0


def cmd_transcribe(args: argparse.Namespace) -> int:
    body = {
        "source_rel": args.source,
        "language": args.language,
        "diarize": args.diarize,
        "align": True,
        "align_wave": not args.no_wave_align,
    }
    res = _heavy_job(args, f"/v1/projects/{urllib.parse.quote(args.project_id)}/transcribe", body)
    if res.get("job_id"):
        _emit(res)
        return 0
    _emit(
        {
            "project_id": args.project_id,
            "segments_count": len(res.get("segments") or []),
            "words_count": len(res.get("words") or []),
            "word_wave_align": res.get("word_wave_align"),
            "timings": res.get("timings"),
        }
    )
    return 0


def cmd_word_timing(args: argparse.Namespace) -> int:
    _emit(
        _http_json(
            "POST",
            f"/v1/projects/{urllib.parse.quote(args.project_id)}/word-timing",
            {"source_rel": args.source, "transcript_rel": args.transcript},
        )
    )
    return 0


def cmd_words(args: argparse.Namespace) -> int:
    params: dict[str, Any] = {"source": args.source}
    if args.start is not None:
        params["start"] = args.start
    if args.end is not None:
        params["end"] = args.end
    q = urllib.parse.urlencode(params)
    res = _http_json("GET", f"/v1/projects/{urllib.parse.quote(args.project_id)}/words?{q}")
    if args.table:
        print(f"# {res['project_id']} | source={res['source']} | dur={res['duration_s']}s | cuts={res['cuts']}")
        for w in res.get("words") or []:
            tag = f" [{w['como']}]" if w.get("como") else ""
            print(f"{w['start']:7.3f} -> {w['end']:7.3f}  {w['text']}{tag}")
        return 0
    compact = {
        "project_id": res["project_id"],
        "source": res["source"],
        "duration_s": res["duration_s"],
        "cuts": res["cuts"],
        "words_count": res["words_count"],
        "lines": [f"{w['start']:.2f}-{w['end']:.2f}:{w['text']}" for w in (res.get("words") or [])],
    }
    _emit(compact)
    return 0


def cmd_rea_analyze(args: argparse.Namespace) -> int:
    _emit(
        _heavy_job(args, "/v1/rea/analyze", {"project_id": args.project_id, "rel_path": args.ref, "lang": args.lang})
    )
    return 0


def cmd_contact_sheet(args: argparse.Namespace) -> int:
    res = _http_json("POST", f"/v1/projects/{urllib.parse.quote(args.project_id)}/assets/contact-sheet")
    if not args.no_download:
        local = CACHE_DIR / args.project_id / "contact_sheet.jpg"
        _download_file(args.project_id, "derived/contact_sheet.jpg", local)
        res["contact_sheet_local"] = str(local)
    _emit(res)
    return 0


def cmd_slice_broll(args: argparse.Namespace) -> int:
    body = {
        "source_rel_or_abs": args.source,
        "start": args.start,
        "duration": args.duration,
        "output_name": args.out,
        "width": args.width,
        "fps": args.fps,
    }
    _emit(_heavy_job(args, f"/v1/projects/{urllib.parse.quote(args.project_id)}/assets/slice-broll", body))
    return 0


def _parse_points(spec: str | None) -> list[dict[str, Any]] | None:
    if not spec:
        return None
    out: list[dict[str, Any]] = []
    for item in spec.split(";"):
        part = item.strip()
        if not part:
            continue
        x_s, y_s, lbl_s = [p.strip() for p in part.split(",")]
        out.append({"x": float(x_s), "y": float(y_s), "label": 1 if lbl_s in ("+", "1") else 0})
    return out


def cmd_cutout(args: argparse.Namespace) -> int:
    prompts = [p.strip() for p in args.prompts.split(",") if p.strip()] if args.prompts is not None else None
    excludes = [p.strip() for p in args.exclude.split(",") if p.strip()] if args.exclude is not None else None
    body: dict[str, Any] = {
        "source_rel": args.source,
        "start": args.start,
        "duration": args.duration,
        "output_name": args.out,
        "mode": args.mode,
        "prompts": prompts,
        "exclude_prompts": excludes,
        "points": _parse_points(args.points),
        "profile": args.profile,
        "morph_close_px": args.morph_close,
        "fill_holes_max_area": args.fill_holes,
    }
    _emit(_heavy_job(args, f"/v1/projects/{urllib.parse.quote(args.project_id)}/cutout", body))
    return 0


def cmd_brand_kits(args: argparse.Namespace) -> int:
    if args.kit_id:
        _emit(_http_json("GET", f"/v1/library/brand-kits/{urllib.parse.quote(args.kit_id)}"))
    else:
        _emit(_http_json("GET", "/v1/library/brand-kits"))
    return 0


def cmd_brand_kit_save(args: argparse.Namespace) -> int:
    spec = _parse_json_arg(args.from_json) or {}
    if not isinstance(spec, dict):
        raise ValueError("--from-json deve ser um objeto JSON.")
    body: dict[str, Any] = dict(spec)
    body["id"] = args.kit_id
    if "identity_tokens" in body or "editorial_defaults" in body or body.get("type")=="Brand-Kit":
        body={"type":"Brand-Kit","schema_version":1,"version":"1.0.0","identity_tokens":{},"editorial_defaults":{},**body}
        _emit(_http_json("POST","/v1/library/brand-kits",body))
        return 0
    body["name"] = args.display_name or body.get("name") or args.kit_id
    if args.base_kit is not None:
        body["inherits"] = args.base_kit
    if args.description is not None:
        body["reason"] = args.description
    if args.colors_json is not None:
        body["colors"] = _parse_json_arg(args.colors_json)
    if args.typography_json is not None:
        body["fonts"] = _parse_json_arg(args.typography_json)
    rules = dict(body.get("rules") or {})
    if args.rules_json is not None:
        rules.update(_parse_json_arg(args.rules_json) or {})
    if args.caption_json is not None:
        rules["caption"] = _parse_json_arg(args.caption_json)
    if rules:
        body["rules"] = rules
    body["overwrite"] = args.overwrite
    _emit(_http_json("POST", "/v1/library/brand-kits", body))
    return 0


def cmd_brand_kit_evolve(args: argparse.Namespace) -> int:
    raw_patch = _parse_json_arg(args.patch_json)
    if not isinstance(raw_patch, dict) or not raw_patch:
        raise ValueError("--patch-json deve ser um objeto JSON não vazio.")
    body: dict[str, Any] = {
        "reason": args.reason,
        "source_project": args.source_project,
    }
    if "identity_tokens" in raw_patch or "editorial_defaults" in raw_patch:
        _emit(_http_json("PATCH",f"/v1/library/brand-kits/{urllib.parse.quote(args.kit_id,safe='')}",raw_patch))
        return 0
    colors = dict(raw_patch.get("colors") or {})
    fonts = dict(raw_patch.get("fonts") or {})
    rules = dict(raw_patch.get("rules") or {})
    known_top = {
        "name",
        "colors",
        "fonts",
        "rules",
        "grade_preset",
        "third_party_voice",
        "add_editorial_directives",
        "add_avoid_rules",
        "add_reference_sources",
        "allow_base_edit",
    }
    for k, v in raw_patch.items():
        if k in ("colors", "fonts", "rules"):
            continue
        if k in known_top:
            body[k] = v
        else:
            rules[k] = v
    if colors:
        body["colors"] = colors
    if fonts:
        body["fonts"] = fonts
    if rules:
        body["rules"] = rules
    _emit(_http_json("PATCH", f"/v1/library/brand-kits/{urllib.parse.quote(args.kit_id)}", body))
    return 0


def cmd_feedback(args: argparse.Namespace) -> int:
    pid = urllib.parse.quote(args.project_id)
    if args.comment:
        body: dict[str, Any] = {
            "note": args.comment,
            "scope": args.scope,
            "promote_to_brand_kit": args.promote_kit,
            "apply_override": True,
        }
        if args.rule_patch_json is not None:
            body["rule_patch"] = _parse_json_arg(args.rule_patch_json)
        _emit(_http_json("POST", f"/v1/projects/{pid}/feedback", body))
    else:
        _emit(_http_json("GET", f"/v1/projects/{pid}/feedback"))
    return 0


def cmd_scheduler(_args: argparse.Namespace) -> int:
    _emit(_http_json("GET", "/v1/scheduler"))
    return 0


def cmd_job(args: argparse.Namespace) -> int:
    _emit(_http_json("GET", f"/v1/jobs/{urllib.parse.quote(args.job_id)}"))
    return 0


def cmd_job_episodes(args: argparse.Namespace) -> int:
    job_id = urllib.parse.quote(args.job_id, safe="")
    _emit(_http_json("GET", f"/v1/jobs/{job_id}/episodes"))
    return 0


def cmd_jobs(args: argparse.Namespace) -> int:
    params: dict[str, Any] = {"limit": args.limit}
    if args.status:
        params["status"] = args.status
    if args.batch_id:
        params["batch_id"] = args.batch_id
    if args.project_id:
        params["project_id"] = args.project_id
    _emit(_http_json("GET", f"/v1/jobs?{urllib.parse.urlencode(params)}"))
    return 0


def cmd_cancel(args: argparse.Namespace) -> int:
    route = f"/v1/jobs/{urllib.parse.quote(args.job_id, safe='')}"
    if args.episode is not None:
        route += "/episodes/" + urllib.parse.quote(args.episode, safe="")
    _emit(_http_json("POST", route + "/cancel"))
    return 0


def cmd_cancel_batch(args: argparse.Namespace) -> int:
    _emit(_http_json("POST", f"/v1/batches/{urllib.parse.quote(args.batch_id, safe='')}/cancel"))
    return 0


def cmd_rea_series(args: argparse.Namespace) -> int:
    body: dict[str, Any] = {"series_id": args.series_id}
    if args.manifest:
        manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8-sig"))
        if isinstance(manifest, list):
            body["episodes"] = manifest
        elif isinstance(manifest, dict):
            body.update(manifest)
        else:
            raise ValueError("Manifesto deve ser uma lista ordenada ou um objeto com episodes")
        body["series_id"] = args.series_id
    elif args.folder:
        if not args.project:
            raise ValueError("--folder exige --project para enviar a mídia por streaming")
        folder = Path(args.folder).expanduser().resolve()
        videos = sorted(
            (path for path in folder.iterdir() if path.is_file() and path.suffix.lower() in _VIDEO_EXT),
            key=lambda path: [
                (1, int(part)) if part.isdecimal() else (0, part.casefold())
                for part in re.split(r"([0-9]+)", path.name)
            ],
        )
        if not videos:
            raise ValueError("Pasta sem vídeos reconhecidos")
        body["episodes"] = [
            {
                "episode_id": f"ep-{index:04d}", "project_id": args.project,
                "rel_path": f"inbox/references/series/{args.series_id}/{path.name}",
            }
            for index, path in enumerate(videos, start=1)
        ]
    elif not args.resume:
        raise ValueError("Informe --manifest, --folder ou --resume")

    episodes = body.get("episodes", [])
    if args.sample is not None:
        if not 1 <= args.sample <= len(episodes):
            raise ValueError("--sample exige N entre 1 e o total de episódios do manifesto")
        last = len(episodes) - 1
        indices = [last // 2] if args.sample == 1 else [
            round(index * last / (args.sample - 1)) for index in range(args.sample)
        ]
        body.update(coverage="sample", selected_episode_ids=[episodes[index]["episode_id"] for index in indices])
    elif args.all:
        body.update(coverage="all", selected_episode_ids=[])
    if len(episodes) > 8 and "coverage" not in body:
        raise ValueError("Séries com mais de 8 episódios exigem confirmação com --sample N ou --all")
    if args.publish_partial:
        body["publish_partial"] = True
    if args.resume:
        body["resume"] = True
    if args.batch:
        body["batch_id"] = args.batch
    if args.folder:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}", args.series_id):
            raise ValueError("--series-id inválido")
        _http_json("POST", f"/v1/projects/{urllib.parse.quote(args.project, safe='')}/init")
        selected = set(body.get("selected_episode_ids", []))
        for path, episode in zip(videos, episodes, strict=True):
            if not selected or episode["episode_id"] in selected:
                uploaded = _stream_upload_raw(
                    args.project, path, target="references", subdir=f"series/{args.series_id}", overwrite=False,
                )
                episode["rel_path"] = uploaded["rel_path"]
                if uploaded.get("sha256"):
                    episode["sha256"] = uploaded["sha256"]
    _emit(_http_json("POST", "/v1/ref-profiles/series", body))
    return 0


def cmd_batch_wait(args: argparse.Namespace) -> int:
    deadline = time.monotonic() + args.timeout
    bid = urllib.parse.quote(args.batch_id)
    last_progress = None
    while True:
        res = _http_json("GET", f"/v1/batches/{bid}", timeout=30)
        if res.get("done"):
            _emit(res)
            return 0 if not (res.get("failed") or res.get("cancelled")) else 1
        states = ("queued", "waiting_resource", "running", "cancelling", "completed", "failed", "cancelled")
        progress = {
            "batch_id": args.batch_id, **{state: res.get(state, 0) for state in states},
            "active_jobs": [
                {key: item.get(key) for key in ("job_id", "status", "wait_duration_sec", "run_duration_sec", "progress")}
                for item in res.get("items", []) if item["status"] in states[:4]
            ],
        }
        signature = (
            tuple(progress[state] for state in states),
            [(item["job_id"], item["status"], item["progress"]) for item in progress["active_jobs"]],
        )
        if not getattr(args, "quiet", False) and signature != last_progress:
            print(json.dumps(progress, ensure_ascii=False), file=sys.stderr, flush=True)
        last_progress = signature
        if time.monotonic() >= deadline:
            raise TimeoutError(f"Timeout ({args.timeout}s) aguardando lote {args.batch_id!r}.")
        time.sleep(max(0.5, args.interval))


def cmd_sfx_types(_args: argparse.Namespace) -> int:
    _emit(_http_json("GET", "/v1/library/sfx"))
    return 0


def _package_payload(folder: Path) -> dict[str, Any]:
    if not folder.is_dir() or folder.is_symlink():
        raise ValueError("Pasta de skill inválida")
    buffer = io.BytesIO()
    rows = []
    with zipfile.ZipFile(buffer,"w",zipfile.ZIP_DEFLATED) as archive:
        for item in sorted(folder.rglob("*"),key=lambda p:p.relative_to(folder).as_posix()):
            if item.is_symlink() or getattr(item.lstat(),"st_file_attributes",0) & 0x400:
                raise ValueError("Link ou junction no pacote")
            if item.is_file():
                rel=item.relative_to(folder).as_posix()
                data=item.read_bytes()
                rows.append(rel+":"+hashlib.sha256(data).hexdigest())
                archive.writestr(rel,data)
    fingerprint=hashlib.sha256("\n".join(rows).encode()).hexdigest()
    return {"snapshot_sha256":fingerprint,"archive":base64.b64encode(buffer.getvalue()).decode(),"approve_bridge":True}


def cmd_skills_install(args: argparse.Namespace) -> int:
    body = _package_payload(Path(args.path)) if args.path else {"git":args.git,"commit":args.commit,"approve_bridge":True}
    _emit(_http_json("POST","/v1/admin/skills/install",body))
    return 0


def cmd_skills_seed(args: argparse.Namespace) -> int:
    path=Path(args.manifest).resolve()
    entries=json.loads(path.read_text(encoding="utf-8"))["packages"]
    packages=[]
    for entry in entries:
        folder=(path.parent/entry["path"]).resolve()
        if not folder.is_relative_to(path.parent):
            raise ValueError("Caminho de pacote fora do seed")
        body=_package_payload(folder)
        if body["snapshot_sha256"]!=entry["snapshot_sha256"]:
            raise ValueError("Hash do seed divergente: "+entry["id"])
        packages.append(body)
    _emit({"installed":[_http_json("POST","/v1/admin/skills/install",p) for p in packages]})
    return 0


def cmd_profiles(args):
    root="/v1/library/"+args.cmd
    key=getattr(args,"key",None)
    if key:
        root+="/"+urllib.parse.quote(key,safe="")
    if args.cmd=="ref-profiles":
        if key:
            if args.revision is None:
                raise ValueError("Informe --revision")
            root+="/"+str(args.revision)
            if args.breakdown:
                root+="/breakdown"
            if args.pointer is not None:
                root+="/evidence?"+urllib.parse.urlencode({"pointer":args.pointer})
        else:
            query={k:getattr(args,k) for k in ("platform","stable_id","sha256") if getattr(args,k)}
            if query:
                root+="?"+urllib.parse.urlencode(query)
    file=getattr(args,"from_json",None)
    if file:
        _emit(_http_json("POST",root+"/derive" if key else root,_parse_json_arg(file)))
    else:
        _emit(_http_json("GET",root))
    return 0


def cmd_skills_catalog(args):
    root="/v1/library/skills"
    if args.cmd=="skills-read":
        name,version=args.ref.split("@",1)
        root+="/"+urllib.parse.quote(name,safe="")+"/"+urllib.parse.quote(version,safe="")
        if args.reference:
            root+="?"+urllib.parse.urlencode({"reference":args.reference})
    _emit(_http_json("GET",root))
    return 0


def cmd_visual_qa(args):
    root="/v1/projects/"+urllib.parse.quote(args.project_id,safe="")+"/visual-qa"
    if not args.capture and _queue_requested(args):
        raise ValueError("As opções de fila só se aplicam a visual-qa --capture.")
    if args.verdict:
        _emit(_http_json("POST",root+"/verdict",_parse_json_arg(args.verdict)))
    elif args.capture:
        _emit(_heavy_job(args, root+"/capture", {}))
    else:
        _emit(_http_json("GET",root+"/artifacts"))
    return 0


def cmd_default_preset(args: argparse.Namespace) -> int:
    path = "/v1/admin/default-edit-preset"
    if args.preset_id:
        if not args.reason:
            raise ValueError("Informe --reason para trocar o edit-preset padrão")
        _emit(_http_json("PUT", path, {"default_edit_preset_id": args.preset_id, "reason": args.reason}))
    else:
        _emit(_http_json("GET", path))
    return 0


def cmd_compile(args: argparse.Namespace) -> int:
    spec = json.loads(Path(args.spec).expanduser().read_text(encoding="utf-8"))
    if getattr(args, "overlay_profile", None):
        spec["overlay_profiles"] = list(
            dict.fromkeys([*(spec.get("overlay_profiles") or []), *args.overlay_profile])
        )
    if getattr(args, "brand_kit", None):
        spec["brand_kit"] = args.brand_kit
    if getattr(args, "edit_preset", None):
        spec["edit_preset"] = args.edit_preset
    if getattr(args, "refresh_profiles", False):
        spec["refresh_profiles"] = True
    body = {"spec": spec, "force_unlocked_only": not args.overwrite_locked}
    _emit(_http_json("POST", f"/v1/projects/{urllib.parse.quote(args.project_id)}/scene-compile", body))
    return 0


def cmd_approve(args: argparse.Namespace) -> int:
    route = f"/v1/projects/{urllib.parse.quote(args.project_id, safe='')}/approve"
    if not args.note.strip():
        raise ValueError("Informe o aval explícito do editor em --note")
    reviewed = args.hash or _http_json("GET", route)["composition_hash"]
    body = {
        "composition_hash": reviewed, "approval_note": args.note, "approved_by": args.approved_by,
        "acknowledge_qa_warnings": args.acknowledge_qa_warnings,
    }
    try:
        _emit(_http_json("POST", route, body))
    except EngineHTTPError as exc:
        if exc.status_code != 409 or not isinstance(exc.detail, dict):
            raise
        _emit({"status_code": 409, **exc.detail})
        return 1
    return 0


def cmd_render(args: argparse.Namespace) -> int:
    body = {
        "quality": args.quality,
        "fps": args.fps,
        "gpu": True,
        "output_name": args.output_name,
        "soundtrack_path": args.soundtrack,
        "run_qa": not args.no_qa,
    }
    if args.retain_intermediate:
        body["retain_intermediate"] = True
    if args.visual_qa_mode != "review":
        body["visual_qa_mode"]=args.visual_qa_mode
    if getattr(args, "autopilot_authorized", False):
        body["autopilot_authorized"] = True
    if getattr(args, "authorization_note", None):
        body["authorization_note"] = args.authorization_note
    try:
        res = _heavy_job(args, f"/v1/projects/{urllib.parse.quote(args.project_id)}/render", body)
    except EngineHTTPError as exc:
        if exc.status_code != 409 or not isinstance(exc.detail, dict):
            raise
        _emit({"status_code": 409, **exc.detail})
        return 1
    if res.get("job_id"):
        _emit(res)
        return 0
    qa = res.get("qa") or {}
    if not args.no_download:
        if not args.no_qa and qa.get("folha"):
            portao_local = CACHE_DIR / args.project_id / "portao.png"
            _download_file(args.project_id, "renders/portao.png", portao_local)
            res["portao_local"] = str(portao_local)
        if args.no_qa or qa.get("passou"):
            dest = _resolve_render_dest(args, args.output_name)
            if dest is not None:
                _download_file(args.project_id, f"renders/{args.output_name}", dest)
                res["final_local"] = str(dest)
    _emit(res)
    return 0


def cmd_qa(args: argparse.Namespace) -> int:
    body = {"video_rel": args.video, "fps": args.fps, "ajustar_volume": False if args.no_volume_adjust else None}
    res = _heavy_job(args, f"/v1/projects/{urllib.parse.quote(args.project_id)}/qa", body)
    if res.get("job_id"):
        _emit(res)
        return 0
    if not args.no_download and res.get("folha"):
        portao_local = CACHE_DIR / args.project_id / "portao.png"
        _download_file(args.project_id, "renders/portao.png", portao_local)
        res["portao_local"] = str(portao_local)
    _emit(res)
    return 0


def cmd_storage(args: argparse.Namespace) -> int:
    _emit(_http_json("GET", f"/v1/projects/{urllib.parse.quote(args.project_id)}/storage"))
    return 0


def cmd_tier(args: argparse.Namespace) -> int:
    installed = m8_update.local_version(REPO_ROOT)
    health = _http_json("GET", "/health", timeout=4)
    if not m8_update.compatible(installed, health):
        raise RuntimeError(
            f"Engine incompatível para transição de storage. "
            f"Versão mínima exigida pelo cliente: {installed['min_server_version']}."
        )
    body = {"target_tier": args.to, "keep_renders_in_cold": not args.no_keep_renders}
    _emit(_http_json("POST", f"/v1/projects/{urllib.parse.quote(args.project_id)}/storage/transition", body))
    return 0


def cmd_hydrate_check(args: argparse.Namespace) -> int:
    _emit(_http_json("GET", f"/v1/projects/{urllib.parse.quote(args.project_id)}/storage/hydrate-check"))
    return 0


def cmd_purge_total(args: argparse.Namespace) -> int:
    body = {"confirm": True, "confirm_slug": args.confirm_slug}
    _emit(_http_json("POST", f"/v1/projects/{urllib.parse.quote(args.project_id)}/storage/purge-total", body))
    return 0


def _drive_path(project_id: str, operation: str) -> str:
    return f"/v1/projects/{urllib.parse.quote(project_id, safe='')}/drive/{operation}"


def cmd_drive_scan(args: argparse.Namespace) -> int:
    body = {"links": args.link} if args.link else {}
    _emit(_http_json("POST", _drive_path(args.project_id, "scan"), body, timeout=45))
    return 0


def cmd_drive_sources(args: argparse.Namespace) -> int:
    query = urllib.parse.urlencode({
        name: value for name, value in {"scan_id": args.scan_id, "cursor": args.cursor, "limit": args.limit}.items()
        if value is not None
    })
    path = _drive_path(args.project_id, "sources")
    _emit(_http_json("GET", f"{path}?{query}" if query else path))
    return 0


def cmd_drive_ingest(args: argparse.Namespace) -> int:
    selection = json.loads(args.selection.read_text(encoding="utf-8-sig"))
    if not isinstance(selection, dict):
        raise ValueError("--selection deve conter um objeto JSON com scan_id e items.")
    _emit(_http_json("POST", _drive_path(args.project_id, "ingest"), selection))
    return 0


def cmd_ingest_url(args: argparse.Namespace) -> int:
    body: dict[str, Any] = {
        "url": args.url,
        "intent": args.intent,
        "project_id": args.project,
        "target_name": args.name,
        "subdir": args.subdir,
        "overwrite": args.overwrite,
        "lang": args.lang,
        "prepare_broll": not args.no_prepare_broll,
    }
    if args.max_height is not None:
        body["max_height"] = args.max_height
    if args.resolution is not None:
        body["max_resolution"] = args.resolution
    if args.mode is not None:
        body["normalize_mode"] = args.mode

    if args.intent in {"save_inbox", "save_reference", "save_asset"}:
        body.update(normalize=args.normalize, ref_resolution=args.ref_resolution)
    elif args.normalize != "auto" or args.ref_resolution != "720p":
        raise ValueError("--raw, --normalize e --ref-resolution se aplicam aos intents save_* do projeto.")

    if args.intent not in ("inspect", "return"):
        _emit(_heavy_job(args, "/v1/ingest-url", body))
        return 0
    if _queue_requested(args):
        raise ValueError("As opções de fila só se aplicam a --intent rea_analyze ou save_*.")
    if args.intent == "inspect":
        _emit(_http_json("POST", "/v1/ingest-url", body, timeout=1800))
        return 0

    if args.out:
        dest = Path(args.out).expanduser().resolve()
    else:
        base_dir = _output_dir() or Path.cwd()
        fname = args.name or "ingest_download.mp4"
        if not fname.lower().endswith(".mp4"):
            fname = f"{Path(fname).stem}.mp4"
        dest = (base_dir / fname).resolve()

    try:
        _emit(download_one(f"{_base_url()}/v1/ingest-url", _auth_headers(), body, dest))
        return 0
    except urllib.error.HTTPError as exc:
        with exc:
            err = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code} em /v1/ingest-url: {err}") from exc


def cmd_download_batch(args: argparse.Namespace) -> int:
    if not 1 <= args.concurrency <= 8 or not 1 <= args.pad <= 9:
        raise ValueError("Use concorrência entre 1 e 8 e pad entre 1 e 9.")
    report = run_batch(args, f"{_base_url()}/v1/ingest-url", _auth_headers())
    _emit(report)
    return int(bool(report["failed"]))


def _add_async_flags(p: argparse.ArgumentParser) -> None:
    p.add_argument("--no-wait", "--async", dest="no_wait", action="store_true",
                   help="Devolve o ticket imediatamente. O padrão acompanha o job até concluir.")
    p.add_argument("--batch", help="Devolve o ticket e agrupa o job para batch-wait.")
    p.add_argument("--request-id", help="Reutiliza o identificador de uma submissão anterior do mesmo pedido.")


def _add_portaria_flags(parser: argparse.ArgumentParser) -> None:
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--normalize", choices=["auto", "off"], default="auto")
    modes.add_argument("--raw", dest="normalize", action="store_const", const="off",
                       help="Preserva os bytes originais recebidos pela engine.")
    parser.add_argument("--ref-resolution", choices=["720p", "1080p"], default="720p")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="m8.py", description="Cliente CLI leve para media8-engine.")
    sub = p.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("config")
    c.add_argument("--show", action="store_true")
    c.add_argument("--url")
    c.add_argument("--api-key")
    c.add_argument("--projects-root")
    c.add_argument("--exports-root")
    c.add_argument("--input-dir")
    c.add_argument("--output-dir")
    c.add_argument("--brand-kit")
    c.add_argument("--create-dirs", action="store_true")
    c.set_defaults(func=cmd_config)

    ck = sub.add_parser("check")
    ck.set_defaults(func=cmd_check)

    sc = sub.add_parser("scan")
    sc.add_argument("path", nargs="?")
    sc.add_argument("--single", action="store_true")
    sc.set_defaults(func=cmd_scan)

    pr = sub.add_parser("projects")
    pr.add_argument("--tier", choices=("all", "hot", "warm", "cold"), default="all")
    pr.add_argument("--sizes", action="store_true", help="Inclui tamanhos e subtotais.")
    pr.set_defaults(func=cmd_projects)

    ini = sub.add_parser("init")
    ini.add_argument("project_id")
    ini.set_defaults(func=cmd_init)

    up = sub.add_parser("upload")
    up.add_argument("project_id")
    up.add_argument("path", nargs="?")
    up.add_argument("--target", default="inbox", choices=["inbox", "references", "recipe", "hf_assets"])
    up.add_argument("--subdir", default="")
    up.add_argument("--overwrite", action="store_true")
    up.set_defaults(func=cmd_upload)

    upp = sub.add_parser("upload-project")
    upp.add_argument("project_id")
    upp.add_argument("local_dir")
    upp.add_argument("--overwrite", action="store_true")
    _add_portaria_flags(upp)
    upp.add_argument("--allow-sdr-master-transcode", action="store_true",
                     help="Autoriza reduzir a precisão dos brutos SDR marcados BT.709.")
    upp.set_defaults(func=cmd_upload_project)

    fl = sub.add_parser("files")
    fl.add_argument("project_id")
    fl.add_argument("--scope", default="all", choices=["all", "inbox", "derived", "recipe", "hf", "renders"])
    fl.set_defaults(func=cmd_files)

    dl = sub.add_parser("download")
    dl.add_argument("project_id")
    dl.add_argument("remote_path", nargs="?")
    dl.add_argument("--out")
    dl.add_argument("--out-dir")
    dl.set_defaults(func=cmd_download)

    nc = sub.add_parser("noise-check")
    nc.add_argument("project_id")
    nc.add_argument("--target")
    nc.set_defaults(func=cmd_noise_check)

    wc = sub.add_parser("wave-cut")
    wc.add_argument("project_id")
    wc.add_argument("--edl", required=True)
    wc.add_argument("--grade")
    wc.add_argument("--limiar", type=float)
    wc.add_argument("--crf", type=int, default=18)
    wc.add_argument("--fps", type=float)
    _add_async_flags(wc)
    wc.set_defaults(func=cmd_wave_cut)

    tr = sub.add_parser("transcribe")
    tr.add_argument("project_id")
    tr.add_argument("--source", default="hf/assets/cut.mp4")
    tr.add_argument("--language", default="pt")
    tr.add_argument("--diarize", action="store_true")
    tr.add_argument("--no-wave-align", action="store_true")
    _add_async_flags(tr)
    tr.set_defaults(func=cmd_transcribe)

    wt = sub.add_parser("word-timing")
    wt.add_argument("project_id")
    wt.add_argument("--source", default="hf/assets/cut.mp4")
    wt.add_argument("--transcript", default="recipe/whisperx.json")
    wt.set_defaults(func=cmd_word_timing)

    wd = sub.add_parser("words")
    wd.add_argument("project_id")
    wd.add_argument("--start", type=float)
    wd.add_argument("--end", type=float)
    wd.add_argument("--source", default="auto", choices=["auto", "onda", "whisperx"])
    wd.add_argument("--table", action="store_true")
    wd.set_defaults(func=cmd_words)

    ra = sub.add_parser("rea-analyze")
    ra.add_argument("project_id")
    ra.add_argument("--ref", required=True)
    ra.add_argument("--lang", default="en", choices=["en", "zh"])
    _add_async_flags(ra)
    ra.set_defaults(func=cmd_rea_analyze)

    rs = sub.add_parser("rea-series", help="Gera um ref-profile para uma série ordenada")
    rs.add_argument("--series-id", required=True)
    inputs = rs.add_mutually_exclusive_group()
    inputs.add_argument("--manifest", help="Arquivo JSON com episódios em ordem")
    inputs.add_argument("--folder", help="Pasta local com episódios numerados")
    rs.add_argument("--project", help="Projeto para envio da pasta ao servidor")
    coverage = rs.add_mutually_exclusive_group()
    coverage.add_argument("--all", action="store_true")
    coverage.add_argument("--sample", type=int, metavar="N")
    rs.add_argument("--resume", action="store_true")
    rs.add_argument("--publish-partial", action="store_true")
    rs.add_argument("--batch")
    rs.set_defaults(func=cmd_rea_series)

    cs = sub.add_parser("contact-sheet")
    cs.add_argument("project_id")
    cs.add_argument("--no-download", action="store_true")
    cs.set_defaults(func=cmd_contact_sheet)

    sb = sub.add_parser("slice-broll")
    sb.add_argument("project_id")
    sb.add_argument("--source", required=True)
    sb.add_argument("--start", type=float, required=True)
    sb.add_argument("--duration", type=float, required=True)
    sb.add_argument("--out", required=True)
    sb.add_argument("--width", type=int)
    sb.add_argument("--fps", type=float)
    _add_async_flags(sb)
    sb.set_defaults(func=cmd_slice_broll)

    co = sub.add_parser("cutout")
    co.add_argument("project_id")
    co.add_argument("--start", type=float, default=0.0)
    co.add_argument("--duration", type=float, default=6.0)
    co.add_argument("--out", required=True)
    co.add_argument("--source", default="hf/assets/cut.mp4")
    co.add_argument("--mode", default="prompt", choices=["prompt", "auto", "smart", "points"])
    co.add_argument("--prompts")
    co.add_argument("--exclude")
    co.add_argument("--points")
    co.add_argument("--profile", default="webm-alpha", choices=["webm-alpha", "prores4444"])
    co.add_argument("--morph-close", type=int)
    co.add_argument("--fill-holes", type=int)
    _add_async_flags(co)
    co.set_defaults(func=cmd_cutout)

    ep=sub.add_parser("edit-presets")
    ep.add_argument("key",nargs="?")
    ep.add_argument("--from-json")
    ep.set_defaults(func=cmd_profiles)

    ref=sub.add_parser("ref-profiles")
    ref.add_argument("key",nargs="?")
    ref.add_argument("--revision",type=int)
    ref.add_argument("--platform")
    ref.add_argument("--stable-id")
    ref.add_argument("--sha256")
    choice=ref.add_mutually_exclusive_group()
    choice.add_argument("--breakdown",action="store_true")
    choice.add_argument("--pointer")
    ref.set_defaults(func=cmd_profiles)

    sub.add_parser("skills-list").set_defaults(func=cmd_skills_catalog)
    sr=sub.add_parser("skills-read")
    sr.add_argument("ref")
    sr.add_argument("--reference")
    sr.set_defaults(func=cmd_skills_catalog)

    vq=sub.add_parser("visual-qa")
    vq.add_argument("project_id")
    action=vq.add_mutually_exclusive_group()
    action.add_argument("--capture",action="store_true")
    action.add_argument("--verdict")
    _add_async_flags(vq)
    vq.set_defaults(func=cmd_visual_qa)
    sk = sub.add_parser("skills-install")
    source = sk.add_mutually_exclusive_group(required=True)
    source.add_argument("--path")
    source.add_argument("--git")
    sk.add_argument("--commit")
    sk.set_defaults(func=cmd_skills_install)
    seed = sub.add_parser("skills-seed")
    seed.add_argument("--manifest",default=str(REPO_ROOT/"skill-packages/library-seed.json"))
    seed.set_defaults(func=cmd_skills_seed)
    default = sub.add_parser("default-preset")
    default.add_argument("preset_id", nargs="?")
    default.add_argument("--reason")
    default.set_defaults(func=cmd_default_preset)

    bk = sub.add_parser("brand-kits")
    bk.add_argument("kit_id", nargs="?")
    bk.set_defaults(func=cmd_brand_kits)

    bks = sub.add_parser("brand-kit-save")
    bks.add_argument("kit_id")
    bks.add_argument("--from-json")
    bks.add_argument("--display-name")
    bks.add_argument("--description")
    bks.add_argument("--base-kit")
    bks.add_argument("--colors-json")
    bks.add_argument("--typography-json")
    bks.add_argument("--caption-json")
    bks.add_argument("--rules-json")
    bks.add_argument("--overwrite", action="store_true")
    bks.set_defaults(func=cmd_brand_kit_save)

    bke = sub.add_parser("brand-kit-evolve")
    bke.add_argument("kit_id")
    bke.add_argument("--patch-json", required=True)
    bke.add_argument("--reason", required=True)
    bke.add_argument("--source-project")
    bke.add_argument("--author", default="agent")
    bke.set_defaults(func=cmd_brand_kit_evolve)

    fb = sub.add_parser("feedback")
    fb.add_argument("project_id")
    fb.add_argument("--comment")
    fb.add_argument("--category", default="visual")
    fb.add_argument("--scope", default="project", choices=["project", "brand_kit", "house"])
    fb.add_argument("--rule-patch-json")
    fb.add_argument("--promote-kit")
    fb.add_argument("--author", default="user")
    fb.set_defaults(func=cmd_feedback)

    sch = sub.add_parser("scheduler")
    sch.set_defaults(func=cmd_scheduler)

    jb = sub.add_parser("job")
    jb.add_argument("job_id")
    jb.set_defaults(func=cmd_job)

    jbe = sub.add_parser("job-episodes", help="Mostra o progresso por episódio de um job REA")
    jbe.add_argument("job_id")
    jbe.set_defaults(func=cmd_job_episodes)

    jbs = sub.add_parser("jobs")
    jbs.add_argument("--status")
    jbs.add_argument("--batch-id")
    jbs.add_argument("--project-id")
    jbs.add_argument("--limit", type=int, default=50)
    jbs.set_defaults(func=cmd_jobs)

    cancel = sub.add_parser("cancel")
    cancel.add_argument("job_id")
    cancel.add_argument("--episode", help="Cancela apenas o episódio indicado")
    cancel.set_defaults(func=cmd_cancel)

    cancel_batch = sub.add_parser("cancel-batch")
    cancel_batch.add_argument("batch_id")
    cancel_batch.set_defaults(func=cmd_cancel_batch)

    bw = sub.add_parser("batch-wait")
    bw.add_argument("batch_id")
    bw.add_argument("--interval", type=float, default=2.0)
    bw.add_argument("--timeout", type=float, default=1800.0)
    bw.add_argument("--quiet", action="store_true")
    bw.set_defaults(func=cmd_batch_wait)

    sx = sub.add_parser("sfx-types")
    sx.set_defaults(func=cmd_sfx_types)

    cp = sub.add_parser("compile")
    cp.add_argument("project_id")
    cp.add_argument("--spec", required=True)
    cp.add_argument("--overwrite-locked", action="store_true")
    cp.add_argument("--overlay-profile", action="append", help="Aplica overlay-profile pelo ID ou alias (ex.: popcine_ciclope). Repetível.")
    cp.add_argument("--brand-kit", help="Define ou sobrescreve brand_kit no spec antes de compilar.")
    cp.add_argument("--edit-preset", help="Define ou sobrescreve edit_preset no spec antes de compilar.")
    cp.add_argument("--refresh-profiles", action="store_true", help="Ignora pin anterior para atualizar versões.")
    cp.set_defaults(func=cmd_compile)

    rn = sub.add_parser("render")
    rn.add_argument("project_id")
    rn.add_argument("--quality", default="delivery", choices=["draft", "standard", "delivery", "high"])
    rn.add_argument("--fps", type=float)
    rn.add_argument("--output-name", default="final.mp4")
    rn.add_argument("--soundtrack")
    rn.add_argument("--retain-intermediate", action="store_true", help="Preserva o render bruto após mixagem")
    rn.add_argument("--out-dir")
    approve = sub.add_parser("approve")
    approve.add_argument("project_id")
    approve.add_argument("--hash", help="SHA-256 da composição revisada pelo editor")
    approve.add_argument("--note", required=True)
    approve.add_argument("--approved-by", default="editor")
    approve.add_argument("--acknowledge-qa-warnings", action="store_true")
    approve.set_defaults(func=cmd_approve)
    sub.add_parser("update").set_defaults(func=cmd_update)
    rn.add_argument("--autopilot-authorized", action="store_true")
    rn.add_argument("--authorization-note")
    rn.add_argument("--visual-qa-mode",choices=["review","autopilot"],default="review")
    rn.add_argument("--no-qa", action="store_true")
    rn.add_argument("--no-download", action="store_true")
    _add_async_flags(rn)
    rn.set_defaults(func=cmd_render)

    qa = sub.add_parser("qa")
    qa.add_argument("project_id")
    qa.add_argument("--video", default="renders/final.mp4")
    qa.add_argument("--fps", type=float, default=3.0)
    qa.add_argument("--no-volume-adjust", action="store_true")
    qa.add_argument("--no-download", action="store_true")
    _add_async_flags(qa)
    qa.set_defaults(func=cmd_qa)

    st = sub.add_parser("storage")
    st.add_argument("project_id")
    st.set_defaults(func=cmd_storage)

    tr_cmd = sub.add_parser(
        "tier", help="Em S3, WARM v2 preserva a árvore visível, incluindo inbox/.",
        description=(
            "Em S3, WARM v2 preserva a árvore visível completa, incluindo inbox/, referências e diretórios vazios. "
            "WARM v2 → HOT restaura a árvore e mantém uma geração para rollback. "
            "COLD v2 guarda recipe/ e, por padrão, os renders em seus caminhos originais."
        ),
    )
    tr_cmd.add_argument("project_id")
    tr_cmd.add_argument("--to", required=True, choices=["HOT", "WARM", "COLD"])
    tr_cmd.add_argument("--no-keep-renders", action="store_true", help="Em COLD v2, guarda apenas recipe/.")
    tr_cmd.set_defaults(func=cmd_tier)

    hy = sub.add_parser(
        "hydrate-check", help="Confere originais esperados, sobretudo em COLD ou S3 legado v1.",
        description="Confere originais pelo manifesto disponível. WARM v2 preserva o inbox/ visível.",
    )
    hy.add_argument("project_id")
    hy.set_defaults(func=cmd_hydrate_check)

    pg = sub.add_parser("purge-total")
    pg.add_argument("project_id")
    pg.add_argument("--confirm-slug", required=True)
    pg.set_defaults(func=cmd_purge_total)

    drive_scan = sub.add_parser("drive-scan", help="Descobre arquivos do Drive sem baixar mídia.")
    drive_scan.add_argument("project_id")
    drive_scan.add_argument("--link", action="append", help="Link do Drive. Repita para várias fontes.")
    drive_scan.set_defaults(func=cmd_drive_scan)

    drive_sources = sub.add_parser("drive-sources", help="Lista fontes, árvore e recibos do Drive.")
    drive_sources.add_argument("project_id")
    drive_sources.add_argument("--scan-id")
    drive_sources.add_argument("--cursor")
    drive_sources.add_argument("--limit", type=int, choices=range(1, 501), metavar="1..500")
    drive_sources.set_defaults(func=cmd_drive_sources)

    drive_ingest = sub.add_parser("drive-ingest", help="Enfileira somente os arquivos identificados na seleção.")
    drive_ingest.add_argument("project_id")
    drive_ingest.add_argument("--selection", required=True, type=Path)
    drive_ingest.set_defaults(func=cmd_drive_ingest)

    iu = sub.add_parser("ingest-url")
    iu.add_argument("url")
    iu.add_argument(
        "--intent",
        default="inspect",
        choices=["inspect", "return", "rea_analyze", "save_inbox", "save_reference", "save_asset"],
    )
    iu.add_argument("--project")
    iu.add_argument("--name")
    iu.add_argument("--subdir", default="")
    iu.add_argument("--out")
    iu.add_argument("--lang", default="en", choices=["en", "zh"])
    res = iu.add_mutually_exclusive_group()
    res.add_argument("--max-height", type=int)
    res.add_argument("--resolution", choices=["1080p", "720p", "4k", "2160p", "source"])
    iu.add_argument("--mode", choices=["fast", "light", "edit"])
    iu.add_argument("--overwrite", action="store_true")
    iu.add_argument("--no-prepare-broll", action="store_true")
    _add_async_flags(iu)
    _add_portaria_flags(iu)
    iu.set_defaults(func=cmd_ingest_url)

    batch = sub.add_parser("download-batch", help="Baixa uma lista numerada de vídeos com retomada.")
    batch.add_argument("urls", nargs="*")
    batch.add_argument("--urls-file", type=Path)
    batch.add_argument("--out", required=True, type=Path)
    batch.add_argument("--prefix", default="ep")
    batch.add_argument("--pad", type=int, default=2)
    batch.add_argument("--template")
    batch.add_argument("--resolution", choices=["1080p", "720p", "4k", "2160p", "source"])
    batch.add_argument("--mode", choices=["fast", "light", "edit"], default="fast")
    batch.add_argument("--concurrency", type=int, default=3)
    batch.add_argument("--resume", action=argparse.BooleanOptionalAction, default=True)
    batch.set_defaults(func=cmd_download_batch)

    voice_cli.register_voice_subparser(
        sub,
        _add_async_flags,
        _add_portaria_flags,
        deps={"http_json": _http_json, "emit": _emit, "heavy_job": _heavy_job},
    )

    library_cli.register_library_subparsers(
        sub,
        deps={
            "http_json": _http_json,
            "emit": _emit,
            "parse_json_arg": _parse_json_arg,
            "base_url": _base_url,
            "auth_headers": _auth_headers,
            "http_error_cls": EngineHTTPError,
        },
    )

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        _load_env()
        return args.func(args)
    except JobWaitInterrupted:
        return 130
    except Exception as exc:
        if args.func in (cmd_check, cmd_update):
            _emit_update_result({"error": str(exc), "updated": False, "reload_skills": False})
        else:
            error = {"error": str(exc)}
            if isinstance(exc, EngineHTTPError):
                error.update(status_code=exc.status_code, detail=exc.detail)
            print(json.dumps(error, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
