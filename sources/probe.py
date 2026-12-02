"""Run: python -m sources.probe [--live]. Default is offline and never hits the network."""
import argparse
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

ROOT = Path(__file__).parent / "fixtures"
MAX_BYTES = 2_000_000
TED = "https://www.ted.com/talks/terry_moore_how_to_tie_your_shoes"
SOURCES = {
    "nasa": ("news", "https://www.nasa.gov/news-release/feed/", "nasa.xml"),
    "github": ("release", "https://api.github.com/repos/fastapi/fastapi/releases?per_page=5", "github.json"),
    "crossref": ("paper", "https://api.crossref.org/works?query.bibliographic=gravitational%20waves&filter=type%3Ajournal-article&rows=5", "crossref.json"),
    "ted": ("video", TED, "ted.html"),
}


def https(value, *domains):
    u = urlsplit(value)
    if u.scheme != "https" or u.hostname not in domains or u.username or u.password or u.port:
        raise ValueError("unexpected source URL")
    return value


def iso(value):
    instant = datetime.fromisoformat(value)
    if instant.utcoffset() is None:
        raise ValueError("timestamp missing offset")
    return instant.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def record(key, kind, uid, title, url, published, seconds=None):
    if not isinstance(title, str) or not title.strip() or not uid:
        raise ValueError("missing title or ID")
    return dict(source=key, kind=kind, id=f"{key}:{uid}", title=" ".join(title.split()),
                url=url, published=published, duration_seconds=seconds)


class VideoMetadata(HTMLParser):
    def __init__(self):
        super().__init__()
        self.reading = False
        self.parts = []
        self.videos = []

    def handle_starttag(self, tag, attrs):
        if tag == "script" and dict(attrs).get("type") == "application/ld+json":
            self.reading = True
            self.parts = []

    def handle_data(self, data):
        if self.reading:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag == "script" and self.reading:
            self.reading = False
            try:
                item = json.loads("".join(self.parts))
            except ValueError:
                return
            if isinstance(item, dict) and item.get("@type") == "VideoObject":
                self.videos.append(item)


def video_seconds(value):
    m = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", value)
    if not m:
        raise ValueError("unsupported video duration")
    h, m, s = (int(x or 0) for x in m.groups())
    total = h * 3600 + m * 60 + s
    if total <= 0:
        raise ValueError("missing video duration")
    return total


def candidates(key, body):
    if key == "nasa":
        # Publisher feed only. Refuse declarations rather than interpreting entities.
        xml = body.decode("utf-8-sig")
        lowered = xml.lower()
        if "<!doctype" in lowered or "<!entity" in lowered:
            raise ValueError("unsupported XML declaration")
        channel = ET.fromstring(xml).find("channel")
        if channel is None:
            raise ValueError("not an RSS channel")
        return channel.findall("item")[:5]
    if key == "ted":
        parser = VideoMetadata()
        parser.feed(body.decode("utf-8"))
        if not parser.videos:
            raise ValueError("no VideoObject")
        return parser.videos[:1]
    value = json.loads(body)
    rows = value["message"]["items"] if key == "crossref" else value
    if not isinstance(rows, list):
        raise ValueError("unexpected response shape")
    return rows[:5]


def normalize(key, kind, row):
    if key == "nasa":
        link = https(row.findtext("link"), "www.nasa.gov", "science.nasa.gov")
        time = iso(parsedate_to_datetime(row.findtext("pubDate")).isoformat())
        return record(key, kind, row.findtext("guid") or link, row.findtext("title"), link, time)
    if key == "github":
        if row["draft"] or row["prerelease"]:
            return None
        return record(key, kind, row["tag_name"], row.get("name") or row["tag_name"],
                      https(row["html_url"], "github.com"), iso(row["published_at"]))
    if key == "crossref":
        doi = row["DOI"].lower()
        if not re.fullmatch(r"10\.\d{4,9}/\S+", doi):
            raise ValueError("invalid DOI")
        values = row["published"]["date-parts"][0]
        if len(values) == 3:
            published = date(*values).isoformat()
        elif len(values) == 2:
            published = date(*values, 1).isoformat()[:7]
        elif len(values) == 1:
            published = date(values[0], 1, 1).isoformat()[:4]
        else:
            raise ValueError("invalid published date")
        return record(key, kind, doi, row["title"][0], "https://doi.org/" + quote(doi, safe="/"), published)
    value = row["uploadDate"]
    published = date.fromisoformat(value).isoformat() if len(value) == 10 else iso(value)
    return record(key, kind, TED.rsplit("/", 1)[-1], row["name"], TED, published, video_seconds(row["duration"]))


def read_live(url):
    request = Request(url, headers={"User-Agent": "WorldRadarSourceProbe/0.1"})
    with urlopen(request, timeout=8) as response:
        body = response.read(MAX_BYTES + 1)
        if len(body) > MAX_BYTES:
            raise ValueError("source response exceeds byte limit")
        return response.status, body


def run_source(key, live, fetch=read_live):
    kind, url, filename = SOURCES[key]
    result = dict(source=key, endpoint=url, mode="live" if live else "fixture",
                  status="unavailable", records=[], skipped=0)
    try:
        if live:
            http, body = fetch(url)
            result["http_status"] = http
            if http != 200:
                raise ValueError("unexpected HTTP status")
        else:
            body = (ROOT / filename).read_bytes()
        result["sha256"] = sha256(body).hexdigest()
        rows = candidates(key, body)
        for row in rows:
            try:
                item = normalize(key, kind, row)
                if item is None:
                    result["skipped"] += 1
                else:
                    result["records"].append(item)
            except (ValueError, TypeError, KeyError, IndexError, AttributeError, OverflowError):
                result["skipped"] += 1
        result["status"] = "ok" if result["records"] else ("invalid" if rows else "empty")
    except HTTPError as error:
        result.update(http_status=error.code, error=f"HTTP {error.code}")
    except (URLError, OSError, ValueError, TypeError, KeyError, ET.ParseError) as error:
        result["error"] = type(error).__name__
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--live", action="store_true", help="send one request to each of four fixed public sources")
    args = cli.parse_args()
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda key: run_source(key, args.live), SOURCES))
    json.dump(results, sys.stdout, ensure_ascii=True, indent=2)
    print()
    return 0 if all(row["status"] == "ok" for row in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
