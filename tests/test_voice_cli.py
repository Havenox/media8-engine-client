import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import m8


class TestVoiceCLI(unittest.TestCase):
    def invoke(self, argv, reply):
        with (
            patch.object(m8, "_load_env"),
            patch.object(m8.time, "sleep"),
            patch.object(m8, "_http_json", side_effect=reply) as http,
            redirect_stdout(io.StringIO()) as out,
            redirect_stderr(io.StringIO()) as err,
        ):
            rc = m8.main(argv)
        return rc, out.getvalue(), err.getvalue(), http.call_args_list

    def test_voice_heavy_commands_support_plano017_idempotency_and_ctrl_c(self):
        heavy_cases = [
            ["voice", "models", "download", "omnivoice"],
            ["voice", "profiles", "clone", "prof-1", "--project", "demo", "--rel", "inbox/clip.wav"],
            ["voice", "generate", "--project", "demo", "--brand-kit", "ether2050", "--text", "Olá Ether"],
            ["voice", "effects", "apply", "--project", "demo", "--rel", "inbox/clip.wav", "--preset-id", "fx-1"],
            ["voice", "stories", "export", "st-1", "--project", "demo", "--format", "wav"],
            ["voice", "dub", "create", "--project", "demo", "--rel", "inbox/clip.mp4", "--target-lang", "en"],
            ["voice", "dub", "translate", "dub-1", "--language", "en"],
            ["voice", "dub", "export", "dub-1", "--project", "demo", "--format", "mp4"],
        ]
        for cmd in heavy_cases:
            with self.subTest(cmd=cmd):
                rc, out, err, calls = self.invoke(
                    cmd,
                    [{"job_id": "jv-1"}, {"status": "completed", "result": {"ok": True}}],
                )
                self.assertEqual(rc, 0, err)
                self.assertEqual(json.loads(out), {"ok": True})
                q = parse_qs(urlsplit(calls[0].args[1]).query)
                self.assertEqual(q["async_job"], ["true"])
                self.assertRegex(q["request_id"][0], r"^[a-f0-9]{32}$")

        # KeyboardInterrupt during poll keeps remote job alive and returns 130
        rc_int, out_int, err_int, _ = self.invoke(
            ["voice", "generate", "--project", "demo", "--text", "Interrompido"],
            [{"job_id": "jv-ctrlc"}, KeyboardInterrupt()],
        )
        self.assertEqual(rc_int, 130)
        self.assertEqual(out_int, "")
        self.assertIn("python m8.py job jv-ctrlc", err_int)

    def test_voice_sync_commands_and_check_seven_satellites(self):
        rc, out, err, calls = self.invoke(
            ["voice", "captures", "rewrite", "--profile", "Narrador", "--text", "Oi"],
            [{"text": "Saudações.", "model_size": "0.6B"}],
        )
        self.assertEqual(rc, 0, err)
        self.assertEqual(json.loads(out)["text"], "Saudações.")
        self.assertEqual(calls[0].args[1], "/v1/voice/personality/rewrite")

        sats = {
            name: {"reachable": True}
            for name in ("bgremover", "whisperx", "rea_video", "hf_studio", "hf_renderer", "downloader", "voicebox")
        }
        with patch.dict("os.environ", {"M8_AUTO_UPDATE": "off"}):
            rc_chk, out_chk, _, _ = self.invoke(
                ["check"],
                [{"status": "ok", "engine_version": "1.12.0", "min_client_version": "1.0.0"}, sats, {"busy": False}],
            )
        self.assertEqual(rc_chk, 0)
        payload = json.loads(out_chk)
        self.assertTrue(payload["ok"])
        self.assertTrue(payload["satellites_ok"])
        self.assertEqual(len(payload["satellites"]), 7)
        self.assertTrue(payload["satellites"]["voicebox"])
