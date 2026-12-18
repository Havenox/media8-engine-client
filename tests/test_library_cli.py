import io
import json
import os
import tempfile
import threading
import unittest
import zipfile
from contextlib import redirect_stdout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

import m8


class TestLibraryCli(unittest.TestCase):
    def invoke(self, argv, reply):
        with (
            patch.object(m8, "_load_env"),
            patch.object(m8, "_http_json", side_effect=reply) as http,
            redirect_stdout(io.StringIO()) as out,
        ):
            rc = m8.main(argv)
        return rc, json.loads(out.getvalue()), http.call_args_list

    def test_assets_list_get_and_promote(self):
        rc, payload, calls = self.invoke(
            ["assets", "list", "--type", "character_25d", "--tag", "popcine", "--q", "ciclope", "--all-versions"],
            [{"assets": [{"ref": "ciclope-professor@1.0.0"}], "count": 1}],
        )
        self.assertEqual(rc, 0)
        self.assertEqual(payload["count"], 1)
        self.assertEqual(
            calls[0].args,
            ("GET", "/v1/library/assets?type=character_25d&tag=popcine&q=ciclope&latest_only=false"),
        )

        rc, payload, calls = self.invoke(["assets", "get", "ciclope-professor@1.0.0"], [{"id": "ciclope-professor"}])
        self.assertEqual(rc, 0)
        self.assertEqual(calls[0].args, ("GET", "/v1/library/assets/ciclope-professor/1.0.0"))

        rc, payload, calls = self.invoke(["assets", "get", "ciclope-professor"], [{"id": "ciclope-professor"}])
        self.assertEqual(rc, 0)
        self.assertEqual(calls[0].args, ("GET", "/v1/library/assets/ciclope-professor"))

        rc, payload, calls = self.invoke(
            [
                "assets",
                "promote",
                "--from-project",
                "popcine-v2",
                "--id",
                "ciclope-professor",
                "--version",
                "1.0.0",
                "--type",
                "character_25d",
                "--name",
                "Ciclope Professor",
                "--entrypoint",
                "character.svg",
                "--tags",
                "popcine,ciclope",
                "--capabilities",
                "lip_sync,pointing",
                "--file",
                "hf/assets/ciclope.svg=character.svg",
                "--file",
                "hf/assets/rig.json=rig.json",
            ],
            [{"ref": "ciclope-professor@1.0.0"}],
        )
        self.assertEqual(rc, 0)
        self.assertEqual(payload["ref"], "ciclope-professor@1.0.0")
        self.assertEqual(calls[0].args[0], "POST")
        self.assertEqual(calls[0].args[1], "/v1/library/assets/publish")
        body = calls[0].args[2]
        self.assertEqual(body["mode"], "promote")
        self.assertEqual(body["project_id"], "popcine-v2")
        self.assertEqual(body["metadata"]["tags"], ["popcine", "ciclope"])
        self.assertEqual(
            body["files_map"],
            [
                {"source_rel": "hf/assets/ciclope.svg", "target_rel": "character.svg"},
                {"source_rel": "hf/assets/rig.json", "target_rel": "rig.json"},
            ],
        )

    def test_assets_publish_dir_and_download_http(self):
        captured: dict[str, object] = {}

        class Engine(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                length = int(self.headers.get("Content-Length", 0))
                captured["path"] = self.path
                captured["ctype"] = self.headers.get("Content-Type", "")
                captured["api_key"] = self.headers.get("X-API-Key", "")
                captured["raw"] = self.rfile.read(length)
                raw = json.dumps({"ref": "prop-demo@1.0.0"}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self):
                captured["get_path"] = self.path
                raw = b"<svg/>"
                self.send_response(200)
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

        with tempfile.TemporaryDirectory() as tmp, ThreadingHTTPServer(("127.0.0.1", 0), Engine) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                pkg = Path(tmp) / "pkg"
                pkg.mkdir()
                (pkg / "character.svg").write_text("<svg/>", encoding="utf-8")
                (pkg / "rig.json").write_text('{"mode":"svg_transform"}', encoding="utf-8")

                env = {"M8_ENGINE_URL": f"http://127.0.0.1:{server.server_port}", "M8_API_KEY": "secret-123"}
                with patch.dict(os.environ, env), patch.object(m8, "_load_env"), redirect_stdout(io.StringIO()) as out:
                    rc = m8.main(
                        [
                            "assets",
                            "publish",
                            "--id",
                            "prop-demo",
                            "--version",
                            "1.0.0",
                            "--type",
                            "character_25d",
                            "--name",
                            "Prop Demo",
                            "--entrypoint",
                            "character.svg",
                            "--dir",
                            str(pkg),
                        ]
                    )
                self.assertEqual(rc, 0)
                self.assertEqual(json.loads(out.getvalue())["ref"], "prop-demo@1.0.0")
                self.assertEqual(captured["path"], "/v1/library/assets/publish")
                self.assertEqual(captured["api_key"], "secret-123")
                raw_body = captured["raw"]
                assert isinstance(raw_body, bytes)
                self.assertIn(b'name="manifest_json"', raw_body)
                self.assertIn(b'"prop-demo"', raw_body)
                self.assertIn(b'name="archive"', raw_body)
                # Confirm the embedded archive bytes form a valid zip containing rig.json & character.svg
                zstart = raw_body.index(b"PK\x03\x04")
                zend = raw_body.rindex(b"\r\n--")
                with zipfile.ZipFile(io.BytesIO(raw_body[zstart:zend])) as zf:
                    self.assertEqual(sorted(zf.namelist()), ["character.svg", "rig.json"])

                dest = Path(tmp) / "out" / "character.svg"
                with patch.dict(os.environ, env), patch.object(m8, "_load_env"), redirect_stdout(io.StringIO()) as out:
                    rc2 = m8.main(["assets", "download", "prop-demo@1.0.0", "character.svg", "--out", str(dest)])
                self.assertEqual(rc2, 0)
                self.assertEqual(captured["get_path"], "/v1/library/assets/prop-demo/1.0.0/files/character.svg")
                self.assertEqual(dest.read_bytes(), b"<svg/>")
                self.assertEqual(json.loads(out.getvalue())["size_bytes"], 6)
            finally:
                server.shutdown()
                thread.join()

    def test_overlay_profiles_voice_envelope_and_compile_flags(self):
        rc, _, calls = self.invoke(
            ["overlays", "list", "--alias", "popcine_ciclope", "--brand-kit", "popcine@1.1.0"],
            [{"overlay_profiles": [], "count": 0}],
        )
        self.assertEqual(rc, 0)
        self.assertEqual(
            calls[0].args,
            ("GET", "/v1/library/overlay-profiles?alias=popcine_ciclope&brand_kit=popcine%401.1.0"),
        )

        rc, _, calls = self.invoke(["overlay-profiles", "get", "popcine_ciclope"], [{"id": "popcine-ciclope"}])
        self.assertEqual(rc, 0)
        self.assertEqual(calls[0].args, ("GET", "/v1/library/overlay-profiles/popcine_ciclope"))

        rc, _, calls = self.invoke(
            ["overlay-profiles", "resolve", "popcine_ciclope", "banner-topo", "--brand-kit", "popcine@1.1.0"],
            [{"resolved_refs": ["popcine-ciclope@1.0.0"]}],
        )
        self.assertEqual(rc, 0)
        self.assertEqual(
            calls[0].args,
            (
                "POST",
                "/v1/library/overlay-profiles/resolve",
                {"overlay_profiles": ["popcine_ciclope", "banner-topo"], "brand_kit": "popcine@1.1.0"},
            ),
        )

        rc, _, calls = self.invoke(
            ["overlay-profiles", "publish", "--from-json", '{"id":"p1","version":"1.0.0","name":"P1"}'],
            [{"id": "p1", "version": "1.0.0"}],
        )
        self.assertEqual(rc, 0)
        self.assertEqual(
            calls[0].args,
            ("POST", "/v1/library/overlay-profiles", {"id": "p1", "version": "1.0.0", "name": "P1"}),
        )

        rc, _, calls = self.invoke(
            ["voice-envelope", "demo", "--narration-source", "inbox/voz.flac", "--fps", "24", "--refresh"],
            [{"rms": [0.1, 0.8]}],
        )
        self.assertEqual(rc, 0)
        self.assertEqual(
            calls[0].args,
            ("GET", "/v1/projects/demo/voice-envelope?fps=24.0&narration_source=inbox%2Fvoz.flac&refresh=true"),
        )

        with tempfile.TemporaryDirectory() as tmp:
            spec_path = Path(tmp) / "spec.json"
            spec_path.write_text(json.dumps({"duration": 4.0, "overlay_profiles": ["base-ov"], "scenes": []}), encoding="utf-8")
            rc, _, calls = self.invoke(
                [
                    "compile",
                    "demo",
                    "--spec",
                    str(spec_path),
                    "--overlay-profile",
                    "base-ov",
                    "--overlay-profile",
                    "popcine_ciclope",
                    "--brand-kit",
                    "popcine@1.1.0",
                    "--edit-preset",
                    "2-5d-isometric-vector-animation@1.0.0",
                    "--refresh-profiles",
                ],
                [{"project_id": "demo", "revision": 1}],
            )
        self.assertEqual(rc, 0)
        sent = calls[0].args[2]
        self.assertEqual(sent["spec"]["overlay_profiles"], ["base-ov", "popcine_ciclope"])
        self.assertEqual(sent["spec"]["brand_kit"], "popcine@1.1.0")
        self.assertEqual(sent["spec"]["edit_preset"], "2-5d-isometric-vector-animation@1.0.0")
        self.assertTrue(sent["spec"]["refresh_profiles"])
