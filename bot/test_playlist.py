import unittest
from datetime import datetime, UTC
from update import build, make_playlist


class PlaylistTests(unittest.TestCase):
    def test_only_available_unique_media(self):
        dash = dict(label="Test", type="dash", url="https://media.example.org/video.mpd")
        hls = dict(label="Backup", type="hls", url="https://media.example.org/video.m3u8")
        embed = dict(label="TV", type="youtube", url="https://www.youtube-nocookie.com/embed/abc12345678")
        row = {"id":"1", "name":"Event", "group":'A "group"', "sources":[dash, hls, embed]}
        rows = [row, {**row,"id":"2"}, {**row,"id":"3","ends":"2020-01-01T00:00Z",
                "sources":[{**hls,"url":"https://media.example.org/closed.m3u8"}]}]
        result = make_playlist(build({"channels":rows},datetime(2026,1,1,tzinfo=UTC))).decode()
        self.assertTrue(result.startswith("#EXTM3U\n"))
        self.assertEqual(result.count("#EXTINF:"), 2)
        self.assertIn("group-title=\"A 'group'\"",result)
        self.assertNotIn("youtube",result)
        self.assertNotIn("closed",result)

    def test_empty_playlist(self):
        self.assertEqual(make_playlist({"channels":[]}), b"#EXTM3U\n")
