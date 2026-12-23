import unittest
from linear import INDEX, candidates, live, refresh
from update import make_playlist


BASE = "https://d3qs3d2rkhfqrt.cloudfront.net/out/v1/"
URL = BASE + "a" * 32 + "/index.m3u8"
NEW = BASE + "b" * 32 + "/index.m3u8"
INFO = '#EXTINF:-1 tvg-id="DDSports.in@SD",DD Sports\n'
MASTER = "#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=1000\nsub.m3u8\n"
MEDIA = "#EXTM3U\n#EXT-X-MEDIA-SEQUENCE:12\n#EXTINF:5,\na.ts\n"


class LinearTests(unittest.TestCase):
    def setUp(self):
        self.source = {"type": "hls", "url": URL, "label": "TV"}
        self.data = {"channels": [{"id": "501", "sources": [self.source]}]}

    def test_rotation(self):
        docs = {INDEX: INFO + NEW, NEW: MASTER, NEW.replace("index", "sub"): MEDIA}
        refresh(self.data, docs.__getitem__)
        self.assertEqual(self.source["url"], NEW)

    def test_no_injected_sources(self):
        for url in [URL + "?x=1", URL + "#fragment", URL.replace(".net", ".net.attacker.com"),
                    URL.replace("/out", "/../out"), URL.replace("https", "http"), "#EXTVLCOPT:x\n" + URL]:
            self.assertEqual(candidates(INFO + url), {})
        self.assertFalse(candidates(INFO.replace("DDSports", "Other") + URL))

    def test_unavailable_keeps_configured_source(self):
        def fail(url):
            if url == INDEX:
                return INFO + NEW
            raise TimeoutError()
        refresh(self.data, fail)
        self.assertEqual(self.source["url"], URL)

    def test_non_live_and_encrypted_excluded(self):
        for suffix in ["#EXT-X-ENDLIST", "#EXT-X-KEY:METHOD=AES-128", "#EXT-X-SESSION-KEY:"]:
            self.assertFalse(live(URL, lambda u: MASTER if u == URL else MEDIA + suffix))
        self.assertFalse(live(URL, lambda u: MASTER + "#EXT-X-SESSION-KEY:"))

    def test_no_cross_host_subrequest(self):
        def first(url):
            self.assertEqual(url, URL)
            return MASTER.replace("sub.m3u8", "https://other.example.org/sub.m3u8")
        self.assertFalse(live(URL, first))

    def test_manual_override(self):
        self.source["url"] = "https://example.org/live.m3u8"
        refresh(self.data, {INDEX: INFO + NEW}.__getitem__)
        self.assertEqual(self.source["url"], "https://example.org/live.m3u8")

    def test_demo_excluded(self):
        self.data["channels"][0].update(name="Test", group="Player tests", status="live")
        self.assertEqual(make_playlist(self.data), b"#EXTM3U\n")
