# MusicDB

MusicDB is a small music-catalog data project: collect artist and release metadata, keep it in a normalized SQLite database, then publish a static browser for exploring artists, releases, and tracks.

It is a catalog, not a streaming service. The site does not play audio or make recommendations.

## What is in the collection?

The checked-in snapshot contains:

| Measure | Count |
| --- | ---: |
| Artist profiles | 669 |
| Artist-to-release listings | 38,098 |
| Artist-to-track listings | 290,157 |

The release and track totals are listings across artist profiles, not unique catalog entities. A release credited to multiple artists is represented once in SQLite and connected to each artist.

The SQLite build currently contains 37,063 unique releases, 279,872 release-track rows, and 38,098 artist-release links.

## How the data moves

```text
YouTube Music pages
        │  best-effort collection scripts
        ▼
records_json/*.json          staged artist records
        │  merge_records.py
        ▼
final_database.json          canonical, validated export
        ├── generate_db.py ─────► database.sqlite
        └── build_site_data.py ─► data/artists.json
                                  data/artists/<id>.json
                                           │
                                           ▼
                                   static artist browser
```

`final_database.json` is the reproducible source for the database and website builds. The crawler scripts are a separate, experimental acquisition step; they depend on YouTube Music page internals and are not a stable API client.

### Collecting artist records

The optional collector uses Python, Selenium Wire, Brotli, and a local Chrome installation. Install its dependencies only if you intend to run it:

```powershell
python -m pip install -r requirements-crawler.txt
python addRecords.py
```

At the prompt, enter one artist or a pipe-separated list, for example `Artist One|Artist Two`. Press Enter with no names only if you have created an `artists.txt` file containing pipe-separated names. Successful records are written to `records_json/`; some invalid profiles are appended to `ArtistsNotFound.txt`, while search and transport failures may only be printed.

`addRecords.py` reads public artist and release pages, extracts profile fields, release metadata, and track metadata, and saves one staged JSON record per artist token. `extensions.py` uses a local Chrome session to retrieve the browse response needed for discography data. `crawlArtist.py` is an older one-artist diagnostic script: it prints extracted information but does not save a staged record.

The collector parses an unofficial, changeable website representation. A page redesign, rate limit, missing field, or browser/driver incompatibility can stop a crawl or produce incomplete data. Review staged JSON before merging it. Follow the source site's terms, respect request limits, and confirm attribution and redistribution rights before publishing collected data. No live crawl is required to build or run the checked-in project.

### Merging staged records

Review the files in `records_json/`, then merge new artist tokens into the canonical export:

```powershell
python merge_records.py --force
```

The merge preserves existing IDs, assigns IDs after the current maximum, skips artist tokens already in the export, validates the merged records, and replaces `final_database.json` only after the new file is ready. `--force` is required because the default output is the existing canonical file. Existing artists are skipped rather than silently refreshed.

### Building SQLite

```powershell
python generate_db.py --force
```

This safely rebuilds `database.sqlite` from `final_database.json` and checks foreign-key integrity before replacing the existing database. Without `--force`, the command refuses to overwrite an existing output.

The schema has four tables:

- `Artists`: one row per artist profile.
- `Albums`: one row per unique release token.
- `Tracks`: ordered track rows belonging to a release.
- `AlbumArtists`: the many-to-many relationship between artists and releases.

Album duration and reported song count are preserved from the source. Track rows retain their own durations and play counts; these values do not always sum to the source's release-level totals, so the build does not rewrite one from the other.

Example query:

```sql
SELECT Artists.name, Albums.title, Albums.year, COUNT(Tracks.id) AS listed_tracks
FROM Artists
JOIN AlbumArtists ON AlbumArtists.artist_id = Artists.id
JOIN Albums ON Albums.id = AlbumArtists.album_id
LEFT JOIN Tracks ON Tracks.album_id = Albums.id
GROUP BY Artists.id, Albums.id
ORDER BY Artists.name, Albums.year DESC, Albums.title;
```

### Building and running the website

Regenerate the static site's search index and per-artist detail files:

```powershell
python build_site_data.py
python -m http.server 8000
```

Open <http://localhost:8000>. Serve the folder over HTTP; browsers restrict `fetch()` from a `file://` URL.

The browser fetches the compact `data/artists.json` index first, then loads an artist's `data/artists/<id>.json` file when that profile is opened. This keeps the initial search payload small. The frontend uses plain HTML, CSS, and JavaScript; no Node install or build step is needed.

## GitHub Pages

The generated `data/` files are included so Pages can serve the site without a backend:

1. Push the repository to GitHub.
2. Open **Settings → Pages**.
3. Choose **Deploy from a branch**, select the repository's branch, and choose `/(root)`.
4. Save and wait for the Pages deployment.

The site uses relative data paths and hash-based artist URLs, so it works at a GitHub Pages project URL. Re-run `build_site_data.py` and commit the updated `data/` files whenever the canonical export changes.

## Development checks

The data pipeline uses Python's standard library. Run its focused tests with:

```powershell
python -m unittest -v test_pipeline
```

The tests cover export validation, shared-release normalization, foreign-key integrity, static-index generation, merge behavior, and protection against accidental database replacement.

## Repository notes

- `PRODUCT.md` records the product facts inferred from the current code and data.
- `final_database.json`, `database.sqlite`, and `data/` are intentional project artifacts; keep them in sync when publishing an updated snapshot.
- `records_json/`, `artists.txt`, and `ArtistsNotFound.txt` are local collection inputs or staging outputs and are ignored by Git.
- No license is included because the rights for the collected metadata and biographies have not been established. Choose a repository license only after reviewing the relevant source terms and redistribution rights.
