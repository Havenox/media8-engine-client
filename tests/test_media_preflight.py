import hashlib
import io
import json
import os
import tempfile
import threading
import unittest
from contextlib import redirect_stderr, redirect_stdout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

import m8


class TestMediaPreflight(unittest.TestCase):
    def test_upload_project_retry_sends_zero_body_and_preserves_conflict(self):
        data = b"original bytes"
        digest = hashlib.sha256(data).hexdigest()
        body_sizes = []
        preflights = []
        canonical = "inbox/camera.mp4"
        receipt = {"stored_path": canonical, "original_sha256": digest, "stored_sha256": digest,
                   "action": "transcode", "original_size": len(data), "stored_size": 4, "bytes_saved": len(data) - 4}

        class Engine(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                status = 200
                response = {}
                if self.path.endswith("/media/preflight"):
                    request = json.loads(body)
                    preflights.append(request)
                    if body_sizes and request["sha256"] != digest:
                        status = 409
                        response = {"detail": {"code": "destination_conflict", "stored_path": canonical}}
                    elif body_sizes:
                        response = {**receipt, "status": "reused", "reused": True}
                    else:
                        response = {"status": "upload_required"}
                if "/upload-raw?" in self.path:
                    body_sizes.append(len(body))
                    response = {**receipt, "reused": False}
                raw = json.dumps(response).encode()
                self.send_response(status)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

        with tempfile.TemporaryDirectory() as tmp, ThreadingHTTPServer(("127.0.0.1", 0), Engine) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                source = Path(tmp) / "camera.mp4"
                source.write_bytes(data)
                cli = ["upload-project", "scratch", tmp]
                with patch.dict(os.environ, {"M8_ENGINE_URL": f"http://127.0.0.1:{server.server_port}"}), \
                     patch.object(m8, "LARGE_UPLOAD_BYTES", len(data)), patch.object(m8, "ENV_FILE", Path(tmp) / ".env"), \
                     patch.object(m8, "_sha256_file", wraps=m8._sha256_file) as local_sha:
                    for reused in (False, True):
                        stdout, stderr = io.StringIO(), io.StringIO()
                        with redirect_stdout(stdout), redirect_stderr(stderr):
                            self.assertEqual(m8.main(cli), 0)
                        summary = json.loads(stdout.getvalue())
                        self.assertEqual(summary["uploaded_count"], int(not reused))
                        self.assertEqual(summary["reused_count"], int(reused))
                        self.assertEqual(summary["body_bytes_sent"], 0 if reused else len(data))
                        self.assertEqual(summary["files"][0]["stored_path"], canonical)
                        self.assertEqual(summary["files"][0]["action"], "transcode")
                        self.assertEqual(summary["bytes_saved"], 0 if reused else len(data) - 4)
                        self.assertEqual("LAN gigabit" in stderr.getvalue(), not reused)
                    self.assertEqual(local_sha.call_count, 2)
                    source.write_bytes(b"different")
                    stdout, stderr = io.StringIO(), io.StringIO()
                    with redirect_stdout(stdout), redirect_stderr(stderr):
                        self.assertEqual(m8.main(cli), 1)
                    self.assertEqual(stdout.getvalue(), "")
                    error = json.loads(stderr.getvalue())
                    self.assertEqual(error["status_code"], 409)
                    self.assertEqual(error["detail"]["code"], "destination_conflict")
            finally:
                server.shutdown()
                thread.join()

        self.assertEqual(body_sizes, [len(data)])
        self.assertEqual(preflights[0], {
            "role": "inbox", "target_rel": canonical, "size_bytes": len(data), "sha256": digest, "overwrite": False,
            "normalize": "auto", "ref_resolution": "720p",
        })
        self.assertEqual(preflights[0], preflights[1])

    def test_release_version_and_engine_minimum(self):
        version = json.loads((m8.REPO_ROOT / "version.json").read_text(encoding="utf-8"))
        self.assertEqual((version["version"], version["min_server_version"]), ("1.7.0", "1.12.0"))


    def test_raw_and_reference_resolution_options(self):
        parser = m8.build_parser()
        upload = parser.parse_args(["upload-project", "scratch", ".", "--raw", "--ref-resolution", "1080p"])
        self.assertEqual((upload.normalize, upload.ref_resolution), ("off", "1080p"))
        stdout = io.StringIO()
        receipt = {"stored_path": "inbox/references/reference.webm", "action": "bypass",
                   "original_size": 42, "stored_size": 42, "bytes_saved": 0}
        with redirect_stdout(stdout), patch.object(m8, "_http_json", side_effect=[{"job_id": "save-1"}, {"status": "completed", "result": receipt}]) as request:
            self.assertEqual(m8.main(["ingest-url", "https://example.com/video", "--intent", "save_reference",
                                      "--project", "scratch", "--raw", "--ref-resolution", "1080p"]), 0)
        body = request.call_args_list[0].args[2]
        self.assertEqual((body["normalize"], body["ref_resolution"]), ("off", "1080p"))
        self.assertEqual(json.loads(stdout.getvalue()), receipt)
