"""Refresh selected public HLS channels. Never mirror video or import playback credentials."""
import http.client
import re
from urllib.parse import urljoin, urlsplit

from update import CatalogError, FeedConnection, MAX_BYTES, check, https_url

INDEX = "https://iptv-org.github.io/iptv/categories/sports.m3u"
ORIGIN = "https://thwaha-pp.github.io"
# A listing must match both its TV identifier and the broadcaster's existing URL family.
CHANNELS = {
    "301": ("FIFAPlus.uk@English", re.compile(
        r"https://95cedebd\.wurl\.com/master/[a-f0-9]{40}/"
        r"Vml6aW9fRklGQVBsdXNFbmdsaXNoX0hMUw/playlist\.m3u8")),
    "302": ("beINSPORTSXTRAenEspanol.us@SD", re.compile(
        r"https://dc1644a9jazgj\.cloudfront\.net/beIN_Sports_Xtra_Espanol(?:_[0-9]+)?\.m3u8")),
    "303": ("FIFAPlusWomen.uk@English", re.compile(
        r"https://cffda8ff\.wurl\.com/master/[a-f0-9]{40}/"
        r"U2Ftc3VuZy1nYl9GSUZBUGx1c3dvbWVuX0hMUw/playlist\.m3u8")),
    "401": ("CricketGold.au@SD", re.compile(
        r"https://streams2\.sofast\.tv/ptnr-yupptv/title-cricketgold/v[0-9]+/master/"
        r"[a-f0-9]{40}/[a-f0-9-]{36}/manifest\.m3u8")),
    "501": ("DDSports.in@SD", re.compile(
        r"https://d3qs3d2rkhfqrt\.cloudfront\.net/out/v[0-9]+/[0-9a-f]{32}/index\.m3u8")),
}
ERRORS = (OSError, ValueError, http.client.HTTPException, CatalogError)


def read(url):
    parts = https_url(url, "playlist", feed=True)
    conn = FeedConnection(parts.hostname, timeout=8)
    try:
        headers = {"User-Agent": "VivoSports-Catalog/1.0"}
        if url != INDEX:
            headers["Origin"] = ORIGIN
        conn.request("GET", parts.path + ("?" + parts.query if parts.query else ""), headers=headers)
        response = conn.getresponse()
        check(response.status == 200, "Playlist unavailable")
        if url != INDEX:
            check(response.getheader("Access-Control-Allow-Origin") in ("*", ORIGIN), "CORS unavailable")
        data = response.read(MAX_BYTES + 1)
        check(len(data) <= MAX_BYTES and response.length in (0, None), "Invalid playlist size")
        return data.decode("utf-8-sig")
    finally:
        conn.close()


def candidates(index):
    lines = index.splitlines()
    result = {}
    for info, url in zip(lines, lines[1:]):
        if not info.startswith("#EXTINF:"):
            continue
        ids = re.findall(r'\btvg-id="([^"]+)"', info.partition(",")[0])
        for number, (identifier, pattern) in CHANNELS.items():
            if ids == [identifier] and pattern.fullmatch(url):
                result.setdefault(number, url)
    return result


def clear_playlist(body):
    return body.startswith("#EXTM3U") and not re.search(
        r"#EXT-X-(?:SESSION-)?KEY:", body, re.I)


def live(url, fetch):
    master = fetch(url)
    if not clear_playlist(master):
        return False
    variant = re.search(r"^#EXT-X-STREAM-INF:.*\n([^#\s]+)", master, re.M)
    if not variant:
        return False
    child = urljoin(url, variant[1])
    dest = urlsplit(child)
    if dest.scheme != "https" or dest.netloc != urlsplit(url).netloc:
        return False
    media = fetch(child)
    return (clear_playlist(media) and "#EXT-X-ENDLIST" not in media
            and "#EXT-X-MEDIA-SEQUENCE:" in media and "#EXTINF:" in media)


def refresh(data, fetch=read):
    try:
        found = candidates(fetch(INDEX))
    except ERRORS:
        print("Public sports index unavailable. Using configured channels.")
        found = {}
    for row in data["channels"]:
        number = row["id"]
        if number not in CHANNELS or len(row["sources"]) != 1:
            continue
        source = row["sources"][0]
        if source["type"] != "hls" or not CHANNELS[number][1].fullmatch(source["url"]):
            continue  # Manual provider overrides win.
        candidate = found.get(number, source["url"])
        try:
            if live(candidate, fetch):
                source["url"] = candidate
                print("Live HLS playlist verified for", number,
                      "(index)" if number in found else "(configured)")
                continue
        except ERRORS:
            pass
        print("Could not verify public HLS for", number, "using configured URL.")
