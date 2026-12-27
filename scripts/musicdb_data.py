"""Shared validation for MusicDB's canonical JSON export."""

import json
from pathlib import Path


def _require_integer(value, field, *, nullable=False):
    if nullable and value is None:
        return
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValueError(f"{field} must be an integer" + (" or null." if nullable else "."))
    if value < 0:
        raise ValueError(f"{field} cannot be negative.")


def validate_records(records):
    """Check the export's required shape and release identity constraints."""
    if not isinstance(records, list):
        raise ValueError("The source database must contain a list of artists.")

    artist_ids = set()
    artist_tokens = set()
    release_signatures = {}

    for artist_number, artist in enumerate(records, start=1):
        label = f"Artist record {artist_number}"
        if not isinstance(artist, dict):
            raise ValueError(f"{label} must be an object.")

        artist_id = artist.get("id")
        if not isinstance(artist_id, int) or isinstance(artist_id, bool) or artist_id < 1:
            raise ValueError(f"{label} must have a positive integer id.")
        if artist_id in artist_ids:
            raise ValueError(f"Duplicate artist id: {artist_id}")
        artist_ids.add(artist_id)

        name = artist.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"{label} must have a non-empty name.")

        token = artist.get("token")
        if not isinstance(token, str) or not token.strip():
            raise ValueError(f"{label} must have a non-empty artist token.")
        if token in artist_tokens:
            raise ValueError(f"Duplicate artist token: {token}")
        artist_tokens.add(token)

        albums = artist.get("albums")
        if not isinstance(albums, list):
            raise ValueError(f"Artist {artist_id} albums must be a list.")

        for album_number, album in enumerate(albums, start=1):
            album_label = f"Artist {artist_id} release {album_number}"
            if not isinstance(album, dict):
                raise ValueError(f"{album_label} must be an object.")
            if not isinstance(album.get("title"), str) or not album["title"].strip():
                raise ValueError(f"{album_label} must have a non-empty title.")

            release_token = album.get("token")
            if not isinstance(release_token, str) or not release_token.strip():
                raise ValueError(f"{album_label} must have a non-empty token.")

            release_type = album.get("type")
            if release_type not in (0, 1) or isinstance(release_type, bool):
                raise ValueError(f"{album_label} type must be 0 (single) or 1 (album/EP).")
            _require_integer(album.get("year"), f"{album_label} year")
            _require_integer(album.get("songs"), f"{album_label} songs")
            _require_integer(album.get("length"), f"{album_label} length")

            tracks = album.get("tracks")
            if not isinstance(tracks, list):
                raise ValueError(f"{album_label} tracks must be a list.")

            track_signature = []
            for track_number, track in enumerate(tracks, start=1):
                track_label = f"{album_label} track {track_number}"
                if not isinstance(track, dict):
                    raise ValueError(f"{track_label} must be an object.")
                if not isinstance(track.get("title"), str) or not track["title"].strip():
                    raise ValueError(f"{track_label} must have a non-empty title.")
                _require_integer(track.get("length"), f"{track_label} length")
                _require_integer(track.get("plays"), f"{track_label} plays")
                track_signature.append(
                    (track["title"], track["length"], track["plays"])
                )

            signature = (
                album["title"],
                release_type,
                album["year"],
                album["songs"],
                album["length"],
                tuple(track_signature),
            )
            previous = release_signatures.setdefault(release_token, signature)
            if previous != signature:
                raise ValueError(
                    f"Release token {release_token} has conflicting data across artists."
                )


def load_records(source_path):
    """Load and validate the UTF-8 JSON export."""
    source_path = Path(source_path)
    with source_path.open(encoding="utf-8") as source_file:
        records = json.load(source_file)
    validate_records(records)
    return records
