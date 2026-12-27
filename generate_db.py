"""Build a normalized SQLite database from the canonical JSON export."""

import argparse
import json
import os
import sqlite3
import tempfile
from pathlib import Path

from db_schema import create_schema
from musicdb_data import load_records


ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "final_database.json"
OUTPUT = ROOT / "database.sqlite"


def _release_signature(album):
    return (
        album["title"],
        album["type"],
        album["year"],
        album["songs"],
        album["length"],
        tuple(
            (track["title"], track["length"], track["plays"])
            for track in album["tracks"]
        ),
    )


def build_database(source_path=SOURCE, output_path=OUTPUT, *, overwrite=False):
    """Build a fresh SQLite file and replace the destination only after validation."""
    output_path = Path(output_path)
    if output_path.exists() and not overwrite:
        raise FileExistsError(
            f"{output_path} already exists; pass --force to replace this generated database."
        )

    records = load_records(source_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            prefix=f".{output_path.stem}-",
            suffix=".tmp",
            dir=output_path.parent,
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)

        connection = sqlite3.connect(temporary_path)
        try:
            create_schema(connection)
            with connection:
                for artist in records:
                    connection.execute(
                        """
                        INSERT INTO Artists
                            (id, name, about, listeners, subscribers, token, discography_token)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            artist["id"],
                            artist["name"],
                            artist.get("about"),
                            artist.get("listeners"),
                            artist.get("subscribers", 0),
                            artist["token"],
                            artist.get("discography_token"),
                        ),
                    )

                    for album in artist["albums"]:
                        existing = connection.execute(
                            "SELECT id FROM Albums WHERE token = ?", (album["token"],)
                        ).fetchone()
                        if existing:
                            album_id = existing[0]
                        else:
                            cursor = connection.execute(
                                """
                                INSERT INTO Albums
                                    (title, type, year, songs, length_seconds, token)
                                VALUES (?, ?, ?, ?, ?, ?)
                                """,
                                (
                                    album["title"],
                                    album["type"],
                                    album["year"],
                                    album["songs"],
                                    album["length"],
                                    album["token"],
                                ),
                            )
                            album_id = cursor.lastrowid

                            connection.executemany(
                                """
                                INSERT INTO Tracks
                                    (album_id, track_number, title, length_seconds, plays)
                                VALUES (?, ?, ?, ?, ?)
                                """,
                                (
                                    (
                                        album_id,
                                        track_number,
                                        track["title"],
                                        track["length"],
                                        track["plays"],
                                    )
                                    for track_number, track in enumerate(
                                        album["tracks"], start=1
                                    )
                                ),
                            )

                        connection.execute(
                            "INSERT INTO AlbumArtists (artist_id, album_id) VALUES (?, ?)",
                            (artist["id"], album_id),
                        )

            violations = connection.execute("PRAGMA foreign_key_check").fetchall()
            if violations:
                raise sqlite3.IntegrityError(
                    f"Foreign-key validation failed: {violations[:3]}"
                )

            counts = {
                table.lower(): connection.execute(
                    f"SELECT COUNT(*) FROM {table}"
                ).fetchone()[0]
                for table in ("Artists", "Albums", "Tracks", "AlbumArtists")
            }
        finally:
            connection.close()

        os.replace(temporary_path, output_path)
        temporary_path = None
        return counts
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=SOURCE, help="Canonical artist JSON.")
    parser.add_argument("--output", type=Path, default=OUTPUT, help="SQLite output file.")
    parser.add_argument(
        "--force",
        action="store_true",
        help="Replace an existing generated database after the new file validates.",
    )
    args = parser.parse_args()

    counts = build_database(args.source, args.output, overwrite=args.force)
    summary = ", ".join(f"{count:,} {table}" for table, count in counts.items())
    print(f"Built {args.output}: {summary}.")


if __name__ == "__main__":
    main()
