import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch

import m8


class TestAsyncCLI(unittest.TestCase):
    def invoke(self, arguments, reply):
        with (patch.object(m8, "_load_env"), patch.object(m8.time, "sleep"),
              patch.object(m8, "_http_json", side_effect=reply) as http,
              redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err):
            rc = m8.main(arguments)
        return rc, out.getvalue(), err.getvalue(), http.call_args_list

    def test_all_heavy_commands_submit_and_poll(self):
        with tempfile.TemporaryDirectory() as temp:
            edl = Path(temp) / "cuts.json"
            edl.write_text("{}")
            for command in [
                ["transcribe", "demo"], ["wave-cut", "demo", "--edl", str(edl)],
                ["slice-broll", "demo", "--source", "inbox/test.mp4", "--start", "0", "--duration", "1", "--out", "b"],
                ["cutout", "demo", "--start", "0", "--duration", "1", "--out", "b"],
                ["rea-analyze", "demo", "--ref", "inbox/references/vid.mp4"],
                ["visual-qa", "demo", "--capture"], ["render", "demo", "--no-download"],
                ["qa", "demo", "--no-download"],
                *[["ingest-url", "https://example.invalid/v", "--project", "demo", "--intent", intent]
                  for intent in ("rea_analyze", "save_inbox", "save_reference", "save_asset")],
            ]:
                with self.subTest(command=command):
                    result = {"status": "mask_review_required"} if command[0] == "cutout" else {}
                    rc, out, err, calls = self.invoke(command, [
                        {"job_id": "j123"}, {"status": "running", "stage": "media"},
                        {"status": "completed", "result": result},
                    ])
                    self.assertEqual(rc, 0, err)
                    payload = json.loads(out)
                    if command[0] == "transcribe":
                        self.assertEqual(payload["segments_count"], 0)
                    else:
                        self.assertEqual(payload, result)
                    query = parse_qs(urlsplit(calls[0].args[1]).query)
                    self.assertEqual(query["async_job"], ["true"])
                    self.assertRegex(query["request_id"][0], r"^[a-f0-9]{32}$")
                    self.assertEqual(calls[1].args, ("GET", "/v1/jobs/j123"))
                    self.assertIn("Job j123 aceito", err)
                    self.assertIn("running", err)

    def test_lost_ticket_retries_with_same_request_id_and_batch(self):
        for flags in (["--no-wait"], ["--async"], ["--batch", "batch"]):
            with self.subTest(flags=flags):
                rc, out, err, calls = self.invoke(
                    ["transcribe", "demo", "--request-id", "stable", *flags],
                    [TimeoutError(), {"engine_version": "1.8.0"}, {"job_id": "once"}],
                )
                self.assertEqual(rc, 0, err)
                self.assertEqual(json.loads(out), {"job_id": "once"})
                self.assertEqual(calls[0], calls[2])
                self.assertEqual(calls[1].args, ("GET", "/health"))
                self.assertIn("request_id=stable", calls[0].args[1])
                self.assertEqual("batch_id=batch" in calls[0].args[1], flags[0] == "--batch")
                self.assertEqual(len(calls), 3)

    def test_job_conflicts_and_keyboard_interrupt(self):
        rc, out, err, calls = self.invoke(["render", "demo"], [
            {"job_id": "approved"}, {"status": "failed", "result": {
                "status_code": 409, "code": "approval_stale", "studio_url": "http://localhost:3010/#project/demo",
            }},
        ])
        self.assertEqual(rc, 1)
        self.assertEqual(json.loads(out)["code"], "approval_stale")
        rc, out, err, calls = self.invoke(["render", "demo"], [{"job_id": "active"}, KeyboardInterrupt()])
        self.assertEqual(rc, 130)
        self.assertEqual(out, "")
        self.assertIn("python m8.py job active", err)
        self.assertIn("python m8.py cancel active", err)
        self.assertEqual([call.args[0] for call in calls], ["POST", "GET"])

    def test_catalog_and_synchronous_inspect(self):
        result = {"degraded": True, "unavailable_tiers": ["COLD"], "projects": [
            {"project_id": "demo", "sizes_partial": True, "unreadable_entries": 2},
        ]}
        for flags, query in (([], "tier=all&include_sizes=false"), (["--tier", "hot", "--sizes"],
                                                                       "tier=hot&include_sizes=true")):
            rc, out, err, calls = self.invoke(["projects", *flags], [result])
            self.assertEqual(rc, 0)
            self.assertEqual(calls[0].args, ("GET", "/v1/projects?" + query))
            self.assertEqual(json.loads(out), result)
            self.assertIn("COLD", err)
            self.assertIn("2 entradas", err)
        rc, out, err, calls = self.invoke(["ingest-url", "https://example.invalid/v", "--intent", "inspect"],
                                          [{"title": "video"}])
        self.assertEqual(rc, 0)
        self.assertEqual(calls[0].args[:2], ("POST", "/v1/ingest-url"))
        self.assertEqual(len(calls), 1)

    def test_return_still_streams_and_bypasses_json_submission(self):
        with patch.object(m8, "download_one", return_value={"ok": True}) as download:
            rc, out, err, calls = self.invoke(["ingest-url", "https://example.invalid/v", "--intent", "return",
                                               "--out", "out.mp4"], [])
        self.assertEqual(rc, 0, err)
        self.assertFalse(calls)
        self.assertEqual(download.call_args.args[2]["intent"], "return")
