"""Small WR-03 storage vertical slice; not the production API or scheduler."""
import argparse
import json
import sqlite3
import sys
from contextlib import closing
from datetime import date
from pathlib import Path
from time import monotonic, sleep
from urllib.error import URLError
from xml.etree import ElementTree

from sources.video_discovery import URL, discover, recent
from sources.probe import read_live

FIXTURE = Path(__file__).resolve().parents[1] / "prototype" / "playlist.json"
BUDGET = 2700


def fixture():
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    return [dict(id=v["id"], title=v["title"], creator=v["creator"], url=v["url"],
                 duration_seconds=v["seconds"], category=v["category"],
                 reason=v["reason"], duration_evidence=v["url"]) for v in data["videos"]]


def select(candidates):
    videos = []
    ids = set()
    urls = set()
    seconds = 0
    for v in candidates:
        n = v.get("duration_seconds")
        if (not isinstance(n, int) or isinstance(n, bool) or n <= 0 or seconds + n > BUDGET
                or not v.get("duration_evidence") or not v.get("id") or not v.get("url")
                or v["id"] in ids or v["url"] in urls):
            continue
        videos.append(v)
        ids.add(v["id"])
        urls.add(v["url"])
        seconds += n
        if len(videos) == 10:
            break
    return videos, seconds


def open_db(path):
    db = sqlite3.connect(path, timeout=5, isolation_level=None)
    deadline = monotonic() + 5
    try:
        while True:
            try:
                if db.execute("PRAGMA journal_mode=WAL").fetchone()[0] != "wal":
                    raise ValueError("could not enable WAL")
                return db
            except sqlite3.OperationalError as exc:
                if exc.sqlite_errorcode not in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED) or monotonic() >= deadline:
                    raise
                sleep(0.025)
    except Exception:
        db.close()
        raise


def init(db, mode):
    db.execute("BEGIN IMMEDIATE")
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if version == 0:
        db.execute("CREATE TABLE metadata (singleton INTEGER PRIMARY KEY CHECK(singleton=1), mode TEXT NOT NULL)")
        db.execute("INSERT INTO metadata VALUES (1,?)", (mode,))
        db.execute("CREATE TABLE editions (day TEXT PRIMARY KEY, payload TEXT NOT NULL)")
        db.execute("PRAGMA user_version=1")
    elif version != 1:
        raise ValueError("unsupported database version")
    owner = db.execute("SELECT mode FROM metadata WHERE singleton=1").fetchone()
    if owner != (mode,):
        raise ValueError("fixture and live data require separate database files")
    db.commit()


def read(path, mode, day):
    if not Path(path).is_file():
        return None
    with closing(open_db(path)) as db:
        init(db, mode)
        row = db.execute("SELECT payload FROM editions WHERE day=?", (day.isoformat(),)).fetchone()
        return json.loads(row[0]) if row else None


def publish(path, mode, day, load):
    old = read(path, mode, day)
    if old is not None:
        return old
    candidates = load()
    chosen, seconds = select(candidates)
    result = dict(day=day.isoformat(), mode=mode, budget_seconds=BUDGET,
                  total_seconds=seconds, videos=chosen)
    with closing(open_db(path)) as db:
        init(db, mode)
        db.execute("BEGIN IMMEDIATE")
        db.execute("INSERT OR IGNORE INTO editions VALUES (?,?)",
                   (day.isoformat(), json.dumps(result, ensure_ascii=True)))
        saved = db.execute("SELECT payload FROM editions WHERE day=?", (day.isoformat(),)).fetchone()[0]
        db.commit()
        return json.loads(saved)


def live_jpl(day):
    status, body = read_live(URL)
    if status != 200:
        raise ValueError(f"JPL returned HTTP {status}; no edition published")
    videos, skipped = discover(body)
    if not videos and skipped:
        raise ValueError("No usable provider rows; no edition published")
    return sorted(recent(videos, day), key=lambda v: (v["published"], v["id"]), reverse=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["build", "show"])
    parser.add_argument("--day", type=date.fromisoformat, required=True)
    parser.add_argument("--mode", choices=["fixture", "live"], default="fixture")
    parser.add_argument("--db", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "show":
            value = read(args.db, args.mode, args.day)
            if value is None:
                print("No edition for that day.", file=sys.stderr)
                return 2
        else:
            loader = fixture if args.mode == "fixture" else lambda: live_jpl(args.day)
            value = publish(args.db, args.mode, args.day, loader)
    except (ValueError, OSError, URLError, sqlite3.Error, ElementTree.ParseError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(json.dumps(value, ensure_ascii=True, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
