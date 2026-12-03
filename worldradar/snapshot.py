"""Back up or restore a WorldRadar SQLite edition into a new file."""
import argparse
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import mkstemp
from time import monotonic


def inspect(db, expected_mode):
    if db.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
        raise ValueError("SQLite integrity check failed")
    if db.execute("PRAGMA user_version").fetchone() != (1,):
        raise ValueError("unsupported WorldRadar edition schema")
    if db.execute("SELECT singleton,mode FROM metadata").fetchall() != [(1, expected_mode)]:
        raise ValueError("snapshot database does not match the expected fixture/live mode")
    return db.execute("SELECT COUNT(*) FROM editions").fetchone()[0]


def copy_new(source, destination, mode):
    """Use SQLite's backup API (including WAL), then expose only a complete copy."""
    source = Path(source)
    destination = Path(destination)
    for suffix in ("", "-wal", "-shm", "-journal"):
        if os.path.lexists(str(destination) + suffix):
            raise FileExistsError(f"destination or SQLite sidecar exists: {destination}")
    if not source.is_file():
        raise FileNotFoundError(f"source does not exist: {source}")
    fd, name = mkstemp(prefix=".worldradar-", suffix=".sqlite", dir=destination.parent)
    os.close(fd)
    temp = Path(name)
    deadline = monotonic() + 30

    def progress(*_):
        if monotonic() >= deadline:
            raise TimeoutError("SQLite backup exceeded 30 seconds")

    try:
        with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro",
                                     uri=True)) as original, closing(sqlite3.connect(temp)) as copy:
            original.backup(copy, pages=128, progress=progress)
            # Force the validated copy to be independently portable as one file.
            if copy.execute("PRAGMA journal_mode=DELETE").fetchone() != ("delete",):
                raise ValueError("could not close snapshot journal")
            count = inspect(copy, mode)
        with temp.open("rb") as handle:
            os.fsync(handle.fileno())
        # Unlike replace(), an atomic hard link fails closed if another process
        # created the destination after our initial checks.
        os.link(temp, destination)
        return count
    finally:
        for suffix in ("-wal", "-shm", "-journal", ""):
            Path(str(temp) + suffix).unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("backup", "restore"))
    parser.add_argument("--mode", required=True, choices=("fixture", "live"))
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    try:
        count = copy_new(args.source, args.destination, args.mode)
    except (ValueError, OSError, sqlite3.Error) as exc:
        print(json.dumps(dict(status="failed", command=args.command, error=str(exc))))
        return 1
    print(json.dumps(dict(status="ok", command=args.command, mode=args.mode, editions=count)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
