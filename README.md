# MusicDB

MusicDB collects artist and release metadata, normalizes it into SQLite, and publishes a static catalog for browsing artists, releases, and tracks. It is a metadata catalog, not a streaming service.

The current snapshot contains 669 artists, 38,098 artist-release listings, and 290,157 artist-track listings. Shared releases are stored once in SQLite and linked to each credited artist.

## Project layout

```text
data/source/       Canonical artist JSON
data/staging/      Local crawl inputs and staged records (ignored)
scripts/           Collection, validation, and export tools
tests/             Pipeline tests
docs/              Static site and generated browser data (GitHub Pages)
SQL/               SQLite schema and database snapshot
```

The root contains only the README, dependency list, and Git ignore rules. The old one-artist diagnostic crawler was removed; `scripts/add_records.py` is the supported collector.

## Data workflow

The collector is optional and depends on Python, Chrome, Selenium Wire, and Brotli:

```powershell
python -m pip install -r requirements.txt
python -m scripts.add_records
```

Enter an artist name or a pipe-separated list. To use a saved list, put it in `data/staging/artists.txt`. Review records in `data/staging/records_json/`, then update the canonical export and build the local database and site data:

```powershell
python -m scripts.merge_records --force
python -m scripts.generate_db --force
python -m scripts.build_site_data
```

The collector reads unofficial, changeable YouTube Music page data and is best-effort, not a stable API client. No live crawl is needed to build the checked-in site. Check the source site's terms and data redistribution rights before publishing collected records.

## Database

The database is `SQL/database.sqlite`. Its schema is defined in `SQL/db_schema.py`:

- `Artists`: artist profiles.
- `Albums`: unique releases.
- `Tracks`: ordered tracks for a release.
- `AlbumArtists`: many-to-many artist/release relationships.

The generator validates the input, checks foreign keys, and replaces an existing database only when `--force` is provided. Source release totals are preserved; individual track values are not used to rewrite them.

Example: count the listed tracks for each artist release.

```sql
SELECT Artists.name, Albums.title, COUNT(Tracks.id) AS track_count
FROM Artists
JOIN AlbumArtists ON AlbumArtists.artist_id = Artists.id
JOIN Albums ON Albums.id = AlbumArtists.album_id
LEFT JOIN Tracks ON Tracks.album_id = Albums.id
GROUP BY Artists.id, Albums.id
ORDER BY Artists.name, Albums.title;
```

## Website

Run locally from the repository root:

```powershell
python -m http.server 8000 --directory docs
```

Open <http://localhost:8000>. GitHub Pages can deploy directly from the repository's `main` branch and `/docs` folder. The generated `docs/data/` files are committed so the site needs no server-side API or build step.

## Tests

```powershell
python -m unittest discover -s tests -v
```

The tests cover input validation, shared-release normalization, merging staged records, database integrity, site-data generation, and overwrite protection.
