"""Build the static browser's lightweight artist index and detail files."""

import json
from pathlib import Path

from .musicdb_data import load_records


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SOURCE = PROJECT_ROOT / "data" / "source" / "final_database.json"
DATA_DIR = PROJECT_ROOT / "docs" / "data"


def build_site_data(source_path=SOURCE, data_dir=DATA_DIR):
    """Write a compact name index and one detail document per artist."""
    records = load_records(source_path)
    data_dir = Path(data_dir)
    artists_dir = data_dir / "artists"
    artists_dir.mkdir(parents=True, exist_ok=True)

    index = []
    for artist in records:
        albums = artist["albums"]
        index.append(
            {
                "id": artist["id"],
                "name": artist["name"],
                "release_count": len(albums),
                "track_count": sum(len(album["tracks"]) for album in albums),
            }
        )

    index.sort(key=lambda artist: (artist["name"].casefold(), artist["id"]))
    with (data_dir / "artists.json").open(
        "w", encoding="utf-8", newline="\n"
    ) as index_file:
        json.dump(index, index_file, ensure_ascii=False, separators=(",", ":"))

    for artist in records:
        output_path = artists_dir / f"{artist['id']}.json"
        with output_path.open("w", encoding="utf-8", newline="\n") as artist_file:
            json.dump(artist, artist_file, ensure_ascii=False, separators=(",", ":"))

    return len(records)


def main():
    count = build_site_data()
    print(f"Generated the artist index and {count} artist profiles in {DATA_DIR}.")


if __name__ == "__main__":
    main()
