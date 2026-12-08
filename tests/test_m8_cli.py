"""Testes unitários do CLI m8.py usando servidor HTTP simulado (zero dependências externas)."""

from __future__ import annotations

import hashlib
import http.server
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.parse
from contextlib import redirect_stdout
from pathlib import Path
from typing import Any

CLIENT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CLIENT_ROOT))
import m8  # noqa: E402


class _MockState:
    def __init__(self) -> None:
        self.uploads: list[dict[str, Any]] = []
        self.files: dict[str, bytes] = {
            "derived/contact_sheet.jpg": b"FAKEJPEG_SHEET",
            "renders/portao.png": b"FAKEPNG_PORTAO",
            "renders/final.mp4": b"FAKE_MP4_DELIVERY_DATA",
        }
        self.requests: list[tuple[str, str, Any]] = []


class _MockHandler(http.server.BaseHTTPRequestHandler):
    state: _MockState

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def _send_json(self, code: int, payload: Any) -> None:
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlsplit(self.path)
        qs = urllib.parse.parse_qs(parsed.query)
        self.state.requests.append(("GET", parsed.path, qs))
        if parsed.path == "/health":
            return self._send_json(
                200,
                {
                    "status": "ok",
                    "gpu": {"gpu_name": "RTX 5070", "vram_free_mb": 10000},
                    "gpu_lock": {"busy": False},
                    "storage_backend": "s3",
                },
            )
        if parsed.path == "/v1/satellites":
            return self._send_json(200, {"bgremover": {"reachable": True}, "hf_renderer": {"reachable": True}})
        if parsed.path == "/v1/library/brand-kits":
            return self._send_json(200, {"brand_kits": [{"id": "consultorio-elegancia"}]})
        if parsed.path == "/v1/library/sfx":
            return self._send_json(200, {"types_count": 21, "sfx_types": [{"type": "whoosh"}]})
        if parsed.path.endswith("/words"):
            return self._send_json(
                200,
                {
                    "project_id": "demo",
                    "source": "onda",
                    "duration_s": 5.0,
                    "cuts": [],
                    "words_count": 2,
                    "words": [{"start": 0.1, "end": 0.4, "text": "Olá"}, {"start": 0.5, "end": 0.9, "text": "mundo"}],
                },
            )
        if parsed.path.endswith("/download"):
            rel = (qs.get("path") or [""])[0]
            data = self.state.files.get(rel)
            if data is None:
                return self._send_json(404, {"detail": "not found"})
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        if parsed.path == "/v1/ingest-url":
            intent = body.get("intent")
            if intent == "return":
                mp4 = b"RETURN_URL_STREAM_BYTES_" * 64
                sha = hashlib.sha256(mp4).hexdigest()
                self.send_response(200)
                self.send_header("Content-Type", "video/mp4")
                self.send_header("Content-Length", str(len(mp4)))
                self.send_header("X-Media-Sha256", sha)
                self.send_header("X-Source-Platform", "youtube")
                self.send_header("X-Media-Duration", "19.0")
                self.send_header("X-Auth-Mode", "anonymous")
                self.end_headers()
                self.wfile.write(mp4)
                return
            return self._send_json(200, {"intent": intent, "url": body.get("url"), "platform": "youtube"})
        self._send_json(200, {"ok": True})

    def do_POST(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlsplit(self.path)
        qs = urllib.parse.parse_qs(parsed.query)
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length > 0 else b""
        if parsed.path.endswith("/upload-raw"):
            sha = hashlib.sha256(raw).hexdigest()
            exp = self.headers.get("X-Expected-SHA256")
            if exp and exp != sha:
                return self._send_json(400, {"detail": "sha mismatch"})
            fname = (qs.get("filename") or ["file.bin"])[0]
            target = (qs.get("target") or ["inbox"])[0]
            self.state.uploads.append({"filename": fname, "target": target, "sha256": sha, "size_bytes": len(raw)})
            return self._send_json(
                200,
                {"project_id": "demo", "target": target, "rel_path": f"{target}/{fname}", "size_bytes": len(raw), "sha256": sha, "deduplicated": False},
            )
        body = json.loads(raw.decode("utf-8")) if raw else {}
        self.state.requests.append(("POST", parsed.path, body))
        if parsed.path.endswith("/assets/contact-sheet"):
            return self._send_json(200, {"project_id": "demo", "items_count": 1})
        if parsed.path.endswith("/scene-compile"):
            return self._send_json(200, {"project_id": "demo", "brand_kit": body["spec"].get("brand_kit"), "compiled_scenes": ["s1"]})
        if parsed.path.endswith("/render"):
            return self._send_json(200, {"final_mp4": "/data/m8studio/projects/demo/renders/final.mp4", "qa": {"passou": True, "folha": "/data/m8studio/projects/demo/renders/portao.png"}})
        if parsed.path == "/v1/ingest-url":
            intent = body.get("intent")
            if intent == "return":
                mp4 = b"RETURN_URL_STREAM_BYTES_" * 64
                sha = hashlib.sha256(mp4).hexdigest()
                self.send_response(200)
                self.send_header("Content-Type", "video/mp4")
                self.send_header("Content-Length", str(len(mp4)))
                self.send_header("X-Media-Sha256", sha)
                self.send_header("X-Source-Platform", "youtube")
                self.send_header("X-Media-Duration", "19.0")
                self.send_header("X-Auth-Mode", "anonymous")
                self.end_headers()
                self.wfile.write(mp4)
                return
            return self._send_json(200, {"intent": intent, "url": body.get("url"), "platform": "youtube"})
        self._send_json(200, {"ok": True})


class TestM8Cli(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.state = _MockState()

        class Handler(_MockHandler):
            state = self.state

        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.srv.server_address[1]
        self.thread = threading.Thread(target=self.srv.serve_forever, daemon=True)
        self.thread.start()

        self._orig_env_file = m8.ENV_FILE
        self._orig_cache_dir = m8.CACHE_DIR
        self._orig_environ = dict(os.environ)
        m8.ENV_FILE = self.root / ".env"
        m8.CACHE_DIR = self.root / ".cache"

    def tearDown(self) -> None:
        self.srv.shutdown()
        self.srv.server_close()
        m8.ENV_FILE = self._orig_env_file
        m8.CACHE_DIR = self._orig_cache_dir
        os.environ.clear()
        os.environ.update(self._orig_environ)
        self.tmp.cleanup()

    def _run(self, argv: list[str]) -> str:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = m8.main(argv)
        self.assertEqual(rc, 0)
        return buf.getvalue()

    def test_config_check_upload_words_contact_compile_render_and_tier(self) -> None:
        in_dir = self.root / "in"
        out_dir = self.root / "out"
        in_dir.mkdir()
        (in_dir / "clip.mp4").write_bytes(b"STREAM_TEST_BYTES_12345")

        cfg_out = json.loads(
            self._run(
                [
                    "config",
                    "--url",
                    f"http://127.0.0.1:{self.port}",
                    "--input-dir",
                    str(in_dir),
                    "--output-dir",
                    str(out_dir),
                    "--brand-kit",
                    "consultorio-elegancia",
                    "--create-dirs",
                ]
            )
        )
        self.assertTrue(cfg_out["configured"])

        chk = json.loads(self._run(["check"]))
        self.assertTrue(chk["ok"])
        self.assertEqual(chk["gpu"], "RTX 5070")

        up = json.loads(self._run(["upload", "demo"]))
        self.assertEqual(up["uploaded_count"], 1)
        self.assertEqual(up["files"][0]["sha256"], hashlib.sha256(b"STREAM_TEST_BYTES_12345").hexdigest())

        wd = json.loads(self._run(["words", "demo"]))
        self.assertEqual(wd["words_count"], 2)

        cs = json.loads(self._run(["contact-sheet", "demo"]))
        self.assertTrue(Path(cs["contact_sheet_local"]).is_file())

        spec_path = self.root / "spec.json"
        spec_path.write_text(json.dumps({"duration": 5.0, "scenes": []}), encoding="utf-8")
        cp = json.loads(self._run(["compile", "demo", "--spec", str(spec_path)]))
        self.assertEqual(cp["brand_kit"], "consultorio-elegancia")

        rn = json.loads(self._run(["render", "demo", "--quality", "draft"]))
        self.assertTrue(Path(rn["portao_local"]).is_file())
        self.assertTrue(Path(rn["final_local"]).is_file())
        self.assertEqual(Path(rn["final_local"]).read_bytes(), b"FAKE_MP4_DELIVERY_DATA")

        self._run(["tier", "demo", "--to", "WARM"])
        self._run(["purge-total", "demo", "--confirm-slug", "demo"])

        ins = json.loads(self._run(["ingest-url", "https://youtube.com/watch?v=demo", "--intent", "inspect"]))
        self.assertEqual(ins["platform"], "youtube")
        dl_out = self.root / "dl_ref.mp4"
        ret = json.loads(
            self._run(["ingest-url", "https://youtube.com/watch?v=demo", "--intent", "return", "--out", str(dl_out)])
        )
        self.assertEqual(Path(ret["local_file"]).read_bytes(), b"RETURN_URL_STREAM_BYTES_" * 64)
        self.assertEqual(ret["platform"], "youtube")

    def test_help_cli_invocation(self) -> None:
        res = subprocess.run([sys.executable, str(CLIENT_ROOT / "m8.py"), "--help"], capture_output=True, text=True, check=True)
        self.assertIn("wave-cut", res.stdout)
        self.assertIn("ingest-url", res.stdout)
        self.assertIn("purge-total", res.stdout)


if __name__ == "__main__":
    unittest.main()
