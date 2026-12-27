# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Inferred from the repository: people looking up an artist's releases and tracks, and developers evaluating the collection and its data pipeline.

## Product Purpose

MusicDB makes a locally collected artist catalog searchable and lets visitors inspect an artist's release history and track-level metadata. Success means a visitor can find an artist and move from the profile to its discography without needing an account or a streaming service.

## Positioning

The browser is the last step of a small data workflow: artist records are collected and stored as JSON, organized in a relational SQLite database, then exported as static JSON for a lightweight site. It presents catalog metadata; it does not play music.

## Operating Context

The site runs as a static web page served over HTTP, including GitHub Pages. A developer can rebuild the browser's data files from the canonical JSON export using Python's standard library. The collection scripts request public YouTube Music pages and depend on page structures that may change.

## Capabilities and Constraints

- Search artist profiles by name and open a shareable hash-based profile URL.
- Browse releases and expand a release to see track titles, durations, and recorded play counts.
- Show artist biographies and audience/subscriber counts when those fields exist in the saved snapshot.
- The current export contains 669 artist profiles, 38,098 artist-to-release associations, and 290,157 artist-to-track associations. Shared releases can appear under more than one artist.
- The collection is a snapshot. Counts can be missing or stale, and the site does not refresh them.
- The acquisition scripts rely on unofficial YouTube Music page data and browser automation; they are best-effort research tools, not a stable or endorsed API integration.
- No accounts, playback, server-side API, or live refresh are part of the current product.

## Evidence on Hand

- `final_database.json`: current complete artist export used to build the website's per-artist data.
- `database.sqlite`: generated relational SQLite artifact, rebuilt from the canonical JSON export.
- `crawlArtist.py`, `addRecords.py`, `extensions.py`, `merge_records.py`, `db_schema.py`, and `generate_db.py`: collection, merge, and database workflow.
- `data/artists.json` and `data/artists/`: generated files used by the static browser.

## Product Principles

- Keep collected source records distinct from generated delivery files.
- Preserve source-reported metadata and make missing or approximate values visible rather than inventing them.
- Make the data relationships inspectable; do not imply that catalog metadata is playable content.
