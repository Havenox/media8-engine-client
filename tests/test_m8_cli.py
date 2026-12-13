from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import m8


class TestM8Cli(unittest.TestCase):
    def test_profile_and_qa_commands_dispatch(self):
        cases=[
            (["edit-presets","base","--from-json",'{"id":"new"}'],"POST","/v1/library/edit-presets/base/derive"),
            (["ref-profiles","ref-1","--revision","2","--breakdown"],"GET","/v1/library/ref-profiles/ref-1/2/breakdown"),
            (["skills-read","demo@1.0.0"],"GET","/v1/library/skills/demo/1.0.0"),
            (["skills-list"],"GET","/v1/library/skills"),
            (["brand-kit-save","new","--from-json",'{"identity_tokens":{"font":"Arial"}}'],"POST","/v1/library/brand-kits"),
            (["brand-kit-evolve","new","--reason","Ajuste","--patch-json",'{"identity_tokens":{"font":"Arial"}}'],"PATCH","/v1/library/brand-kits/new"),
        ]
        with mock.patch.object(m8,"_http_json",return_value={}) as http, redirect_stdout(io.StringIO()):
            for cli,method,path in cases:
                with self.subTest(cli=cli):
                    self.assertEqual(m8.main(cli),0)
                    self.assertEqual(http.call_args.args[:2],(method,path))

    def test_seed_eight_pinned_snapshots_and_install(self):
        import base64, zipfile
        seed = m8.REPO_ROOT / "skill-packages/library-seed.json"
        entries=json.loads(seed.read_text(encoding="utf-8"))["packages"]
        expected={"apple-liquid-glass","animation-principles","motion-art-direction","beat-sync-editing","motion-broll","explainer-high-energy","animated-infographic","threejs-scene-motion"}
        self.assertEqual({e["id"] for e in entries},expected)
        with mock.patch.object(m8,"_http_json",return_value={"ok":True}) as http:
            with redirect_stdout(io.StringIO()):
                self.assertEqual(m8.main(["skills-seed","--manifest",str(seed)]),0)
            self.assertEqual(http.call_count,8)
            for call,entry in zip(http.call_args_list,entries):
                method,path,body=call.args
                self.assertEqual((method,path),("POST","/v1/admin/skills/install"))
                self.assertEqual(body["snapshot_sha256"],entry["snapshot_sha256"])
                with zipfile.ZipFile(io.BytesIO(base64.b64decode(body["archive"]))) as archive:
                    self.assertEqual(json.loads(archive.read("manifest.json"))["id"],entry["id"])

    def test_compile_omits_implicit_brand_and_default_is_admin_only(self):
        with tempfile.TemporaryDirectory() as temp, mock.patch.object(m8, "_http_json", return_value={}) as http:
            spec = Path(temp) / "spec.json"
            spec.write_text('{"edit_preset":"custom"}', encoding="utf-8")
            with mock.patch.dict(os.environ, {"M8_DEFAULT_BRAND_KIT":"legacy"}), mock.patch.object(m8, "ENV_FILE", Path(temp)/".env"):
                self.assertEqual(m8.main(["compile", "demo", "--spec", str(spec)]), 0)
                self.assertEqual(http.call_args.args[2]["spec"], {"edit_preset":"custom"})
                self.assertEqual(m8.main(["default-preset", "custom", "--reason", "Teste"]), 0)
                http.assert_called_with("PUT", "/v1/admin/default-edit-preset", {"default_edit_preset_id":"custom", "reason":"Teste"})

    def test_config_writes_projects_root_and_check_uses_env(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            env_path = root / ".env"
            proj_root = root / "MeusProjetos"

            with mock.patch.object(m8, "ENV_FILE", env_path):
                buf = io.StringIO()
                with redirect_stdout(buf):
                    rc = m8.main(
                        [
                            "config",
                            "--url",
                            "http://192.168.18.18:8780/",
                            "--projects-root",
                            str(proj_root),
                            "--create-dirs",
                        ]
                    )
                self.assertEqual(rc, 0)
                out = json.loads(buf.getvalue())
                self.assertEqual(out["M8_ENGINE_URL"], "http://192.168.18.18:8780")
                self.assertEqual(Path(out["M8_PROJECTS_ROOT"]), proj_root.resolve())
                self.assertTrue(out["configured"])
                self.assertEqual(out["M8_DEFAULT_BRAND_KIT"], "")
                self.assertTrue(proj_root.is_dir())

                saved = m8._read_env_dict()
                self.assertEqual(saved["M8_PROJECTS_ROOT"], str(proj_root.resolve()))
                self.assertEqual(saved.get("M8_DEFAULT_BRAND_KIT", ""), "")

    def test_scan_and_upload_project_discovers_folders_and_links(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proj = root / "Podcast Ep 12 - Corte 03!"
            (proj / "brutos").mkdir(parents=True)
            (proj / "brutos" / "camA.mp4").write_bytes(b"raw-video")
            (proj / "assets" / "logos").mkdir(parents=True)
            (proj / "assets" / "logos" / "logo.png").write_bytes(b"png")
            (proj / "referencias").mkdir(parents=True)
            (proj / "referencias" / "links.txt").write_text(
                "https://www.instagram.com/reel/ABC123/\n", encoding="utf-8"
            )
            (proj / "referencias" / "ref_local.mp4").write_bytes(b"ref-vid")

            env_path = root / ".env"
            env_path.write_text(
                f"M8_ENGINE_URL=http://192.168.18.18:8780\nM8_PROJECTS_ROOT={root}\n",
                encoding="utf-8",
            )

            with mock.patch.object(m8, "ENV_FILE", env_path), mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop("M8_PROJECTS_ROOT", None)
                os.environ.pop("M8_INPUT_DIR", None)
                buf = io.StringIO()
                with redirect_stdout(buf):
                    rc = m8.main(["scan"])
                self.assertEqual(rc, 0)
                scanned = json.loads(buf.getvalue())
                self.assertEqual(scanned["count"], 1)
                p = scanned["projects"][0]
                self.assertEqual(p["slug"], "podcast-ep-12-corte-03")
                self.assertEqual(p["brutos"], ["brutos/camA.mp4"])
                self.assertEqual(p["assets"], ["assets/logos/logo.png"])
                self.assertIn("https://www.instagram.com/reel/ABC123/", p["reference_urls"])
                self.assertIn("referencias/ref_local.mp4", p["reference_files"])

            uploaded_calls: list[tuple[str, str, str]] = []

            def fake_stream(pid: str, local_file: Path, *, target: str = "inbox", subdir: str = "",
                            overwrite: bool = False, preflight: bool = False, normalize: str = "auto", ref_resolution: str = "720p"):
                self.assertTrue(preflight)
                uploaded_calls.append((target, subdir, local_file.name))
                return {"saved_rel": f"{target}/{local_file.name}"}

            with (
                mock.patch.object(m8, "ENV_FILE", env_path),
                mock.patch.object(m8, "_http_json", return_value={"project_id": "ep12-c03"}) as http_mock,
                mock.patch.object(m8, "_stream_upload_raw", side_effect=fake_stream),
            ):
                buf = io.StringIO()
                with redirect_stdout(buf):
                    rc = m8.main(["upload-project", "ep12-c03", str(proj), "--overwrite"])
                self.assertEqual(rc, 0)
                http_mock.assert_called_once_with("POST", "/v1/projects/ep12-c03/init")
                up_out = json.loads(buf.getvalue())
                self.assertEqual(up_out["uploaded_count"], 4)
                self.assertIn(("inbox", "", "camA.mp4"), uploaded_calls)
                self.assertIn(("hf_assets", "logos", "logo.png"), uploaded_calls)
                self.assertIn(("references", "", "links.txt"), uploaded_calls)
                self.assertIn(("references", "", "ref_local.mp4"), uploaded_calls)
                self.assertEqual(up_out["reference_urls"], ["https://www.instagram.com/reel/ABC123/"])

    def test_brand_kit_evolve_feedback_async_batch_and_render_out_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            env_path = root / ".env"
            proj_root = root / "Projetos"
            (proj_root / "corte-x").mkdir(parents=True)
            env_path.write_text(
                f"M8_ENGINE_URL=http://192.168.18.18:8780\nM8_PROJECTS_ROOT={proj_root}\n",
                encoding="utf-8",
            )

            with (
                mock.patch.object(m8, "ENV_FILE", env_path),
                mock.patch.dict(os.environ, {}, clear=False),
                mock.patch.object(m8, "_http_json") as http_mock,
            ):
                os.environ.pop("M8_EXPORTS_ROOT", None)
                os.environ.pop("M8_OUTPUT_DIR", None)
                os.environ.pop("M8_PROJECTS_ROOT", None)
                http_mock.return_value = {"kit_id": "dr-x", "version": 2}
                buf = io.StringIO()
                with redirect_stdout(buf):
                    rc = m8.main(
                        [
                            "brand-kit-evolve",
                            "dr-x",
                            "--patch-json",
                            '{"caption":{"font_px":60}}',
                            "--reason",
                            "Legenda menor",
                            "--source-project",
                            "corte-x",
                        ]
                    )
                self.assertEqual(rc, 0)
                http_mock.assert_called_with(
                    "PATCH",
                    "/v1/library/brand-kits/dr-x",
                    {
                        "reason": "Legenda menor",
                        "source_project": "corte-x",
                        "rules": {"caption": {"font_px": 60}},
                    },
                )

                http_mock.reset_mock()
                http_mock.return_value = {"job_id": "j123", "status": "queued", "batch_id": "lote10"}
                buf = io.StringIO()
                with redirect_stdout(buf):
                    rc = m8.main(["render", "corte-x", "--async", "--batch", "lote10", "--request-id", "test-render"])
                self.assertEqual(rc, 0)
                http_mock.assert_called_with(
                    "POST",
                    "/v1/projects/corte-x/render?async_job=true&request_id=test-render&batch_id=lote10",
                    {
                        "quality": "delivery",
                        "fps": None,
                        "gpu": True,
                        "output_name": "final.mp4",
                        "soundtrack_path": None,
                        "run_qa": True,
                    },
                    timeout=15,
                )

                # Sync render without M8_EXPORTS_ROOT saves directly to <M8_PROJECTS_ROOT>/<slug>/prontos/
                http_mock.reset_mock()
                http_mock.side_effect = [
                    {"job_id": "rendered", "status": "queued"},
                    {"status": "completed", "result": {"qa": {"passou": True, "folha": "renders/portao.png"}}},
                ]
                dl_calls: list[tuple[str, str, Path]] = []

                def fake_dl(pid: str, remote_path: str, dest: Path) -> Path:
                    dl_calls.append((pid, remote_path, dest))
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(b"ok")
                    return dest

                with (
                    mock.patch.object(m8, "CACHE_DIR", root / ".cache"),
                    mock.patch.object(m8, "_download_file", side_effect=fake_dl),
                ):
                    buf = io.StringIO()
                    with redirect_stdout(buf):
                        rc = m8.main(["render", "corte-x"])
                    self.assertEqual(rc, 0)
                    out = json.loads(buf.getvalue())
                    expected_final = (proj_root / "corte-x" / "prontos" / "final.mp4").resolve()
                    self.assertEqual(Path(out["final_local"]), expected_final)
                    self.assertIn(("corte-x", "renders/final.mp4", expected_final), dl_calls)

    def test_batch_wait_polls_until_done(self) -> None:
        with mock.patch.object(
            m8,
            "_http_json",
            side_effect=[
                {"batch_id": "b1", "done": False, "completed": 1, "failed": 0},
                {"batch_id": "b1", "done": True, "completed": 3, "failed": 0},
            ],
        ):
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = m8.main(["batch-wait", "b1", "--interval", "0.01"])
            self.assertEqual(rc, 0)
            self.assertEqual(json.loads(buf.getvalue())["completed"], 3)


if __name__ == "__main__":
    unittest.main()
