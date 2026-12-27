"use strict";

const homeView = document.querySelector("#home-view");
const artistView = document.querySelector("#artist-view");
const searchInput = document.querySelector("#artist-search");
const searchResults = document.querySelector("#search-results");
const searchHint = document.querySelector("#search-hint");
const artistCount = document.querySelector("#artist-count");
const releaseCount = document.querySelector("#release-count");
const trackCount = document.querySelector("#track-count");
const siteError = document.querySelector("#site-error");

let artists = [];
let selectedIndex = -1;
let activeArtistId = null;
const numberFormat = new Intl.NumberFormat();
const compactFormat = new Intl.NumberFormat(undefined, { notation: "compact", maximumFractionDigits: 1 });

function makeElement(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
}

function artistUrl(id) {
  return new URL(`data/artists/${encodeURIComponent(id)}.json`, document.baseURI);
}

function makeIcon(type) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  svg.setAttribute("focusable", "false");

  const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
  const pathData = {
    arrow: "M5 12h14m-6-6 6 6-6 6",
    back: "M19 12H5m6 6-6-6 6-6",
  }[type];
  path.setAttribute("d", pathData);
  svg.append(path);
  return svg;
}

function formatDuration(seconds) {
  if (!Number.isFinite(seconds) || seconds < 0) return "—";
  const total = Math.floor(seconds);
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const remainder = total % 60;
  return hours ? `${hours}:${String(minutes).padStart(2, "0")}:${String(remainder).padStart(2, "0")}` : `${minutes}:${String(remainder).padStart(2, "0")}`;
}

function formatPlays(plays) {
  return Number.isFinite(plays) ? `${compactFormat.format(plays)} plays` : "";
}

function firstInitial(name) {
  const first = [...(name || "").trim()][0];
  return first ? first.toLocaleUpperCase() : "?";
}

function displayName(artist) {
  return artist?.name || "Unknown artist";
}

function setError(message, retryAction) {
  siteError.replaceChildren(makeElement("span", "", message));
  if (retryAction) {
    const retry = makeElement("button", "retry-button", "Try again");
    retry.type = "button";
    retry.addEventListener("click", retryAction);
    siteError.append(retry);
  }
  siteError.hidden = false;
}

function clearError() {
  siteError.hidden = true;
  siteError.replaceChildren();
}

function hideSuggestions() {
  searchResults.hidden = true;
  searchInput.setAttribute("aria-expanded", "false");
  searchInput.removeAttribute("aria-activedescendant");
  selectedIndex = -1;
}

function renderSuggestions() {
  const query = searchInput.value.trim().toLocaleLowerCase();
  searchResults.replaceChildren();
  selectedIndex = -1;
  searchInput.removeAttribute("aria-activedescendant");

  if (!query) {
    hideSuggestions();
    searchHint.textContent = "Start typing to find an artist";
    return;
  }

  const matchingArtists = artists.filter((artist) => artist.name.toLocaleLowerCase().includes(query));
  const matches = matchingArtists.slice(0, 8);
  if (!matches.length) {
    searchResults.append(makeElement("div", "empty-results", "No artists found. Try another search."));
    searchResults.lastElementChild.setAttribute("role", "presentation");
    searchResults.hidden = false;
    searchInput.setAttribute("aria-expanded", "true");
    searchHint.textContent = "No matching artists";
    return;
  }

  matches.forEach((artist) => {
    const option = makeElement("div", "search-option");
    option.id = `artist-option-${artist.id}`;
    option.setAttribute("role", "option");
    option.setAttribute("aria-selected", "false");
    option.tabIndex = -1;
    option.append(makeElement("span", "option-monogram", firstInitial(artist.name)));
    option.append(makeElement("span", "option-name", artist.name));
    const arrow = makeElement("span", "option-arrow");
    arrow.append(makeIcon("arrow"));
    option.append(arrow);
    option.addEventListener("click", () => openArtist(artist.id));
    option.dataset.artistId = String(artist.id);
    searchResults.append(option);
  });

  searchResults.hidden = false;
  searchInput.setAttribute("aria-expanded", "true");
  const resultCount = matchingArtists.length > matches.length
    ? `${matches.length}+`
    : String(matches.length);
  searchHint.textContent = `${resultCount} artist${matchingArtists.length === 1 ? "" : "s"} found`;
}

function activateSuggestion(nextIndex) {
  const options = [...searchResults.querySelectorAll('[role="option"]')];
  if (!options.length) return;
  selectedIndex = (nextIndex + options.length) % options.length;
  options.forEach((option, index) => {
    const isActive = index === selectedIndex;
    option.classList.toggle("is-active", isActive);
    option.setAttribute("aria-selected", String(isActive));
  });
  searchInput.setAttribute("aria-activedescendant", options[selectedIndex].id);
  options[selectedIndex].scrollIntoView({ block: "nearest" });
}

function renderTrackList(album) {
  const list = makeElement("div", "track-list");
  list.setAttribute("aria-label", `${album.title || "Album"} tracks`);
  const tracks = Array.isArray(album.tracks) ? album.tracks : [];
  if (!tracks.length) {
    list.append(makeElement("p", "no-tracks", "No track details are available for this release."));
    return list;
  }

  tracks.forEach((track, index) => {
    const row = makeElement("div", "track");
    row.append(makeElement("span", "track-number", String(index + 1).padStart(2, "0")));
    row.append(makeElement("span", "track-title", track.title || "Untitled track"));
    row.append(makeElement("span", "track-plays", formatPlays(track.plays)));
    row.append(makeElement("span", "track-duration", formatDuration(track.length)));
    list.append(row);
  });
  return list;
}

function renderAlbum(album) {
  const details = makeElement("details", "album-card");
  const summary = makeElement("summary", "album-summary");
  const albumArt = makeElement("span", "album-art");
  albumArt.setAttribute("aria-hidden", "true");
  summary.append(albumArt);

  const copy = makeElement("span", "album-copy");
  copy.append(makeElement("span", "album-title", album.title || "Untitled release"));
  const meta = makeElement("span", "album-meta");
  const releaseType = Number(album.type) === 0 ? "Single" : "Album / EP";
  const tracksOnRelease = album.songs ?? album.tracks?.length ?? 0;
  meta.append(makeElement("span", "", releaseType));
  meta.append(makeElement("span", "meta-separator", "·"));
  meta.append(makeElement("span", "", album.year ? String(album.year) : "Year unknown"));
  meta.append(makeElement("span", "meta-separator", "·"));
  meta.append(makeElement("span", "", `${numberFormat.format(tracksOnRelease)} ${tracksOnRelease === 1 ? "track" : "tracks"}`));
  copy.append(meta);

  summary.append(copy);
  summary.append(makeElement("span", "album-duration", formatDuration(album.length)));
  const chevron = makeElement("span", "album-chevron");
  chevron.setAttribute("aria-hidden", "true");
  summary.append(chevron);
  details.append(summary);

  details.addEventListener("toggle", () => {
    if (details.open && !details.dataset.loaded) {
      details.append(renderTrackList(album));
      details.dataset.loaded = "true";
    }
  });
  return details;
}

function renderArtist(artist) {
  artistView.replaceChildren();
  const nav = makeElement("div", "artist-nav");
  const back = makeElement("button", "back-link");
  back.type = "button";
  const backArrow = makeElement("span", "back-arrow");
  backArrow.append(makeIcon("back"));
  back.append(backArrow);
  back.append(document.createTextNode("All artists"));
  back.addEventListener("click", () => { window.location.hash = ""; });
  nav.append(back);
  nav.append(makeElement("span", "wordmark-light", "MUSICDB"));
  artistView.append(nav);

  const header = makeElement("header", "artist-header");
  header.append(makeElement("div", "artist-mark", firstInitial(displayName(artist))));
  const heading = makeElement("div", "artist-heading");
  const artistLabel = makeElement("p", "collection-label");
  artistLabel.append(makeElement("span", "", "ARTIST / PROFILE"));
  heading.append(artistLabel);
  const artistTitle = makeElement("h1", "", displayName(artist));
  artistTitle.tabIndex = -1;
  heading.append(artistTitle);
  if (artist.about) heading.append(makeElement("p", "artist-about", artist.about));

  const stats = makeElement("div", "artist-stats");
  const albums = Array.isArray(artist.albums)
    ? artist.albums.slice().sort((left, right) => (Number(right.year) || 0) - (Number(left.year) || 0))
    : [];
  const trackCount = artist.track_count ?? albums.reduce((total, album) => total + (album.tracks?.length || 0), 0);
  stats.append(makeStat(numberFormat.format(albums.length), "releases"));
  stats.append(makeStat(numberFormat.format(trackCount), "tracks"));
  if (artist.listeners) stats.append(makeStat(compactFormat.format(artist.listeners), "monthly audience"));
  heading.append(stats);
  header.append(heading);
  artistView.append(header);

  const discographyHeading = makeElement("div", "discography-heading");
  const discographyCopy = document.createElement("div");
  discographyCopy.append(makeElement("h2", "", "Discography"));
  discographyCopy.append(makeElement("p", "", "Open a release to explore its tracks."));
  discographyHeading.append(discographyCopy);
  discographyHeading.append(makeElement("span", "discography-total", `${numberFormat.format(albums.length)} RELEASES`));
  artistView.append(discographyHeading);

  const list = makeElement("div", "album-list");
  albums.forEach((album, index) => list.append(renderAlbum(album, index)));
  if (!albums.length) list.append(makeElement("p", "no-tracks", "No releases found for this artist."));
  artistView.append(list);
  artistTitle.focus({ preventScroll: true });
}

function makeStat(value, label) {
  const pill = makeElement("span", "stat-pill");
  pill.append(makeElement("strong", "", value));
  pill.append(document.createTextNode(` ${label}`));
  return pill;
}

function showLoading() {
  artistView.replaceChildren();
  const loading = makeElement("div", "loading-state");
  loading.setAttribute("role", "status");
  loading.setAttribute("aria-live", "polite");
  loading.append(makeElement("span", "loading-spinner"));
  loading.append(makeElement("span", "", "Loading discography…"));
  artistView.append(loading);
}

async function openArtist(id, forceReload = false) {
  const artist = artists.find((entry) => String(entry.id) === String(id));
  if (!artist) {
    setError("That artist could not be found in the collection.");
    return;
  }
  if (!forceReload && activeArtistId === String(id) && !artistView.hidden) return;
  clearError();
  hideSuggestions();
  activeArtistId = String(id);
  homeView.hidden = true;
  artistView.hidden = false;
  showLoading();

  if (window.location.hash !== `#artist/${encodeURIComponent(id)}`) {
    window.location.hash = `artist/${encodeURIComponent(id)}`;
  }

  try {
    const response = await fetch(artistUrl(id));
    if (!response.ok) {
      const reason = response.status === 404
        ? "The artist detail file is missing from this site build."
        : `The artist detail request failed (HTTP ${response.status}).`;
      throw new Error(reason);
    }
    const detail = await response.json();
    if (activeArtistId !== String(id)) return;
    renderArtist(detail);
  } catch (error) {
    if (activeArtistId !== String(id)) return;
    console.error("Could not load artist data:", error);
    artistView.replaceChildren();
    const errorBox = makeElement("div", "artist-error");
    errorBox.setAttribute("role", "alert");
    errorBox.append(makeElement("p", "", error.message || "The artist detail could not be loaded."));
    errorBox.append(makeElement("p", "", "Check the site connection or rebuild the published artist data, then try again."));
    const retry = makeElement("button", "retry-button", "Try again");
    retry.type = "button";
    retry.addEventListener("click", () => openArtist(id, true));
    errorBox.append(retry);
    const back = makeElement("button", "back-link");
    back.type = "button";
    const backArrow = makeElement("span", "back-arrow");
    backArrow.append(makeIcon("back"));
    back.append(backArrow);
    back.append(document.createTextNode("All artists"));
    back.addEventListener("click", () => { window.location.hash = ""; });
    errorBox.append(back);
    artistView.append(errorBox);
  }
}

function showHome() {
  const returningFromArtist = !artistView.hidden;
  activeArtistId = null;
  clearError();
  artistView.hidden = true;
  homeView.hidden = false;
  renderSuggestions();
  if (returningFromArtist) searchInput.focus({ preventScroll: true });
}

function routeFromHash() {
  const match = window.location.hash.match(/^#artist\/(.+)$/);
  if (match) {
    let id;
    try {
      id = decodeURIComponent(match[1]);
    } catch {
      window.location.hash = "";
      return;
    }
    openArtist(id);
  } else {
    showHome();
  }
}

searchInput.addEventListener("input", renderSuggestions);
searchInput.addEventListener("keydown", (event) => {
  if (event.key === "ArrowDown") {
    event.preventDefault();
    activateSuggestion(selectedIndex + 1);
  } else if (event.key === "ArrowUp") {
    event.preventDefault();
    activateSuggestion(selectedIndex < 0 ? searchResults.querySelectorAll(".search-option").length - 1 : selectedIndex - 1);
  } else if (event.key === "Enter") {
    const option = searchResults.querySelectorAll(".search-option")[selectedIndex < 0 ? 0 : selectedIndex];
    if (option) {
      event.preventDefault();
      openArtist(option.dataset.artistId);
    }
  } else if (event.key === "Escape") {
    searchResults.hidden = true;
    searchInput.setAttribute("aria-expanded", "false");
  }
});

document.addEventListener("keydown", (event) => {
  if ((event.metaKey || event.ctrlKey) && event.key.toLocaleLowerCase() === "k" && !homeView.hidden) {
    event.preventDefault();
    searchInput.focus();
  }
});

document.addEventListener("click", (event) => {
  if (!event.target.closest(".search-wrap")) hideSuggestions();
});

window.addEventListener("hashchange", routeFromHash);

async function initialize() {
  try {
    const response = await fetch(new URL("data/artists.json", document.baseURI));
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const index = await response.json();
    if (!Array.isArray(index) || index.some((artist) =>
      !artist || artist.id === undefined || typeof artist.name !== "string"
    )) {
      throw new Error("The artist index has an invalid format.");
    }
    artists = index;
    artistCount.textContent = numberFormat.format(artists.length);
    releaseCount.textContent = numberFormat.format(
      artists.reduce((total, artist) => total + (Number(artist.release_count) || 0), 0)
    );
    trackCount.textContent = numberFormat.format(
      artists.reduce((total, artist) => total + (Number(artist.track_count) || 0), 0)
    );
    routeFromHash();
  } catch (error) {
    console.error("Could not load the MusicDB artist index:", error);
    artistCount.textContent = "—";
    releaseCount.textContent = "—";
    trackCount.textContent = "—";
    setError(
      "Artist data could not be loaded. Serve this folder over HTTP and rebuild its data files.",
      initialize
    );
  }
}

initialize();