"""Merge staged artist JSON records into the canonical artist export."""

import argparse
import json
import os
import tempfile
from pathlib import Path

from .musicdb_data import load_records, validate_records


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SOURCE = PROJECT_ROOT / "data" / "source" / "final_database.json"
STAGING_DIR = PROJECT_ROOT / "data" / "staging" / "records_json"


def _canonical_artist(record, artist_id):
    albums = record.get("albums")
    if not isinstance(albums, list):
        raise ValueError(f"Staged artist {record.get('name', '<unknown>')} has no album list.")

    track_count = sum(len(album.get("tracks", [])) for album in albums)
    total_length = sum(
        track.get("length", 0)
        for album in albums
        for track in album.get("tracks", [])
    )
    return {
        "id": artist_id,
        "name": record.get("name"),
        "token": record.get("token"),
        "listeners": record.get("listeners"),
        "subscribers": record.get("subscribers", 0),
        "about": record.get("about"),
        "discography_token": record.get("discography_token"),
        "albums": albums,
        "album_count": len(albums),
        "track_count": track_count,
        "total_length_seconds": total_length,
        "total_length_minutes": total_length // 60,
    }


def merge_records(source_path=SOURCE, staging_dir=STAGING_DIR, output_path=SOURCE, *, overwrite=False):
    """Append staged artists not already present, preserving existing artist IDs."""
    output_path = Path(output_path)
    if output_path.exists() and not overwrite:
        raise FileExistsError(
            f"{output_path} already exists; pass --force to replace the canonical export."
        )

    records = load_records(source_path)
    staged_paths = sorted(Path(staging_dir).glob("*.json"))
    if not staged_paths:
        raise ValueError(f"No staged artist JSON files found in {staging_dir}.")

    existing_tokens = {artist["token"] for artist in records}
    next_id = max((artist["id"] for artist in records), default=0) + 1
    added = 0
    skipped = 0

    for staged_path in staged_paths:
        with staged_path.open(encoding="utf-8") as staged_file:
            staged = json.load(staged_file)
        if not isinstance(staged, dict):
            raise ValueError(f"{staged_path} must contain one artist object.")

        token = staged.get("token")
        if token in existing_tokens:
            skipped += 1
            continue

        artist = _canonical_artist(staged, next_id)
        records.append(artist)
        existing_tokens.add(token)
        next_id += 1
        added += 1

    validate_records(records)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            prefix=f".{output_path.name}-",
            suffix=".tmp",
            dir=output_path.parent,
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            json.dump(records, temporary_file, ensure_ascii=False, indent=2)
            temporary_file.write("\n")

        os.replace(temporary_path, output_path)
        temporary_path = None
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)

    return added, skipped


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=SOURCE, help="Current canonical export.")
    parser.add_argument("--staging", type=Path, default=STAGING_DIR, help="Crawled artist JSON files.")
    parser.add_argument("--output", type=Path, default=SOURCE, help="Merged canonical export.")
    parser.add_argument(
        "--force",
        action="store_true",
        help="Replace an existing output file after the merged records validate.",
    )
    args = parser.parse_args()

    added, skipped = merge_records(
        args.source,
        args.staging,
        args.output,
        overwrite=args.force,
    )
    print(f"Merged {added} new artists; skipped {skipped} existing artist tokens.")


if __name__ == "__main__":
    main()
