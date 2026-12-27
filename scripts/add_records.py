from urllib.request import Request, urlopen
from urllib.parse import urlencode
import re
import html as htmlmod
import time
import json
import os
from pathlib import Path

from .extensions import dynamicopen

# Optimized decode_text with pre-compiled patterns
HEX_ESCAPE = re.compile(r"\\x([0-9a-fA-F]{2})")
UNICODE_ESCAPE = re.compile(r"\\u([0-9a-fA-F]{4})")

def decode_text(s):
    """Decode \\xNN, \\uNNNN, \\n escapes and HTML entities into clean readable text."""
    s = s.replace("\\\\", "\\")
    s = HEX_ESCAPE.sub(lambda m: chr(int(m.group(1), 16)), s)
    s = UNICODE_ESCAPE.sub(lambda m: chr(int(m.group(1), 16)), s)
    s = s.replace("\\n", "\n").replace("\\/", "/").replace('\\"', '"').replace("\\'", "'").replace("\\", "")
    s = htmlmod.unescape(s)
    # Normalize smart/curly quotes and dashes to plain ASCII equivalents
    s = s.replace("\u2018", "'").replace("\u2019", "'")   # ' '
    s = s.replace("\u201C", '"').replace("\u201D", '"')   # " "
    s = s.replace("\u2013", "-").replace("\u2014", "-")   # – —
    s = s.replace("\u00A0", " ")                          # non-breaking space
    return s

def parse_plays(raw):
    """Convert play count string like '18m', '1.4bn', '70k', '1234' to int."""
    m = re.match(r"([\d.]+)(.*)", raw)
    num = float(m.group(1))
    suffix = m.group(2).lower()
    if suffix == "k":
        return int(num * 1_000)
    elif suffix == "m":
        return int(num * 1_000_000)
    elif suffix in ("b", "bn"):
        return int(num * 1_000_000_000)
    else:
        return int(num)


PROJECT_ROOT = Path(__file__).resolve().parents[1]
STAGING_DIR = PROJECT_ROOT / "data" / "staging"
RECORDS_DIR = STAGING_DIR / "records_json"
ARTISTS_FILE = STAGING_DIR / "artists.txt"
NOT_FOUND_FILE = STAGING_DIR / "artists_not_found.txt"
os.makedirs(RECORDS_DIR, exist_ok=True)

artist = input("\n\n\nEnter your artist's name: ")
if not artist.strip():
    if not ARTISTS_FILE.exists():
        raise SystemExit(
            f"Enter one or more names, or create {ARTISTS_FILE} with pipe-separated names."
        )
    with ARTISTS_FILE.open(encoding="utf-8") as artist_file:
        artists = artist_file.read().split("|")
else:
    artists = artist.split("|")
artists = [name.strip() for name in artists if name.strip()]
if not artists:
    raise SystemExit("Enter at least one artist name.")

if NOT_FOUND_FILE.exists():
    with NOT_FOUND_FILE.open(encoding="utf-8") as not_found_file:
        anfs = {line.strip() for line in not_found_file if line.strip()}
else:
    anfs = set()

for artist_i in range(len(artists)):
    # if artist_i < 423: continue
    artist = artists[artist_i]
    start_time = time.perf_counter()
    count = 0
    invalid = False

    # Constants
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/133.0.0.0 Safari/537.36"
        )
    }

    # Stage 1: Grabbing the artist page from search
    parms = dict()
    parms["q"] = artist
    url = "https://music.youtube.com/search?"
    req = Request(url + urlencode(parms), headers=headers)
    html = urlopen(req).read().decode()
    try: token = re.findall(r"browseId\\x22:\\x22(.{24})\\x22,", html)[0]
    except: 
        print("Detected error")
        continue

    # Stage 2: Pulling artist data
    url = "https://music.youtube.com/channel/"
    req = Request(url + token, headers=headers)
    html = urlopen(req).read().decode()
    print("\n\n\n")
    print("Artist #" + str(artist_i))

    name = decode_text(re.findall(r"<title>(.+)</title>", html)[0])
    if name in anfs: continue
    path = os.path.join(RECORDS_DIR, f"{token}.json")
    if os.path.exists(path):
        print("Artist is already recorded...")
        continue

    # Build the record dict
    record = {"name": name, "token": token}

    try: 
        listeners = re.findall(r"\\x22((?:\d{1,3}|\d{1,3}.\d{1,3})\s*(?:million|thousand)*)\s*monthly audience\\x22", html)[0]
        if "million" in listeners:
            listeners = int(float(listeners.replace("million", "").strip()) * 1000000)
        elif "thousand" in listeners:
            listeners = int(float(listeners.replace("thousand", "").strip()) * 1000)
    except: listeners = None
    record["listeners"] = listeners

    try: about = decode_text(re.findall(r"\\x22description\\x22:\\x7b\\x22runs\\x22:\\x5b\\x7b\\x22text\\x22:\\x22(.+?)\\x22", html)[0].strip())
    except: about = None
    record["about"] = about

    try: 
        subs = re.findall(r"\\x22((?:\d{1,3}|\d{1,3}.\d{1,3})\s*(?:million|thousand)*)\ssubscribers\\x22", html)[0]
        if "million" in subs:
            subs = int(float(subs.replace("million", "").strip()) * 1000000)
        elif "thousand" in subs:
            subs = int(float(subs.replace("thousand", "").strip()) * 1000)
    except: subs = 0
    record["subscribers"] = subs

    print(name, listeners, subs, about, sep="\n")

    # Stage 3: Grabbing the discography page from artist page
    toklist = []
    try: disco_token = re.findall(r"MPADUC.{22}", html)[0]
    except: 
        print("Could not find discography for " + name)
        invalid = True
        disco_token = None

    record["discography_token"] = disco_token
    record["albums"] = []

    if not invalid:
        url = "https://music.youtube.com/browse/" 
        try: disco = dynamicopen(url + disco_token)
        except: disco = dynamicopen(url + disco_token)
        print("\n")

        albums = disco["contents"]["singleColumnBrowseResultsRenderer"]["tabs"][0]["tabRenderer"]["content"]["sectionListRenderer"]["contents"][0]["gridRenderer"]["items"]
        for i in range(len(albums)):
            tok = albums[i]["musicTwoRowItemRenderer"]["menu"]["menuRenderer"]["items"][0]["menuNavigationItemRenderer"]["navigationEndpoint"]["watchPlaylistEndpoint"]["playlistId"]
            toklist.append(tok)

    # Stage 4: Extracting track/album information from the playlists
    for album_token in toklist:
        if invalid: break
        time.sleep(0.2)
        url = "https://music.youtube.com/playlist?list="

        html = None
        for attempt in range(3):
            try:
                req = Request(url + album_token, headers=headers)
                html = urlopen(req).read().decode()
                if re.search(r"<title>.+? [-\u2013] Album by .+?</title>", html):
                    break
                time.sleep(0.5)
            except:
                time.sleep(0.5)
        
        if html is None or not re.search(r"<title>.+? [-\u2013] Album by .+?</title>", html):
            print("invalid playlist | " + url + album_token)
            invalid = True 
            break

        # Album info
        try:
            title = decode_text(re.findall(r"<title>(.+?) [-\u2013] Album by .+?</title>", html)[0])
            print(title)
            playtype_str = re.findall(r"\\x22subtitle\\x22:\\x7b\\x22runs\\x22:\\x5b\\x7b\\x22text\\x22:\\x22((?:Single|Album|EP))\\x22\\x7d,", html)[0]
            playtype = 0 if "Single" in playtype_str else 1
            print("type:", playtype)
            year = int(re.findall(r"\\x22\\x7d,\\x7b\\x22text\\x22:\\x22(\d{4})\\x22\\x7d\\x5d\\x7d,", html)[0])
            print("year:", year)
            if playtype == 0: songs = 1
            else: songs = int(re.findall(r"\\x22secondSubtitle\\x22:\\x7b\\x22runs\\x22:\\x5b\\x7b\\x22text\\x22:\\x22(\d+) songs?\\x22\\x7d,", html)[0])
            print("songs:", songs)
            length2 = re.findall(r"\\x22secondSubtitle\\x22:\\x7b\\x22runs\\x22:\\x5b.*?\\x22text\\x22:\\x22((\d+ \w+(?:, \d+ \w+)*))\\x22\\x7d\\x5d\\x7d", html)[0][0]
            album_length = 0
            for i in length2.split(","):
                i = i.strip()
                num = int(re.findall(r"\d+", i)[0])
                if "second" in i: album_length += num
                elif "minute" in i: album_length += num * 60
                else: album_length += num * 3600
            print("length:", album_length)
        except:
            print("invalid playlist | " + url + album_token)
            invalid = True
            break

        album_data = {
            "title": title,
            "token": album_token,
            "type": playtype,
            "year": year,
            "songs": songs,
            "length": album_length,
            "tracks": [],
        }

        # Song info
        try: 
            if playtype == 0:
                plays_raw = re.findall(r"\\x22text\\x22:\\x22([\d.]+[A-Za-z]*)\xa0plays\\x22", html)[0]
                plays = parse_plays(plays_raw)
                print("All tracks:")
                print(title, "|", plays, "|", album_length, end="\n\n")
                album_data["tracks"].append({"title": title, "plays": plays, "length": album_length})
                count += 1
            else: 
                tracks = [decode_text(t) for t in re.findall(r"\\x22accessibilityPlayData\\x22:\\x7b\\x22accessibilityData\\x22:\\x7b\\x22label\\x22:\\x22Play (.+?) [-\u2013] .+?\\x22\\x7d\\x7d,", html)[:songs]]
                lengths = re.findall(r"\\x22(\d{1,2}:\d{2})\\x22", html)[:songs]
                plays_list = re.findall(r"\\x22text\\x22:\\x22([\d.]+[A-Za-z]*)\xa0plays\\x22", html)[:songs]
                print("All tracks:")
                for i in range(min(songs, len(tracks), len(plays_list), len(lengths))):
                    track_title = tracks[i]
                    hms = lengths[i].split(":")
                    if len(hms) == 3: h, m, s = hms
                    else: 
                        m, s = hms
                        h = 0
                    track_length = int(h) * 3600 + int(m) * 60 + int(s)
                    plays = parse_plays(plays_list[i])
                    print(track_title, "|", plays, "|", track_length)
                    album_data["tracks"].append({"title": track_title, "plays": plays, "length": track_length})
                    count += 1
                print()
        except: 
            print("invalid songs | " + url + album_token)
            invalid = True
            break

        record["albums"].append(album_data)

    end_time = time.perf_counter()
    elapsed_time = round(end_time - start_time, 2)
    record["song_count"] = count
    record["execution_time"] = elapsed_time
    print("count:", count)
    print("Execution time:", elapsed_time)

    if invalid:
        print("\n-- Record removed | Invalid data --")
        with NOT_FOUND_FILE.open("a", encoding="utf-8") as anf:
            anf.write(name + "\n")
    else:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(record, f, indent=2, ensure_ascii=False)
        print("-- Record successfully added --")