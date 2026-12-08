#!/usr/bin/env python3
"""Cliente CLI fino (zero dependências externas) para o servidor media8-engine (:8780)."""

from __future__ import annotations

import argparse
import hashlib
import http.client
import json
import os
import platform
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent
ENV_FILE = REPO_ROOT / ".env"
CACHE_DIR = REPO_ROOT / ".cache"
DEFAULT_URL = "http://192.168.18.18:8780"
DEFAULT_BRAND_KIT = "consultorio-elegancia"
CHUNK_SIZE = 1 << 20  # 1 MiB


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
        f"M8_INPUT_DIR={data.get('M8_INPUT_DIR', '')}",
        f"M8_OUTPUT_DIR={data.get('M8_OUTPUT_DIR', '')}",
        f"M8_DEFAULT_BRAND_KIT={data.get('M8_DEFAULT_BRAND_KIT') or DEFAULT_BRAND_KIT}",
    ]
    ENV_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _base_url() -> str:
    return (os.environ.get("M8_ENGINE_URL") or DEFAULT_URL).rstrip("/")


def _api_key() -> str:
    return (os.environ.get("M8_API_KEY") or "").strip()


def _input_dir() -> Path | None:
    raw = (os.environ.get("M8_INPUT_DIR") or "").strip()
    return Path(raw).expanduser().resolve() if raw else None


def _output_dir() -> Path | None:
    raw = (os.environ.get("M8_OUTPUT_DIR") or "").strip()
    return Path(raw).expanduser().resolve() if raw else None


def _default_brand_kit() -> str:
    return (os.environ.get("M8_DEFAULT_BRAND_KIT") or DEFAULT_BRAND_KIT).strip()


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


def _http_json(method: str, path: str, body: dict[str, Any] | None = None, timeout: int = 1800) -> dict[str, Any]:
    url = f"{_base_url()}{path}"
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Accept": "application/json", **_auth_headers()}
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        err = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code} em {path}: {err}") from exc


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
) -> dict[str, Any]:
    sha = _sha256_file(local_file)
    size = local_file.stat().st_size
    params = urllib.parse.urlencode(
        {
            "filename": local_file.name,
            "target": target,
            "subdir": subdir,
            "overwrite": str(overwrite).lower(),
        }
    )
    path = f"/v1/projects/{urllib.parse.quote(project_id)}/upload-raw?{params}"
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
            raise RuntimeError(f"HTTP {resp.status} em {path}: {raw}")
        return json.loads(raw)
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
    elif not data.get("M8_DEFAULT_BRAND_KIT"):
        data["M8_DEFAULT_BRAND_KIT"] = DEFAULT_BRAND_KIT

    if args.input_dir is not None:
        p_in = Path(args.input_dir).expanduser().resolve()
        if args.create_dirs:
            p_in.mkdir(parents=True, exist_ok=True)
        elif not p_in.is_dir():
            raise FileNotFoundError(f"Pasta de entrada não existe: {p_in}")
        data["M8_INPUT_DIR"] = str(p_in)
        changed = True

    if args.output_dir is not None:
        p_out = Path(args.output_dir).expanduser().resolve()
        if args.create_dirs:
            p_out.mkdir(parents=True, exist_ok=True)
        elif not p_out.is_dir():
            raise FileNotFoundError(f"Pasta de saída não existe: {p_out}")
        data["M8_OUTPUT_DIR"] = str(p_out)
        changed = True

    if changed:
        _write_env_dict(data)

    _emit(
        {
            "env_file": str(ENV_FILE),
            "M8_ENGINE_URL": data.get("M8_ENGINE_URL") or DEFAULT_URL,
            "M8_INPUT_DIR": data.get("M8_INPUT_DIR", ""),
            "M8_OUTPUT_DIR": data.get("M8_OUTPUT_DIR", ""),
            "M8_DEFAULT_BRAND_KIT": data.get("M8_DEFAULT_BRAND_KIT") or DEFAULT_BRAND_KIT,
            "configured": bool(data.get("M8_INPUT_DIR") and data.get("M8_OUTPUT_DIR")),
        }
    )
    return 0


def cmd_check(_args: argparse.Namespace) -> int:
    health = _http_json("GET", "/health", timeout=15)
    sats = _http_json("GET", "/v1/satellites", timeout=15)
    in_dir = _input_dir()
    out_dir = _output_dir()
    all_sats_ok = all(bool(v.get("reachable")) for v in sats.values()) if isinstance(sats, dict) else False
    _emit(
        {
            "ok": health.get("status") == "ok" and all_sats_ok,
            "url": _base_url(),
            "curl": _curl_bin() or "",
            "gpu": (health.get("gpu") or {}).get("gpu_name"),
            "vram_free_mb": (health.get("gpu") or {}).get("vram_free_mb"),
            "gpu_lock_busy": (health.get("gpu_lock") or {}).get("busy"),
            "storage_backend": health.get("storage_backend"),
            "satellites_ok": all_sats_ok,
            "satellites": {k: bool(v.get("reachable")) for k, v in sats.items()} if isinstance(sats, dict) else {},
            "input_dir": str(in_dir) if in_dir else "",
            "input_dir_exists": bool(in_dir and in_dir.is_dir()),
            "output_dir": str(out_dir) if out_dir else "",
            "output_dir_exists": bool(out_dir and out_dir.is_dir()),
            "default_brand_kit": _default_brand_kit(),
        }
    )
    return 0 if health.get("status") == "ok" else 1


def cmd_projects(_args: argparse.Namespace) -> int:
    _emit(_http_json("GET", "/v1/projects"))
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


def cmd_download(args: argparse.Namespace) -> int:
    remote_path = args.remote_path or "renders/final.mp4"
    if args.out:
        dest = Path(args.out).expanduser().resolve()
    else:
        out_dir = _output_dir()
        if out_dir is None:
            raise RuntimeError("Informe --out ou configure M8_OUTPUT_DIR com 'm8.py config'.")
        dest = out_dir / args.project_id / Path(remote_path).name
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
    _emit(_http_json("POST", f"/v1/projects/{urllib.parse.quote(args.project_id)}/wave-cut", body))
    return 0


def cmd_transcribe(args: argparse.Namespace) -> int:
    body = {
        "source_rel": args.source,
        "language": args.language,
        "diarize": args.diarize,
        "align": True,
        "align_wave": not args.no_wave_align,
    }
    res = _http_json("POST", f"/v1/projects/{urllib.parse.quote(args.project_id)}/transcribe", body)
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
        _http_json(
            "POST",
            "/v1/rea/analyze",
            {"project_id": args.project_id, "rel_path": args.ref, "lang": args.lang},
        )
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
    _emit(_http_json("POST", f"/v1/projects/{urllib.parse.quote(args.project_id)}/assets/slice-broll", body))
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
    prompts = [p.strip() for p in args.prompts.split(",") if p.strip()] if args.prompts else None
    excludes = [p.strip() for p in args.exclude.split(",") if p.strip()] if args.exclude else None
    if args.mode == "prompt" and prompts is None:
        prompts = ["person", "microphone", "microphone stand"]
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
    _emit(_http_json("POST", f"/v1/projects/{urllib.parse.quote(args.project_id)}/cutout", body))
    return 0


def cmd_brand_kits(args: argparse.Namespace) -> int:
    if args.kit_id:
        _emit(_http_json("GET", f"/v1/library/brand-kits/{urllib.parse.quote(args.kit_id)}"))
    else:
        _emit(_http_json("GET", "/v1/library/brand-kits"))
    return 0


def cmd_sfx_types(_args: argparse.Namespace) -> int:
    _emit(_http_json("GET", "/v1/library/sfx"))
    return 0


def cmd_compile(args: argparse.Namespace) -> int:
    spec = json.loads(Path(args.spec).expanduser().read_text(encoding="utf-8"))
    if not spec.get("brand_kit"):
        spec["brand_kit"] = _default_brand_kit()
    body = {"spec": spec, "force_unlocked_only": not args.overwrite_locked}
    _emit(_http_json("POST", f"/v1/projects/{urllib.parse.quote(args.project_id)}/scene-compile", body))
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
    res = _http_json("POST", f"/v1/projects/{urllib.parse.quote(args.project_id)}/render", body)
    qa = res.get("qa") or {}
    if not args.no_download:
        if not args.no_qa and qa.get("folha"):
            portao_local = CACHE_DIR / args.project_id / "portao.png"
            _download_file(args.project_id, "renders/portao.png", portao_local)
            res["portao_local"] = str(portao_local)
        if args.no_qa or qa.get("passou"):
            out_dir = _output_dir()
            if out_dir is not None:
                final_local = out_dir / args.project_id / args.output_name
                _download_file(args.project_id, f"renders/{args.output_name}", final_local)
                res["final_local"] = str(final_local)
    _emit(res)
    return 0


def cmd_qa(args: argparse.Namespace) -> int:
    body = {"video_rel": args.video, "fps": args.fps, "ajustar_volume": not args.no_volume_adjust}
    res = _http_json("POST", f"/v1/projects/{urllib.parse.quote(args.project_id)}/qa", body)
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

    if args.intent != "return":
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

    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(f"{dest.name}.part")
    url = f"{_base_url()}/v1/ingest-url"
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", **_auth_headers()},
        method="POST",
    )
    h = hashlib.sha256()
    total = 0
    try:
        with urllib.request.urlopen(req, timeout=1800) as resp:
            with part.open("wb") as out:
                while True:
                    chunk = resp.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    total += len(chunk)
                    h.update(chunk)
                    out.write(chunk)
            expected_sha = (resp.headers.get("X-Media-Sha256") or "").strip().lower()
            actual_sha = h.hexdigest()
            if expected_sha and actual_sha != expected_sha:
                raise RuntimeError(f"SHA-256 divergente no retorno: esperado {expected_sha}, recebido {actual_sha}")
            part.replace(dest)
            _emit(
                {
                    "intent": "return",
                    "local_file": str(dest),
                    "size_bytes": total,
                    "sha256": actual_sha,
                    "platform": resp.headers.get("X-Source-Platform"),
                    "duration": resp.headers.get("X-Media-Duration"),
                    "auth_mode": resp.headers.get("X-Auth-Mode"),
                }
            )
            return 0
    except urllib.error.HTTPError as exc:
        part.unlink(missing_ok=True)
        err = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code} em /v1/ingest-url: {err}") from exc
    except Exception:
        part.unlink(missing_ok=True)
        raise


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="m8.py", description="Cliente CLI leve para media8-engine.")
    sub = p.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("config")
    c.add_argument("--show", action="store_true")
    c.add_argument("--url")
    c.add_argument("--api-key")
    c.add_argument("--input-dir")
    c.add_argument("--output-dir")
    c.add_argument("--brand-kit")
    c.add_argument("--create-dirs", action="store_true")
    c.set_defaults(func=cmd_config)

    ck = sub.add_parser("check")
    ck.set_defaults(func=cmd_check)

    pr = sub.add_parser("projects")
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

    fl = sub.add_parser("files")
    fl.add_argument("project_id")
    fl.add_argument("--scope", default="all", choices=["all", "inbox", "derived", "recipe", "hf", "renders"])
    fl.set_defaults(func=cmd_files)

    dl = sub.add_parser("download")
    dl.add_argument("project_id")
    dl.add_argument("remote_path", nargs="?")
    dl.add_argument("--out")
    dl.set_defaults(func=cmd_download)

    nc = sub.add_parser("noise-check")
    nc.add_argument("project_id")
    nc.add_argument("--target")
    nc.set_defaults(func=cmd_noise_check)

    wc = sub.add_parser("wave-cut")
    wc.add_argument("project_id")
    wc.add_argument("--edl", required=True)
    wc.add_argument("--grade", default="natural")
    wc.add_argument("--limiar", type=float)
    wc.add_argument("--crf", type=int, default=18)
    wc.add_argument("--fps", type=int, default=30)
    wc.set_defaults(func=cmd_wave_cut)

    tr = sub.add_parser("transcribe")
    tr.add_argument("project_id")
    tr.add_argument("--source", default="derived/cut.mp4")
    tr.add_argument("--language", default="pt")
    tr.add_argument("--diarize", action="store_true")
    tr.add_argument("--no-wave-align", action="store_true")
    tr.set_defaults(func=cmd_transcribe)

    wt = sub.add_parser("word-timing")
    wt.add_argument("project_id")
    wt.add_argument("--source", default="derived/cut.mp4")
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
    ra.set_defaults(func=cmd_rea_analyze)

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
    sb.add_argument("--width", type=int, default=1080)
    sb.add_argument("--fps", type=int, default=30)
    sb.set_defaults(func=cmd_slice_broll)

    co = sub.add_parser("cutout")
    co.add_argument("project_id")
    co.add_argument("--start", type=float, default=0.0)
    co.add_argument("--duration", type=float, default=6.0)
    co.add_argument("--out", required=True)
    co.add_argument("--source", default="derived/cut.mp4")
    co.add_argument("--mode", default="prompt", choices=["prompt", "auto", "smart", "points"])
    co.add_argument("--prompts")
    co.add_argument("--exclude")
    co.add_argument("--points")
    co.add_argument("--profile", default="webm-alpha", choices=["webm-alpha", "prores4444"])
    co.add_argument("--morph-close", type=int)
    co.add_argument("--fill-holes", type=int)
    co.set_defaults(func=cmd_cutout)

    bk = sub.add_parser("brand-kits")
    bk.add_argument("kit_id", nargs="?")
    bk.set_defaults(func=cmd_brand_kits)

    sx = sub.add_parser("sfx-types")
    sx.set_defaults(func=cmd_sfx_types)

    cp = sub.add_parser("compile")
    cp.add_argument("project_id")
    cp.add_argument("--spec", required=True)
    cp.add_argument("--overwrite-locked", action="store_true")
    cp.set_defaults(func=cmd_compile)

    rn = sub.add_parser("render")
    rn.add_argument("project_id")
    rn.add_argument("--quality", default="delivery", choices=["draft", "standard", "delivery", "high"])
    rn.add_argument("--fps", type=int, default=30)
    rn.add_argument("--output-name", default="final.mp4")
    rn.add_argument("--soundtrack")
    rn.add_argument("--no-qa", action="store_true")
    rn.add_argument("--no-download", action="store_true")
    rn.set_defaults(func=cmd_render)

    qa = sub.add_parser("qa")
    qa.add_argument("project_id")
    qa.add_argument("--video", default="renders/final.mp4")
    qa.add_argument("--fps", type=float, default=3.0)
    qa.add_argument("--no-volume-adjust", action="store_true")
    qa.add_argument("--no-download", action="store_true")
    qa.set_defaults(func=cmd_qa)

    st = sub.add_parser("storage")
    st.add_argument("project_id")
    st.set_defaults(func=cmd_storage)

    tr_cmd = sub.add_parser("tier")
    tr_cmd.add_argument("project_id")
    tr_cmd.add_argument("--to", required=True, choices=["HOT", "WARM", "COLD"])
    tr_cmd.add_argument("--no-keep-renders", action="store_true")
    tr_cmd.set_defaults(func=cmd_tier)

    hy = sub.add_parser("hydrate-check")
    hy.add_argument("project_id")
    hy.set_defaults(func=cmd_hydrate_check)

    pg = sub.add_parser("purge-total")
    pg.add_argument("project_id")
    pg.add_argument("--confirm-slug", required=True)
    pg.set_defaults(func=cmd_purge_total)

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
    iu.add_argument("--max-height", type=int)
    iu.add_argument("--overwrite", action="store_true")
    iu.add_argument("--no-prepare-broll", action="store_true")
    iu.set_defaults(func=cmd_ingest_url)

    return p


def main(argv: list[str] | None = None) -> int:
    _load_env()
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except Exception as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
