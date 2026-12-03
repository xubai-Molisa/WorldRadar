"""One local scheduled attempt to publish today's WorldRadar edition."""
import argparse
import json
import sqlite3
from datetime import datetime, time, timezone
from pathlib import Path
from urllib.error import URLError
from xml.etree import ElementTree
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sources.blender import discover_blender
from worldradar.edition import fixture, publish, read


def scheduled_time(value):
    try:
        return datetime.strptime(value, "%H:%M").time()
    except ValueError as exc:
        raise argparse.ArgumentTypeError("use HH:MM in 24-hour time") from exc


def run_once(path, mode, now, zone, not_before, load):
    """Use a single captured instant, even if fetching crosses local midnight."""
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("expected a timezone-aware clock")
    local = now.astimezone(zone)
    day = local.date()
    event = dict(day=day.isoformat(), timezone=zone.key, mode=mode,
                 checked_at_utc=now.astimezone(timezone.utc).isoformat())
    if local.time() < not_before:
        return dict(event, status="not_due"), 0
    try:
        existing = read(path, mode, day)
        if existing is None:
            edition = publish(path, mode, day, lambda: load(day))
            # Another concurrent process may have won the insert.
            status = "available"
        else:
            edition = existing
            status = "already_available"
    except (ValueError, OSError, URLError, sqlite3.Error, ElementTree.ParseError) as exc:
        return dict(event, status="failed", error_type=type(exc).__name__,
                    error=str(exc)), 1
    return dict(event, status=status, video_count=len(edition["videos"]),
                total_seconds=edition["total_seconds"]), 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--mode", choices=["fixture", "live"], required=True)
    parser.add_argument("--timezone", default="Asia/Shanghai")
    parser.add_argument("--not-before", type=scheduled_time, default=time(7, 30))
    args = parser.parse_args()
    try:
        zone = ZoneInfo(args.timezone)
    except (ValueError, ZoneInfoNotFoundError):
        parser.error("unknown IANA timezone or missing timezone data")
    load = (lambda day: fixture()) if args.mode == "fixture" else discover_blender
    event, code = run_once(args.db, args.mode, datetime.now(timezone.utc), zone,
                           args.not_before, load)
    print(json.dumps(event, ensure_ascii=True))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
