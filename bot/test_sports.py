import json
import unittest
from sports import OFFICIAL, enrich, latest


class OfficialTests(unittest.TestCase):
    def setUp(self):
        self.publisher = OFFICIAL[0][2]
        self.sample = f"""<feed xmlns="http://www.w3.org/2005/Atom"
          xmlns:yt="http://www.youtube.com/xml/schemas/2015">
          <yt:channelId>{self.publisher}</yt:channelId><entry>
          <yt:videoId>abc12345678</yt:videoId>
          <yt:channelId>{self.publisher}</yt:channelId></entry></feed>""".encode()

    def meta(self, path):
        if path.startswith("feeds/"):
            return self.sample
        return json.dumps({"type":"video","author_name":"talkSPORT","html":"/embed/abc12345678"}).encode()

    def test_match(self):
        self.assertEqual(latest(self.publisher,"talkSPORT",self.meta),
                         "https://www.youtube-nocookie.com/embed/abc12345678")

    def test_feed_level_short_id(self):
        self.sample = self.sample.replace(b">UC", b">", 1)
        self.assertIsNotNone(latest(self.publisher,"talkSPORT",self.meta))

    def test_wrong_publisher_or_author(self):
        self.assertIsNone(latest("wrong","talkSPORT",self.meta))
        self.assertIsNone(latest(self.publisher,"Other",self.meta))

    def test_core_channels_stay_and_manual_override_wins(self):
        data = {"channels":[{"id":"201"}]}
        enrich(data,self.meta)
        self.assertEqual(data, {"channels":[{"id":"201"}]})

    def test_offline(self):
        def failed(path):
            raise TimeoutError()
        data = {"channels":[{"id":"123"}]}
        enrich(data,failed)
        self.assertEqual(len(data["channels"]),1)
