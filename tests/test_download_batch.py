from __future__ import annotations

from argparse import Namespace
from email.message import Message
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest import TestCase, mock
from urllib.error import HTTPError

from download_batch import download_one, read_items, run_batch
import m8


class DownloadBatchTests(TestCase):
    def opts(self, folder, urls=()):
        return Namespace(urls=urls, urls_file=None, out=folder, template="{index:02d}-{slug}.mp4",
                         prefix="ep", pad=2, resume=True, concurrency=2, resolution="720p", mode="light")

    def test_parallel_completion_keeps_episode_order_and_resumes(self):
        with TemporaryDirectory() as tmp:
            args = self.opts(Path(tmp), ["https://example.org/one", "https://example.org/two"])
            barrier = Barrier(2, timeout=3)

            def download(_endpoint, _headers, body, dest, **kwargs):
                self.assertEqual((body["max_resolution"], body["normalize_mode"]), ("720p", "light"))
                barrier.wait()
                dest.write_bytes(body["url"].encode())
                return {"size_bytes": dest.stat().st_size, "encoder_used": "copy", "remux_only": True}

            with mock.patch("download_batch.shutil.which", return_value="ffprobe"), \
                 mock.patch("download_batch.valid_video", side_effect=lambda path, _: path.exists()), \
                 mock.patch("download_batch.download_one", side_effect=download) as worker:
                first = run_batch(args, "https://engine.example.org/", {})
                second = run_batch(args, "https://engine.example.org/", {})
            self.assertEqual(worker.call_count, 2)
            self.assertEqual(first["remux_only"], 2)
            self.assertEqual([row["filename"] for row in first["episodes"]], ["01-one.mp4", "02-two.mp4"])
            self.assertEqual(second["skipped"], 2)

    def test_invalid_download_does_not_replace_existing_or_leave_part(self):
        class Response(BytesIO):
            headers = {"Content-Length": "3"}

        with TemporaryDirectory() as tmp:
            dest = Path(tmp) / "ep01.mp4"
            dest.write_bytes(b"old")
            with mock.patch("download_batch.urllib.request.urlopen", return_value=Response(b"new")):
                with self.assertRaises(ValueError):
                    download_one("https://example.org/ingest", {}, {}, dest, validate=lambda _: False)
            self.assertEqual(dest.read_bytes(), b"old")
            self.assertEqual(list(Path(tmp).iterdir()), [dest])

    def test_429_waits_and_retries_same_item(self):
        with TemporaryDirectory() as tmp:
            args = self.opts(Path(tmp), ["https://www.instagram.com/reel/abc"])
            headers = Message()
            headers["Retry-After"] = "0"
            limited = HTTPError("https://engine.example.org", 429, "limited", headers, None)
            with mock.patch("download_batch.shutil.which", return_value="ffprobe"), \
                 mock.patch("download_batch.valid_video", return_value=False), \
                 mock.patch("download_batch.time.monotonic", side_effect=range(0, 200, 5)), \
                 mock.patch("download_batch.random.uniform", return_value=0), \
                 mock.patch("download_batch.download_one", side_effect=[limited, {"size_bytes": 10}]) as worker:
                report = run_batch(args, "https://engine.example.org", {})
            self.assertEqual(worker.call_count, 2)
            self.assertEqual(report["episodes"][0]["attempts"], 2)

    def test_cli_accepts_explicit_4k_and_safe_templates(self):
        parser = m8.build_parser()
        args = parser.parse_args(["download-batch", "--out", "episodes", "--resolution", "4k",
                                  "--mode", "edit", "https://example.org/test"])
        self.assertEqual((args.resolution, args.mode), ("4k", "edit"))
        args.template = "../{index:02d}.mp4"
        with self.assertRaises(ValueError):
            read_items(args)
