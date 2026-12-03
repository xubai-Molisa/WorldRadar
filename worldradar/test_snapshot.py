import sqlite3
import unittest
from contextlib import closing
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from worldradar.edition import fixture, init, open_db, publish, read
from worldradar.snapshot import copy_new


class SnapshotTest(unittest.TestCase):
    def setUp(self):
        sandbox = TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        self.root = Path(sandbox.name)
        self.live = self.root / "active.sqlite"
        self.save = self.root / "saved.sqlite"
        self.restore = self.root / "restore.sqlite"
        self.day = date(2026, 12, 3)

    def test_back_up_committed_wal_and_restore_in_isolation(self):
        with closing(open_db(self.live)) as active:
            init(active, "fixture")
            expected = publish(self.live, "fixture", self.day, fixture)
            self.assertGreater(Path(str(self.live) + "-wal").stat().st_size, 0)
            self.assertEqual(copy_new(self.live, self.save, "fixture"), 1)
        self.live.unlink()
        self.assertEqual(copy_new(self.save, self.restore, "fixture"), 1)
        self.assertEqual(read(self.restore, "fixture", self.day), expected)
        self.assertEqual(expected["total_seconds"], 2620)

    def test_existing_destination_and_orphaned_sidecar_are_not_overwritten(self):
        publish(self.live, "fixture", self.day, fixture)
        for suffix in ("", "-wal"):
            existing = Path(str(self.save) + suffix)
            existing.write_bytes(b"keep")
            with self.assertRaises(FileExistsError):
                copy_new(self.live, self.save, "fixture")
            self.assertEqual(existing.read_bytes(), b"keep")
            existing.unlink()

    def test_reject_wrong_mode_and_corruption_without_output(self):
        publish(self.live, "fixture", self.day, fixture)
        with self.assertRaises(ValueError):
            copy_new(self.live, self.save, "live")
        self.live.write_bytes(b"not a database")
        with self.assertRaises(sqlite3.DatabaseError):
            copy_new(self.live, self.save, "fixture")
        self.assertFalse(self.save.exists())
        self.assertEqual(list(self.root.glob(".worldradar-*")), [])

    def test_missing_source_does_not_create_an_empty_database(self):
        with self.assertRaises(FileNotFoundError):
            copy_new(self.live, self.save, "live")
        self.assertEqual(list(self.root.iterdir()), [])
