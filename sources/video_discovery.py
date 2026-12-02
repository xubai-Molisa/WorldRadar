"""Discover original JPL videos, not media downloads. Run with --live to query JPL."""
import argparse
import json
import re
from datetime import date, timedelta
from email.utils import parsedate_to_datetime
from hashlib import sha256
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

from sources.probe import MAX_BYTES, ROOT, iso, read_live

URL = "https://www.jpl.nasa.gov/feeds/podcasts/video/"
DURATION = "{http://www.itunes.com/dtds/podcast-1.0.dtd}duration"
MAX_SCAN = 20


def official_video_url(value):
    try:
        u = urlsplit(value)
        if (u.scheme == "https" and u.hostname == "www.jpl.nasa.gov"
                and u.port is None and u.username is None and u.password is None
                and re.fullmatch(r"/videos/[a-z0-9-]+/?", u.path)):
            return "https://www.jpl.nasa.gov" + u.path.rstrip("/") + "/"
    except ValueError:
        pass
    return None


def duration(value):
    if not value:
        raise ValueError("no publisher duration")
    if re.fullmatch(r"[0-9]{1,6}", value):
        total = int(value)
    elif re.fullmatch(r"(?:[0-9]{1,3}:)?[0-9]{1,3}:[0-5][0-9]", value):
        parts = list(map(int, value.split(":")))
        if len(parts) == 3 and parts[1] > 59:
            raise ValueError("invalid minutes")
        total = sum(n * 60**i for i, n in enumerate(reversed(parts)))
    else:
        raise ValueError("invalid duration")
    if total < 1:
        raise ValueError("duration must be positive")
    return total


def discover(body):
    xml = body.decode("utf-8-sig")
    if re.search(r"<!\s*(DOCTYPE|ENTITY)", xml, re.I):
        raise ValueError("unsupported XML declaration")
    channel = ET.fromstring(xml).find("channel")
    if channel is None:
        raise ValueError("missing RSS channel")
    videos = {}
    skipped = 0
    for entry in channel.findall("item")[:MAX_SCAN]:
        url = official_video_url(entry.findtext("link", ""))
        title = entry.findtext("title", "").strip()
        media = entry.find("enclosure")
        try:
            if not url or url in videos or not title or media is None:
                raise ValueError("invalid or duplicate video")
            if not media.get("type", "").lower().startswith("video/"):
                raise ValueError("not a video enclosure")
            seconds = duration(entry.findtext(DURATION))
            published = iso(parsedate_to_datetime(entry.findtext("pubDate")).isoformat())
        except (TypeError, ValueError, OverflowError):
            skipped += 1
            continue
        videos[url] = dict(id="jpl:" + url.split("/")[-2], title=title, url=url,
                           published=published, duration_seconds=seconds,
                           creator="NASA Jet Propulsion Laboratory",
                           duration_evidence=URL)
    return list(videos.values()), skipped


def match_links(publisher_links, videos):
    """Only exact links from the publisher are evidence; title overlap is not."""
    approved = {official_video_url(link) for link in publisher_links}
    return [v for v in videos if v["url"] in approved]


def recent(videos, as_of, days=180):
    return [v for v in videos
            if as_of - timedelta(days=days) <= date.fromisoformat(v["published"][:10]) <= as_of]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--live", action="store_true")
    mode.add_argument("--rss-file", type=Path, help="read a previously saved RSS response explicitly")
    parser.add_argument("--as-of", type=date.fromisoformat, help="report the subset from the previous 180 days")
    parser.add_argument("--reference-url", action="append", default=[],
                        help="compare an original video link already verified with its publisher; repeatable")
    args = parser.parse_args()
    result = dict(mode="live" if args.live else ("snapshot" if args.rss_file else "fixture"), source=URL, status="unavailable", videos=[])
    try:
        if args.live:
            status, body = read_live(URL)
            result["http_status"] = status
            if status != 200:
                raise ValueError("unexpected response status")
        else:
            path = args.rss_file if args.rss_file else ROOT / "jpl-video.xml"
            with path.open("rb") as stream:
                body = stream.read(MAX_BYTES + 1)
            if len(body) > MAX_BYTES:
                raise ValueError("source response exceeds byte limit")
        result["sha256"] = sha256(body).hexdigest()
        videos, skipped = discover(body)
        result.update(videos=videos, skipped=skipped, status="ok" if videos else "empty")
        if args.reference_url:
            result["exact_matches"] = match_links(args.reference_url, videos)
        if args.as_of:
            result["fresh_videos"] = recent(videos, args.as_of)
    except (OSError, URLError, ValueError, ET.ParseError) as exc:
        result["error"] = type(exc).__name__
    print(json.dumps(result, indent=2))
    return int(result["status"] == "unavailable")


if __name__ == "__main__":
    raise SystemExit(main())
