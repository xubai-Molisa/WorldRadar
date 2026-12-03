"""Bounded video discovery through the official Blender Foundation PeerTube channel."""
import json
import re
from datetime import timedelta

from sources.probe import iso, read_live

HOST = "video.blender.org"
CHANNEL = "blender_channel"
ENDPOINT = f"https://{HOST}/api/v1/video-channels/{CHANNEL}/videos?count=12&sort=-publishedAt"
UUID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
LIMIT = 12


def parse(body, day):
    payload = json.loads(body)
    rows = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(rows, list):
        raise ValueError("Blender API did not return a video list")
    accepted = {}
    usable = 0
    oldest = (day - timedelta(days=30)).isoformat()
    newest = day.isoformat()
    for row in rows[:LIMIT]:
        try:
            channel = row["channel"]
            title = " ".join(row["name"].split())
            uid = row["uuid"]
            seconds = row["duration"]
            when = iso(row["publishedAt"])
            original = f"https://{HOST}/videos/watch/{uid}"
            if (not UUID.fullmatch(uid) or row["url"] != original or not title
                    or type(seconds) is not int or seconds <= 0
                    or row["isLocal"] is not True or row["isLive"] is not False
                    or row["nsfw"] is not False or row["privacy"]["id"] != 1
                    or channel["host"] != HOST or channel["name"] != CHANNEL):
                continue
        except (KeyError, TypeError, ValueError, AttributeError, OverflowError):
            continue
        usable += 1
        if oldest <= when[:10] <= newest:
            accepted.setdefault(uid, dict(id=f"blender:{uid}", url=original, title=title,
                published=when, duration_seconds=seconds, duration_evidence=ENDPOINT,
                creator="Blender 官方频道", category="工程创意", reason="Blender 官方频道近期发布。"))
    if rows and not usable:
        raise ValueError("Blender API returned no verifiable records")
    return sorted(accepted.values(), key=lambda v: (v["published"], v["id"]), reverse=True)


def discover_blender(day, fetch=read_live):
    status, body = fetch(ENDPOINT)
    if status != 200:
        raise ValueError(f"Blender API returned HTTP {status}; no edition published")
    return parse(body, day)
