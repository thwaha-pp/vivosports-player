"""Optional refresh of two official YouTube slots through public metadata only."""
import json
import re
import urllib.request
from urllib.parse import urlencode
from xml.etree import ElementTree as ET

# Fixed publisher IDs restrict each slot to one publisher.
OFFICIAL = [
    ("201", "talkSPORT", "UCWw6scNyopJ0yjMu1SyOEyw", "talkSPORT"),
    ("202", "FIBA 3x3", "UC7LpyJP5fupiJu2CdzRQheg", "FIBA3x3 - The 3x3 Basketball Channel"),
]
ATOM = "{http://www.w3.org/2005/Atom}"
YT = "{http://www.youtube.com/xml/schemas/2015}"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def read_public(path):
    # Neither the host nor the path prefix comes from a feed entry.
    request = urllib.request.Request("https://www.youtube.com/" + path,
                                     headers={"User-Agent": "VivoSports-EmbedDirectory/1.0"})
    with urllib.request.build_opener(NoRedirect).open(request, timeout=8) as response:
        return response.read(1024 * 512)


def latest(publisher, author, fetch):
    raw = fetch("feeds/videos.xml?channel_id=" + publisher)
    if b"<!DOCTYPE" in raw.upper():
        raise ValueError("Unexpected document type")
    root = ET.fromstring(raw)
    # Feed-level IDs may omit "UC". Per-video IDs still have to match in full.
    if root.findtext(YT + "channelId") not in (publisher, publisher.removeprefix("UC")):
        return None
    for entry in root.findall(ATOM + "entry")[:5]:
        video = entry.findtext(YT + "videoId", "")
        if entry.findtext(YT + "channelId") != publisher or not re.fullmatch("[a-zA-Z0-9_-]{11}", video):
            continue
        try:
            query = urlencode({"url":"https://www.youtube.com/watch?v=" + video, "format":"json"})
            meta = json.loads(fetch("oembed?" + query))
            if (meta.get("author_name") == author and "/embed/" + video in meta.get("html", "")
                and meta.get("type") == "video"):
                return "https://www.youtube-nocookie.com/embed/" + video
        except (OSError, ValueError):
            continue
    return None


def enrich(data, fetch=read_public):
    taken = {r["id"] for r in data["channels"]}
    for number, title, publisher, author in OFFICIAL:
        if number in taken:
            continue
        try:
            url = latest(publisher, author, fetch)
        except (ET.ParseError, ValueError, OSError, AttributeError, TypeError):
            url = None
        if url:
            data["channels"].append({
                "id":number, "name":title + " · Latest video", "group":"Latest uploads",
                "sources":[{"label":title, "type":"youtube", "url":url}]
            })
            print("Verified embed metadata for", title)
        else:
            print("Optional slot unavailable for", title, "— core channels unchanged.")
