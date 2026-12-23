"""Offline tests. Run from the repository root with python -m unittest discover -s bot."""

import io
import json
import os
import socket
import tempfile
import unittest
from contextlib import redirect_stderr
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import update


NOW = datetime(2030, 5, 1, 18, tzinfo=UTC)
FEED = {"VIVO_CATALOG_HOST": "catalog.example.com",
        "VIVO_CATALOG_URL": "https://catalog.example.com/channels.json?private=dummy"}
DEMO = "https://media.example.com/demo.mpd"
YOUTUBE = "https://www.youtube-nocookie.com/embed/abcDE123_-4"


def catalog(**changes):
    row = {"id": "123", "name": "Fixture", "group": "Demo", "sources": [
        {"type": "dash", "url": DEMO, "label": "Main"},
        {"type": "hls", "url": "https://media.example.com/demo.m3u8", "label": "Alternative"},
        {"type": "youtube", "url": YOUTUBE, "label": "Video"},
    ]}
    row.update(changes)
    return {"channels": [row]}


class ValidationTests(unittest.TestCase):
    def test_live_default(self):
        data = catalog()
        self.assertEqual(update.build(data, NOW)["channels"][0],
                         {**data["channels"][0], "status": "live"})

    def test_schedule_boundaries(self):
        data = catalog(starts="2030-05-01T18:00:00Z", ends="2030-05-01T19:00:00+00:00")
        for seconds, status in [(-1, "upcoming"), (0, "live"), (3599, "live"), (3600, "ended")]:
            with self.subTest(seconds=seconds):
                output = update.build(data, NOW + timedelta(seconds=seconds))
                self.assertEqual(output["channels"][0]["status"], status)
                self.assertEqual(len(output["channels"][0]["sources"]), 3 if status == "live" else 0)
                self.assertEqual(DEMO in json.dumps(output), status == "live")

    def test_invalid_schedules(self):
        for bad in [None, False, "2030-02-30T17:00Z", "2030-05-01T13:30", "2030-05-01T13:30+01:00"]:
            with self.subTest(value=bad), self.assertRaises(update.CatalogError):
                update.build(catalog(starts=bad), NOW)
        with self.assertRaises(update.CatalogError):
            update.build(catalog(starts="2030-05-01T13:30Z", ends="2030-05-01T13:30Z"), NOW)

    def test_strict_schema(self):
        duplicate = catalog()
        duplicate["channels"].append(catalog()["channels"][0])
        for bad in [duplicate, {}, [], {"channels": []}, {**catalog(), "secret": "hidden"},
                    catalog(id=123), catalog(id="123a"), catalog(id=""), catalog(id="１２３"),
                    catalog(group=None), catalog(name="<script>"), catalog(name="text\n"),
                    catalog(status="live"), catalog(sources=[]), catalog(sources=[None]),
                    catalog(sources=[{"type": "dash", "label": "Demo", "url": DEMO, "key": "test"}])]:
            with self.subTest(value=bad), self.assertRaises(update.CatalogError):
                update.build(bad, NOW)

    def test_rejected_urls_and_types_even_for_future_events(self):
        for url in ["http://media.example.com/test", DEMO + "?token=hidden", DEMO + "#fragment",
                    "https://user:pass@example.com/a", "https://127.0.0.1/a",
                    "https://[::1]/a", "https://localhost/a", "https://public.example.com:9443/a",
                    "https://server.local/a", "https://2130706433/a", "https://0177.0.0.1/a",
                    "https://0x7f.0x01/a", "https://[bad/a", "https://example.com/a%3fb",
                    "https://example.com/a\r\n", "https://example.com/../a", None]:
            with self.subTest(url=url), self.assertRaises(update.CatalogError):
                update.build(catalog(starts="2040-05-01T08:00Z", sources=[
                    {"type": "dash", "label": "Fixture", "url": url}]), NOW)
        for kind, url in [("iframe", DEMO), ("youtube", DEMO), ("youtube", YOUTUBE + "a"),
                          ("youtube", YOUTUBE.replace("www.", "www.fake."))]:
            with self.subTest(kind=kind, url=url), self.assertRaises(update.CatalogError):
                update.build(catalog(sources=[{"type": kind, "label": "Fixture", "url": url}]), NOW)

    def test_invalid_json(self):
        for data in [b'{"id":"123","id":"456"}', b"not json", b"\xff", b" " * (update.MAX_BYTES + 1)]:
            with self.assertRaises(update.CatalogError):
                update.decode(data)


class PublishTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.input = self.root / "channels.json"
        self.input.write_text(json.dumps(catalog()), encoding="utf-8")
        self.output = self.root / "public" / "data" / "channels.json"
        self.assertTrue(update.publish(self.root, {}, NOW))
        self.previous = self.output.read_bytes()

    def test_same_result_skips_write(self):
        with patch("update.os.replace") as replace:
            self.assertFalse(update.publish(self.root, {}, NOW + timedelta(minutes=2)))
            replace.assert_not_called()
        self.assertEqual(self.output.read_bytes(), self.previous)

    def test_bad_input_and_write_failure_preserve_previous_directory(self):
        self.input.write_text("{}", encoding="utf-8")
        with self.assertRaises(update.CatalogError):
            update.publish(self.root, {}, NOW)
        self.input.write_text(json.dumps(catalog(id="124")), encoding="utf-8")
        with patch("update.os.replace", side_effect=OSError), self.assertRaises(OSError):
            update.publish(self.root, {}, NOW)
        self.assertEqual(self.output.read_bytes(), self.previous)
        self.assertEqual(list(self.output.parent.iterdir()), [self.output])

    @patch("update.FeedConnection")
    def test_only_approved_origin(self, connection):
        for env in [{"VIVO_CATALOG_URL": FEED["VIVO_CATALOG_URL"]},
                    {"VIVO_CATALOG_HOST": FEED["VIVO_CATALOG_HOST"]},
                    {**FEED, "VIVO_CATALOG_HOST": "wrong.example.com"},
                    {**FEED, "VIVO_CATALOG_URL": "https://catalog.example.com.evil.com/channel.json"}]:
            with self.assertRaises(update.CatalogError):
                update.publish(self.root, env, NOW)
        connection.assert_not_called()

    @patch("update.socket.socket")
    @patch("update.socket.getaddrinfo")
    def test_rejects_private_feed_ips_before_connecting(self, resolve, network):
        resolve.return_value = [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, 443))
            for address in ("8.8.8.8", "192.168.1.22")
        ]
        with self.assertRaises(update.CatalogError):
            update.publish(self.root, FEED, NOW)
        network.assert_not_called()

    @patch("update.FeedConnection")
    def test_remote_success_does_not_publish_feed_url(self, connection):
        response = connection.return_value.getresponse.return_value
        response.status, response.length = 200, 0
        response.read.return_value = json.dumps(catalog(id="124")).encode()
        self.assertTrue(update.publish(self.root, FEED, NOW))
        self.assertEqual(json.loads(self.output.read_bytes())["channels"][0]["id"], "124")
        self.assertNotIn(b"dummy", self.output.read_bytes())
        connection.return_value.close.assert_called_once()

    @patch("update.FeedConnection")
    def test_redirect_truncation_or_bad_data_leave_output_alone(self, connection):
        response = connection.return_value.getresponse.return_value
        for status, length, body in [(302, 0, b""), (200, 5, json.dumps(catalog()).encode()),
                                     (200, 0, b"{}"), (503, 0, b"error")]:
            response.status, response.length, response.read.return_value = status, length, body
            with self.assertRaises(update.CatalogError):
                update.publish(self.root, FEED, NOW)
            self.assertEqual(self.output.read_bytes(), self.previous)

    @patch("update.FeedConnection")
    def test_errors_are_redacted(self, connection):
        connection.return_value.request.side_effect = TimeoutError(FEED["VIVO_CATALOG_URL"])
        errors = io.StringIO()
        with patch.object(update, "ROOT", self.root), patch.dict(os.environ, FEED), redirect_stderr(errors):
            self.assertEqual(update.main(), 1)
        self.assertNotIn("dummy", errors.getvalue())
        self.assertEqual(self.output.read_bytes(), self.previous)


if __name__ == "__main__":
    unittest.main()
