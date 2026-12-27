from urllib.request import Request, urlopen
from urllib.parse import urlencode
import re
import html as htmlmod
import time
from extensions import dynamicopen

start_time = time.perf_counter()
count = 0

# Pre-compiled regexes for better performance - fixed escaping
TITLE_REGEX = re.compile(r"<title>(.*?)</title>")
PLAYTYPE_REGEX = re.compile(r"\\x22subtitle\\x22:\\x7b\\x22runs\\x22:\\x5b\\x7b\\x22text\\x22:\\x22((?:Single|Album|EP))\\x22\\x7d,")
YEAR_REGEX = re.compile(r"\\x22\\x7d,\\x7b\\x22text\\x22:\\x22(\d{4})\\x22\\x7d\\x5d\\x7d,")
SONGS_REGEX = re.compile(r"\\x22secondSubtitle\\x22:\\x7b\\x22runs\\x22:\\x5b\\x7b\\x22text\\x22:\\x22(\d+) songs?\\x22\\x7d,")
LENGTH2_REGEX = re.compile(r"\\x22secondSubtitle\\x22:\\x7b\\x22runs\\x22:\\x5b(.*?)\\x5d\\x7d")
DURATION_COMPONENT_REGEX = re.compile(r"\\x22text\\x22:\\x22(\d+) (seconds?|minutes?|hours?)\\x22")
PLAYS_REGEX = re.compile(r"\\x22text\\x22:\\x22([\d.]+[A-Za-z]*)\xa0plays\\x22")
TRACKS_REGEX = re.compile(r"\\x22accessibilityPlayData\\x22:\\x7b\\x22accessibilityData\\x22:\\x7b\\x22label\\x22:\\x22Play (.+?) [-\u2013] .+?\\x22\\x7d\\x7d,")
LENGTHS_REGEX = re.compile(r"\\x22(\d{1,2}:\d{2})\\x22")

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
    match = re.fullmatch(r"(\d+(?:\.\d+)?)([A-Za-z]*)", raw.strip())
    if not match:
        raise ValueError(f"Invalid play count: {raw!r}")
    num = float(match.group(1))
    suffix = match.group(2).lower()
    if suffix == "k":
        return int(num * 1_000)
    elif suffix == "m":
        return int(num * 1_000_000)
    elif suffix in ("b", "bn"):
        return int(num * 1_000_000_000)
    elif suffix == "":
        return int(num)
    raise ValueError(f"Unknown play-count suffix: {suffix!r}")

artist = input("\n\n\nEnter your artist's name: ")

# Constants
headers = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}

# Stage 1: Grabbing the artist page from search
parms = dict()
parms["q"] = artist
url = "https://music.youtube.com/search?"
req = Request(url + urlencode(parms), headers=headers)
html = urlopen(req).read().decode()
# print(html)
token = re.findall(r"browseId\\x22:\\x22(.{24})\\x22,", html)[0]
# print(token)

# Stage 2: Pulling artist data
url = "https://music.youtube.com/channel/"
req = Request(url + token, headers=headers)
html = urlopen(req).read().decode()
# webbrowser.open(url + token)
print("\n\n\n")

name = decode_text(re.findall(r"<title>(.+)</title>", html)[0])
try: 
    listeners = re.findall(r"\\x22((?:\d{1,3}|\d{1,3}.\d{1,3})\s*(?:million|thousand)*)\s*monthly audience\\x22", html)[0]
    if "million" in listeners:
        listeners = int(float(listeners.replace("million", "").strip()) * 1000000)
    elif "thousand" in listeners:
        listeners = int(float(listeners.replace("thousand", "").strip()) * 1000)
except (IndexError, ValueError): listeners = None
try: about = decode_text(re.findall(r"\\x22description\\x22:\\x7b\\x22runs\\x22:\\x5b\\x7b\\x22text\\x22:\\x22(.+?)\\x22", html)[0].strip())
except IndexError: about = None
try: 
    subs = re.findall(r"\\x22((?:\d{1,3}|\d{1,3}.\d{1,3})\s*(?:million|thousand)*)\ssubscribers\\x22", html)[0]
    if "million" in subs:
        subs = int(float(subs.replace("million", "").strip()) * 1000000)
    elif "thousand" in subs:
        subs = int(float(subs.replace("thousand", "").strip()) * 1000)
except (IndexError, ValueError): subs = 0
print(name, listeners, subs, about, sep="\n")

# Stage 3: Grabbing the discography page from artist page
token = re.findall(r"MPADUC.{22}", html)[0]
url = "https://music.youtube.com/browse/" 
disco = dynamicopen(url + token)
print("\n")

albums = disco["contents"]["singleColumnBrowseResultsRenderer"]["tabs"][0]["tabRenderer"]["content"]["sectionListRenderer"]["contents"][0]["gridRenderer"]["items"]
toklist = []
for i in range(len(albums)):
    token = albums[i]["musicTwoRowItemRenderer"]["menu"]["menuRenderer"]["items"][0]["menuNavigationItemRenderer"]["navigationEndpoint"]["watchPlaylistEndpoint"]["playlistId"]
    toklist.append(token)

# Stage 4: Extrating track/album information from the playlists
for token in toklist:
    time.sleep(0.2)  # Optimized: 5x faster than original 1.0s
    url = "https://music.youtube.com/playlist?list="

    html = None
    for attempt in range(3):
        try:
            req = Request(url + token, headers=headers)
            html = urlopen(req).read().decode()
            # Verify the page has real content (not a rate-limited/error page)
            if TITLE_REGEX.search(html) and "musicResponsiveHeaderRenderer" in html:
                break
            time.sleep(0.5)  # Optimized: 4x faster than original 2.0s
        except Exception:
            time.sleep(0.5)  # Optimized: 4x faster than original 2.0s
    
    if html is None or not TITLE_REGEX.search(html) or "musicResponsiveHeaderRenderer" not in html:
        print("invalid playlist | " + url + token)
        continue

    # Album info
    try:
        title = decode_text(TITLE_REGEX.search(html).group(1))
        print(title)
        playtype = PLAYTYPE_REGEX.search(html).group(1)
        if "Single" in playtype: playtype = 0
        else: playtype = 1
        print("type:", playtype)
        year_match = YEAR_REGEX.search(html)
        year = int(year_match.group(1)) if year_match else None
        print("year:", year)
        if playtype == 0: songs = 1
        else: songs = int(SONGS_REGEX.search(html).group(1))
        print("songs:", songs)
        subtitle_match = LENGTH2_REGEX.search(html)
        duration_parts = DURATION_COMPONENT_REGEX.findall(subtitle_match.group(1))
        if not duration_parts:
            raise ValueError("album duration not found")
        length = sum(int(value) * {"second": 1, "minute": 60, "hour": 3600}[unit.rstrip("s")] for value, unit in duration_parts)
        print("length:", length)
    except (AttributeError, IndexError, TypeError, ValueError) as error:
        print("invalid playlist |", error, "|", url + token)
        continue

    # Song info
    try: 
        if playtype == 0:
            plays_raw = PLAYS_REGEX.findall(html)[0]
            plays = parse_plays(plays_raw)
            print("All tracks:")
            print(title, "|", plays, "|", length, end="\n\n")
            count += 1
        else: 
            tracks = [decode_text(track) for track in TRACKS_REGEX.findall(html)[:songs]]
            lengths = LENGTHS_REGEX.findall(html)[:songs]
            plays_list = PLAYS_REGEX.findall(html)[:songs]
            print("All tracks:")
            for i in range(min(songs, len(tracks), len(plays_list), len(lengths))):
                title = tracks[i]
                hms = lengths[i].split(":")
                if len(hms) == 3: h, m, s = hms
                else: 
                    m, s = hms
                    h = 0
                length = int(h) * 3600 + int(m) * 60 + int(s)
                play = parse_plays(plays_list[i])
                print(title, "|", play, "|", length)
                count += 1
            print()
    except (IndexError, ValueError, TypeError) as error:
        print("invalid songs |", error, "|", url + token)
        continue

print("count:", count)
end_time = time.perf_counter()
elapsed_time = str(end_time - start_time)
elapsed_time = float(elapsed_time [: elapsed_time.find(".") + 3])
print("Execution time:", elapsed_time)