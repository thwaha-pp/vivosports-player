"""Build the public VivoSports channel directory using only the Python stdlib."""

from __future__ import annotations

import http.client
import ipaddress
import json
import os
import re
import socket
import ssl
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parents[1]
MAX_BYTES = 1024 * 1024
HOST_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
LOCAL_SUFFIXES = {
    "localhost", "local", "localdomain", "lan", "internal", "intranet", "home",
    "example", "test", "invalid", "onion", "private", "arpa",
}
UTC_TIME = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}"
    r"(?::[0-9]{2}(?:\.[0-9]{1,3})?)?(?:Z|\+00:00)"
)


class CatalogError(Exception):
    """Only include fixed messages and field positions in errors."""


def check(condition, message):
    if not condition:
        raise CatalogError(message)


def public_host(host):
    """Reject IP literals, numeric address aliases and local DNS names offline."""
    labels = host.split(".")
    return (
        len(host) <= 253 and len(labels) >= 2
        and all(HOST_LABEL.fullmatch(part) for part in labels)
        and re.fullmatch(r"[a-z]{2,63}", labels[-1])
        and labels[-1] not in LOCAL_SUFFIXES
    )


def https_url(url, field, *, feed=False):
    error = f"{field} requires a public HTTPS hostname and a path without credentials or fragments"
    check(isinstance(url, str) and len(url) <= 4096 and url.isascii(), error)
    check(all(33 <= ord(c) <= 126 for c in url) and "\\" not in url and "#" not in url, error)
    try:
        parts = urlsplit(url)
    except ValueError:
        raise CatalogError(error) from None
    # Validate the complete authority. This also rejects userinfo and port overrides.
    check(parts.scheme == "https" and public_host(parts.netloc.lower()), error)
    check(parts.path.startswith("/") and parts.path != "/", error)
    if not feed:
        check("?" not in url, f"{field} cannot contain a query string")
        check(re.fullmatch(r"(?:[A-Za-z0-9._~!$'()*+,/@:-]|%20)+", parts.path)
              and not any(p in (".", "..") for p in parts.path.split("/")),
              f"{field} requires a plain public path")
    return parts


def unique_object(pairs):
    obj = dict(pairs)
    check(len(obj) == len(pairs), "Repeated JSON field")
    return obj


def decode(raw):
    check(len(raw) <= MAX_BYTES, "Catalog exceeds 1 MiB")
    try:
        return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_object)
    except (ValueError, RecursionError):
        raise CatalogError("Expected valid UTF-8 JSON") from None


def fields(obj, required, where, optional=()):
    check(isinstance(obj, dict), f"{where} must be an object")
    check(required <= obj.keys(), f"{where} requires {', '.join(sorted(required))}")
    check(obj.keys() <= required.union(optional), f"{where} contains an unexpected field")


def label(value, field):
    check(isinstance(value, str) and 1 <= len(value) <= 128
          and value.isprintable() and value == value.strip()
          and "<" not in value and ">" not in value,
          f"{field} must be plain text (1–128 characters)")
    return value


def timestamp(value, field):
    if isinstance(value, str) and UTC_TIME.fullmatch(value):
        try:
            return datetime.fromisoformat(value)
        except ValueError:
            pass
    raise CatalogError(f"{field} requires a UTC timestamp such as 2030-01-01T12:00:00Z")


def source_entry(source, where):
    fields(source, {"type", "label", "url"}, where)
    kind = source["type"]
    check(kind in ("dash", "hls", "youtube"), f"{where}.type must be dash, hls or youtube")
    label(source["label"], f"{where}.label")
    parts = https_url(source["url"], f"{where}.url")
    if kind == "youtube":
        check(parts.netloc == "www.youtube-nocookie.com"
              and re.fullmatch(r"/embed/[A-Za-z0-9_-]{11}", parts.path),
              f"{where}.url requires a youtube-nocookie.com embed with an 11-character ID")
    return {key: source[key] for key in ("label", "type", "url")}


def build(catalog, now):
    fields(catalog, {"channels"}, "Catalog")
    rows = catalog["channels"]
    check(isinstance(rows, list) and rows, "channels must be a nonempty list")
    channels, ids = [], set()
    for index, channel in enumerate(rows):
        where = f"channels[{index}]"
        fields(channel, {"id", "name", "group", "sources"}, where, ("starts", "ends"))
        channel_id = channel["id"]
        check(isinstance(channel_id, str) and re.fullmatch(r"[0-9]{1,32}", channel_id),
              f"{where}.id must be a string of 1–32 digits")
        check(channel_id not in ids, f"{where}.id duplicates an earlier channel")
        ids.add(channel_id)
        row = {"id": channel_id, "name": label(channel["name"], f"{where}.name"),
               "group": label(channel["group"], f"{where}.group")}
        times = {}
        for field in ("starts", "ends"):
            if field in channel:
                times[field] = timestamp(channel[field], f"{where}.{field}")
                row[field] = channel[field]
        start, end = times.get("starts"), times.get("ends")
        check(not (start and end and start >= end), f"{where}.ends must follow starts")
        status = "live"
        if start and now < start:
            status = "upcoming"
        elif end and now >= end:
            status = "ended"
        sources = channel["sources"]
        check(isinstance(sources, list) and sources, f"{where}.sources must be a nonempty list")
        # Validate even hidden sources so a future event cannot break a scheduled build.
        checked = [source_entry(s, f"{where}.sources[{j}]") for j, s in enumerate(sources)]
        row["status"] = status
        row["sources"] = checked if status == "live" else []
        channels.append(row)
    return {"channels": channels}


class FeedConnection(http.client.HTTPSConnection):
    """Connect directly to a checked address, verifying TLS against the approved host."""

    def connect(self):
        addresses = socket.getaddrinfo(self.host, 443, type=socket.SOCK_STREAM)
        check(addresses, "Catalog host did not resolve")
        for _, _, _, _, address in addresses:
            ip = ipaddress.ip_address(address[0])
            check(ip.is_global and not ip.is_multicast and not ip.is_reserved,
                  "Catalog host must resolve only to public addresses")
        context = ssl.create_default_context()
        for family, kind, protocol, _, address in addresses:
            sock = socket.socket(family, kind, protocol)
            try:
                sock.settimeout(self.timeout)
                sock.connect(address)
            except OSError:
                sock.close()
                continue
            try:
                self.sock = context.wrap_socket(sock, server_hostname=self.host)
            except Exception:
                sock.close()
                raise
            return
        raise CatalogError("Could not connect to catalog host")


def get_input(root, env):
    url = env.get("VIVO_CATALOG_URL", "")
    host = env.get("VIVO_CATALOG_HOST", "").lower()
    if not url and not host:
        with (root / "channels.json").open("rb") as file:
            return decode(file.read(MAX_BYTES + 1))
    check(url and host, "Set both VIVO_CATALOG_URL and VIVO_CATALOG_HOST")
    parts = https_url(url, "VIVO_CATALOG_URL", feed=True)
    check(parts.hostname == host, "Catalog origin does not match VIVO_CATALOG_HOST")
    conn = FeedConnection(host, timeout=12)
    try:
        target = parts.path + ("?" + parts.query if parts.query else "")
        conn.request("GET", target, headers={"Accept": "application/json"})
        response = conn.getresponse()
        check(response.status == 200, "Catalog request failed (HTTP 200 required, redirects disabled)")
        data = response.read(MAX_BYTES + 1)
        check(response.length in (None, 0) or len(data) > MAX_BYTES, "Incomplete catalog response")
        return decode(data)
    finally:
        conn.close()


def publish(root, env, now):
    data = get_input(root, env)
    if env.get("VIVO_OFFICIAL") == "1" and not env.get("VIVO_CATALOG_URL"):
        from sports import enrich
        from linear import refresh
        build(data, now)
        refresh(data)
        enrich(data)
    output = build(data, now)
    payload = (json.dumps(output, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    dest = root / "public" / "data" / "channels.json"
    changed = write_if_needed(dest, payload)
    playlist = root / "public" / "vivosports.m3u"
    return write_if_needed(playlist, make_playlist(output)) or changed


def make_playlist(output):
    """Export only eligible direct media. Keep embeds in their official player."""
    lines = ["#EXTM3U"]
    seen = set()
    for row in output["channels"]:
        if row["status"] != "live" or row["group"] == "Player tests":
            continue
        group = row["group"].replace('"', "'")
        for src in row["sources"]:
            if src["type"] not in ("dash", "hls") or src["url"] in seen:
                continue
            seen.add(src["url"])
            title = row["name"] + " · " + src["label"]
            lines.append(f'#EXTINF:-1 group-title="{group}",{title}')
            lines.append(src["url"])
    return ("\n".join(lines) + "\n").encode("utf-8")


def write_if_needed(dest, payload):
    if dest.is_file() and dest.read_bytes() == payload:
        return False
    dest.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as file:
            temp = Path(file.name)
            file.write(payload)
        temp.chmod(0o644)
        os.replace(temp, dest)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
    return True


def main():
    try:
        changed = publish(ROOT, os.environ, datetime.now(UTC))
    except CatalogError as exc:
        print(f"Catalog rejected. {exc}", file=sys.stderr)
        return 1
    except (OSError, http.client.HTTPException, ValueError, OverflowError):
        # Network and OS exceptions may contain private URLs. Never print their text.
        print("Catalog update failed. Check file permissions, network and TLS.", file=sys.stderr)
        return 1
    print("Channel directory updated." if changed else "Channel directory unchanged.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
