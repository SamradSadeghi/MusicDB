"""Focused tests for the canonical data and export pipeline."""

import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from scripts.build_site_data import build_site_data
from scripts.generate_db import build_database
from scripts.merge_records import merge_records
from scripts.musicdb_data import validate_records


def artist_record(artist_id, name, token="artist-1", albums=None):
    return {
        "id": artist_id,
        "name": name,
        "token": token,
        "albums": albums if albums is not None else [],
    }


def album_record(token="release-1"):
    return {
        "title": "Signal / Noise",
        "token": token,
        "type": 1,
        "year": 2024,
        "songs": 1,
        "length": 90,
        "tracks": [{"title": "Open Channel", "length": 90, "plays": 1200}],
    }


class DataValidationTests(unittest.TestCase):
    def test_rejects_duplicate_artist_ids(self):
        with self.assertRaisesRegex(ValueError, "Duplicate artist id"):
            validate_records(
                [
                    artist_record(1, "First", "artist-a"),
                    artist_record(1, "Second", "artist-b"),
                ]
            )

    def test_rejects_conflicting_shared_release_data(self):
        first = album_record()
        second = album_record()
        second["title"] = "Different title"
        with self.assertRaisesRegex(ValueError, "conflicting data"):
            validate_records(
                [
                    artist_record(1, "First", "artist-a", [first]),
                    artist_record(2, "Second", "artist-b", [second]),
                ]
            )


class ExportPipelineTests(unittest.TestCase):
    def test_shared_release_is_normalized_once_and_linked_to_both_artists(self):
        records = [
            artist_record(1, "First", "artist-a", [album_record()]),
            artist_record(2, "Second", "artist-b", [album_record()]),
        ]

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "artists.json"
            database = root / "database.sqlite"
            site_data = root / "data"
            source.write_text(json.dumps(records), encoding="utf-8")

            counts = build_database(source, database)
            self.assertEqual(
                counts, {"artists": 2, "albums": 1, "tracks": 1, "albumartists": 2}
            )

            with closing(sqlite3.connect(database)) as connection:
                self.assertEqual(
                    connection.execute("PRAGMA foreign_key_check").fetchall(), []
                )
                self.assertEqual(
                    connection.execute("SELECT COUNT(*) FROM AlbumArtists").fetchone()[0],
                    2,
                )

            self.assertEqual(build_site_data(source, site_data), 2)
            index = json.loads((site_data / "artists.json").read_text(encoding="utf-8"))
            self.assertEqual(index[0]["release_count"], 1)
            self.assertEqual(index[0]["track_count"], 1)

    def test_database_rebuild_requires_explicit_overwrite(self):
        records = [artist_record(1, "First")]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "artists.json"
            database = root / "database.sqlite"
            source.write_text(json.dumps(records), encoding="utf-8")
            database.write_bytes(b"existing file")

            with self.assertRaises(FileExistsError):
                build_database(source, database)

            build_database(source, database, overwrite=True)
            with closing(sqlite3.connect(database)) as connection:
                self.assertEqual(
                    connection.execute("SELECT COUNT(*) FROM Artists").fetchone()[0],
                    1,
                )

    def test_merge_assigns_ids_and_skips_existing_artist_tokens(self):
        existing = [artist_record(4, "Existing", "artist-existing")]
        staged = artist_record(
            None, "New artist", "artist-new", [album_record()]
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.json"
            staging = root / "records"
            output = root / "merged.json"
            staging.mkdir()
            source.write_text(json.dumps(existing), encoding="utf-8")
            (staging / "new.json").write_text(json.dumps(staged), encoding="utf-8")
            (staging / "duplicate.json").write_text(
                json.dumps(artist_record(None, "Existing", "artist-existing")),
                encoding="utf-8",
            )

            self.assertEqual(merge_records(source, staging, output), (1, 1))
            merged = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual([artist["id"] for artist in merged], [4, 5])
            self.assertEqual(merged[1]["track_count"], 1)


if __name__ == "__main__":
    unittest.main()
