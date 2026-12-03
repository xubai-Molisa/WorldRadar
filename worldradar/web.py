"""Local read-only bridge from SQLite to the Android prototype."""
import argparse
from contextlib import closing
from datetime import date, datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import sqlite3
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

ROOT = Path(__file__).resolve().parents[1] / "prototype"
ASSETS = {"/" + name: name for name in
          ("index.html", "app.mjs", "edition.mjs", "style.css", "manifest.webmanifest",
           "sw.js", "playlist.json", "radar.svg")}
ASSETS["/"] = "index.html"


def edition_for_web(db_path, mode, day):
    # Read only: serving can neither migrate a database nor create an edition.
    if not db_path.is_file():
        return None
    with closing(sqlite3.connect(db_path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        owner = db.execute("SELECT mode FROM metadata WHERE singleton=1").fetchone()
        if owner != (mode,):
            raise ValueError("wrong database mode")
        row = db.execute("SELECT payload FROM editions WHERE day=?", (day.isoformat(),)).fetchone()
    if not row:
        return None
    item = json.loads(row[0])
    return dict(edition=f"{mode}:{day.isoformat()}", mode=mode, day=day.isoformat(),
                videos=[dict(id=v["id"], title=v["title"], creator=v["creator"], url=v["url"],
                             seconds=v["duration_seconds"], category=v.get("category", "科学"),
                             reason=v.get("reason", "原发布方提供了可核实的时长。"))
                        for v in item["videos"]])


def utc_now():
    return datetime.now(timezone.utc)


def make_server(host, port, db_path, mode, day=None, *, zone=None, clock=utc_now):
    if day is None and zone is None:
        zone = ZoneInfo("Asia/Shanghai")
    class Handler(BaseHTTPRequestHandler):
        def respond(self, status, content_type, body):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def json_result(self, status, data):
            self.respond(status, "application/json; charset=utf-8",
                         json.dumps(data, ensure_ascii=False).encode("utf-8"))

        def do_GET(self):
            path = urlsplit(self.path).path
            if path == "/api/v1/today":
                try:
                    target_day = day if day is not None else clock().astimezone(zone).date()
                    edition = edition_for_web(db_path, mode, target_day)
                except (OSError, sqlite3.Error, ValueError, TypeError, KeyError):
                    self.json_result(503, {"error": "edition_unavailable"})
                    return
                if edition is None:
                    self.json_result(404, {"error": "edition_not_built"})
                    return
                self.json_result(200, edition)
                return
            name = ASSETS.get(path)
            if name:
                file = ROOT / name
                content_type = ("text/javascript" if file.suffix in (".mjs", ".js")
                                else (mimetypes.guess_type(name)[0] or "application/octet-stream"))
                self.respond(200, content_type, file.read_bytes())
            else:
                self.json_result(404, {"error": "not_found"})

        do_HEAD = do_GET

    return ThreadingHTTPServer((host, port), Handler)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--day", type=date.fromisoformat, help="pin a day for testing")
    parser.add_argument("--timezone", default="Asia/Shanghai")
    parser.add_argument("--mode", choices=("fixture", "live"), default="fixture")
    args = parser.parse_args()
    try:
        zone = ZoneInfo(args.timezone) if args.day is None else None
    except (ValueError, ZoneInfoNotFoundError):
        parser.error("unknown IANA timezone or missing timezone data")
    with make_server(args.host, args.port, args.db, args.mode, args.day, zone=zone) as server:
        print(f"Serving locally at http://{args.host}:{server.server_port}/?edition=db", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
