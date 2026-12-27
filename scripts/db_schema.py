"""SQLite schema for the MusicDB artist catalog."""

SCHEMA_VERSION = 1

SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS Artists (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    about TEXT,
    listeners INTEGER,
    subscribers INTEGER NOT NULL DEFAULT 0,
    token TEXT NOT NULL UNIQUE,
    discography_token TEXT
);

CREATE TABLE IF NOT EXISTS Albums (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    type INTEGER NOT NULL CHECK (type IN (0, 1)),
    year INTEGER NOT NULL,
    songs INTEGER NOT NULL CHECK (songs >= 0),
    length_seconds INTEGER NOT NULL CHECK (length_seconds >= 0),
    token TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS Tracks (
    id INTEGER PRIMARY KEY,
    album_id INTEGER NOT NULL REFERENCES Albums(id) ON DELETE CASCADE,
    track_number INTEGER NOT NULL CHECK (track_number > 0),
    title TEXT NOT NULL,
    length_seconds INTEGER NOT NULL CHECK (length_seconds >= 0),
    plays INTEGER NOT NULL CHECK (plays >= 0),
    UNIQUE (album_id, track_number)
);

CREATE TABLE IF NOT EXISTS AlbumArtists (
    artist_id INTEGER NOT NULL REFERENCES Artists(id) ON DELETE CASCADE,
    album_id INTEGER NOT NULL REFERENCES Albums(id) ON DELETE CASCADE,
    PRIMARY KEY (artist_id, album_id)
);

CREATE INDEX IF NOT EXISTS idx_albums_title ON Albums(title);
CREATE INDEX IF NOT EXISTS idx_albums_year ON Albums(year);
CREATE INDEX IF NOT EXISTS idx_tracks_album_id ON Tracks(album_id);
CREATE INDEX IF NOT EXISTS idx_album_artists_album_id ON AlbumArtists(album_id);

PRAGMA user_version = 1;
"""


def create_schema(connection):
    """Create the catalog tables and indexes on an open SQLite connection."""
    connection.executescript(SCHEMA)
