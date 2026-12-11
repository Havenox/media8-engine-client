"""Run a resumable batch of streamed downloads with a bounded per-platform queue."""
from __future__ import annotations

import concurrent.futures
import hashlib
import json
import random
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit

MEDIA_FIELDS = {
    "extract_download_ms": "Extract-Download-Ms",
    "queue_ms": "Queue-Ms",
    "normalize_ms": "Normalize-Ms",
    "input_bytes": "Input-Bytes",
    "output_bytes": "Output-Bytes",
    "input_resolution": "Input-Resolution",
    "output_resolution": "Output-Resolution",
    "encoder_used": "Encoder-Used",
    "gpu_fallback_reason": "Gpu-Fallback-Reason",
    "remux_only": "Remux-Only",
}


def download_one(url, headers, body, dest, *, validate=None):
    request = urllib.request.Request(
        url, data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", **headers}, method="POST",
    )
    dest.parent.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    part = None
    try:
        with urllib.request.urlopen(request, timeout=1000) as response:
            time_to_headers = time.monotonic() - started
            sha = hashlib.sha256()
            total = 0
            with NamedTemporaryFile(dir=dest.parent, prefix=f".{dest.name}.", suffix=".part", delete=False) as out:
                part = Path(out.name)
                for chunk in iter(lambda: response.read(1 << 20), b""):
                    out.write(chunk)
                    sha.update(chunk)
                    total += len(chunk)
            if total <= 0 or response.headers.get("Content-Length", str(total)) != str(total):
                raise ValueError("Tamanho do download inválido")
            expected = response.headers.get("X-Media-Sha256", "").strip().lower()
            if expected and expected != sha.hexdigest():
                raise ValueError("SHA-256 divergente no retorno")
            media = {}
            for field, suffix in MEDIA_FIELDS.items():
                value = response.headers.get(f"X-Media-{suffix}")
                if value is not None:
                    media[field] = int(value) if field.endswith(("_ms", "_bytes")) else (
                        value.lower() == "true" if field == "remux_only" else value
                    )
            result = {
                "intent": "return", "local_file": str(dest), "size_bytes": total, "sha256": sha.hexdigest(),
                "platform": response.headers.get("X-Source-Platform"),
                "duration": response.headers.get("X-Media-Duration"),
                "auth_mode": response.headers.get("X-Auth-Mode"),
                "time_to_headers_ms": round(time_to_headers * 1000),
                "transfer_ms": round((time.monotonic() - started - time_to_headers) * 1000),
                **media,
            }
        if validate and not validate(part):
            raise ValueError("FFprobe rejeitou a mídia recebida")
        part.replace(dest)
        return result
    finally:
        if part is not None:
            part.unlink(missing_ok=True)


@dataclass
class Item:
    index: int
    url: str
    target: Path
    domain: str
    attempts: int = 0
    ready_at: float = 0.0


def valid_video(path: Path, ffprobe: str) -> bool:
    if not path.is_file() or path.stat().st_size == 0:
        return False
    try:
        probe = subprocess.run(
            [ffprobe, "-v", "error", "-select_streams", "v:0", "-show_entries",
             "stream=codec_type:format=duration,format_name", "-of", "json", str(path)],
            capture_output=True, text=True, timeout=25,
        )
        info = json.loads(probe.stdout) if probe.returncode == 0 else {}
        fmt = info.get("format", {})
        return bool(info.get("streams") and "mp4" in fmt.get("format_name", "").split(",")
                    and float(fmt.get("duration", 0)) > 0)
    except (ValueError, subprocess.TimeoutExpired):
        return False


def read_items(args):
    urls = list(args.urls)
    if args.urls_file:
        if urls:
            raise ValueError("Use um arquivo ou URLs na linha de comando.")
        content = args.urls_file.read_text(encoding="utf-8-sig")
        urls = json.loads(content) if args.urls_file.suffix.casefold() == ".json" else [
            line.strip() for line in content.splitlines() if line.strip() and not line.lstrip().startswith("#")
        ]
    if not isinstance(urls, list) or not urls:
        raise ValueError("Informe uma lista de URLs.")
    items, names = [], set()
    for index, url in enumerate(urls, 1):
        if not isinstance(url, str):
            raise ValueError(f"URL inválida na posição {index}")
        parsed = urlsplit(url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError(f"URL inválida na posição {index}")
        domain = parsed.hostname.lower()
        if domain == "instagram.com" or domain.endswith(".instagram.com"):
            domain = "instagram.com"
        slug = re.sub(r"[^a-zA-Z0-9_-]", "-", parsed.path.rstrip("/").rsplit("/", 1)[-1])[:60] or "video"
        if args.template:
            # Support only named, non-traversing fields and a bounded numeric format.
            if not re.fullmatch(r"(?:[\w.-]|\{slug\}|\{index(?::0?[1-9]d)?\})+", args.template):
                raise ValueError("Template inválido")
            name = args.template.format(index=index, slug=slug)
        else:
            name = f"{args.prefix}{index:0{args.pad}d}.mp4"
        if (not re.fullmatch(r"[\w.-]+\.mp4", name, re.I)
                or len(name) > 190 or name.casefold() in names
                or re.fullmatch(r"(?:con|prn|aux|nul|com[1-9]|lpt[1-9])", name.split(".")[0], re.I)):
            raise ValueError(f"Nome inválido ou repetido na posição {index}")
        names.add(name.casefold())
        items.append(Item(index, url, args.out.resolve() / name, domain))
    return items


def run_batch(args, endpoint, headers):
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise ValueError("ffprobe é obrigatório para validar os arquivos do lote.")
    validate = lambda path: valid_video(path, ffprobe)
    items = read_items(args)
    started = time.monotonic()
    pending, results = [], {}
    for item in items:
        if args.resume and validate(item.target):
            results[item.index] = {"status": "skipped", "size_bytes": item.target.stat().st_size}
        else:
            pending.append(item)

    in_progress, throttled = {}, {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.concurrency) as pool:
        while pending or in_progress:
            now = time.monotonic()
            active = Counter(item.domain for item in in_progress.values())
            ready = []
            for item in pending:
                pause_until, reduced_until = throttled.get(item.domain, (0, 0))
                cap = 1 if reduced_until > now else (2 if item.domain == "instagram.com" else args.concurrency)
                if len(in_progress) >= args.concurrency:
                    break
                if active[item.domain] >= cap or now < max(item.ready_at, pause_until):
                    continue
                item.attempts += 1
                future = pool.submit(download_one, endpoint, headers, {
                    "url": item.url, "intent": "return", "normalize_mode": args.mode,
                    "max_resolution": args.resolution,
                }, item.target, validate=validate)
                in_progress[future] = item
                active[item.domain] += 1
                ready.append(item)
            if ready:
                pending = [item for item in pending if item not in ready]
            if in_progress:
                done, _ = concurrent.futures.wait(in_progress, timeout=0.25,
                                                 return_when=concurrent.futures.FIRST_COMPLETED)
            else:
                done = ()
                if pending:
                    time.sleep(max(0.01, min(0.25, min(
                        max(item.ready_at, throttled.get(item.domain, (0, 0))[0]) - now for item in pending
                    ))))
            for future in done:
                item = in_progress.pop(future)
                try:
                    results[item.index] = {"status": "completed", **future.result()}
                except urllib.error.HTTPError as exc:
                    try:
                        retry_after = float(exc.headers.get("Retry-After", 0))
                    except (TypeError, ValueError):
                        retry_after = 0
                    exc.close()
                    if exc.code == 429:
                        delay = max(retry_after, 2 ** item.attempts) + random.uniform(0.2, 1.0)
                        until = time.monotonic() + delay
                        until = max(until, throttled.get(item.domain, (0, 0))[0])
                        throttled[item.domain] = (until, until + 45)
                        if item.attempts < 3:
                            item.ready_at = until
                            pending.append(item)
                            continue
                    results[item.index] = {"status": "failed", "error": f"HTTP {exc.code}"}
                except (OSError, ValueError) as exc:
                    results[item.index] = {"status": "failed", "error": type(exc).__name__}
                results[item.index]["attempts"] = item.attempts

    rows = [{"index": item.index, "filename": item.target.name, **results[item.index]} for item in items]
    counts = Counter(row["status"] for row in rows)
    encoders = Counter(row.get("encoder_used", "unknown") for row in rows if row["status"] == "completed")
    report = {
        "total": len(rows), "completed": counts["completed"], "skipped": counts["skipped"],
        "failed": counts["failed"], "total_bytes": sum(row.get("size_bytes", 0) for row in rows),
        "wall_ms": round((time.monotonic() - started) * 1000),
        "phase_ms": {name: sum(row.get(name, 0) for row in rows)
                     for name in ("queue_ms", "extract_download_ms", "normalize_ms", "transfer_ms")},
        "remux_only": sum(bool(row.get("remux_only")) for row in rows),
        "encoders": dict(encoders), "episodes": rows,
    }
    print(f"{counts['completed']} concluídos, {counts['skipped']} pulados, {counts['failed']} falhos. "
          f"{report['total_bytes']:,} bytes em {report['wall_ms'] / 1000:.1f} s.", file=sys.stderr)
    return report
