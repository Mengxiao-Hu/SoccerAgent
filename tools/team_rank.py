"""
Tool: get_team_rank(team_name)

Returns a team's current FIFA world ranking, points, previous rank, and the
ranking window dates (so callers know whether the data is current).

Data source: FIFA's internal live-ranking API (no auth required), discovered
by inspecting the network requests made by inside.fifa.com/fifa-world-ranking/men.
All 211 teams are fetched in two requests and cached in data/rankings.json.

Cache is refreshed automatically once the current ranking window closes
(dateTo of currentWindow from the window endpoint).
"""

import json
import os
from datetime import date, datetime, timezone

import requests

from utils import _norm

CACHE_PATH   = os.path.join(os.path.dirname(__file__), "..", "data", "rankings.json")
RANKINGS_URL = "https://api.fifa.com/api/v3/fifarankings/rankings/live"
WINDOW_URL   = "https://inside.fifa.com/api/live-world-ranking/get-international-ranking-window"
_HEADERS     = {"User-Agent": "Mozilla/5.0", "Referer": "https://inside.fifa.com/"}

# Maps canonical WC team names (from get_team_qualification) to FIFA's official name.
# FIFA often uses different spellings or official country names.
_FIFA_ALIASES = {
    "cape verde":         "cabo verde",
    "south korea":        "korea republic",
    "united states":      "usa",
    "iran":               "ir iran",
    "ivory coast":        "cote d'ivoire",
    "bosnia-herzegovina": "bosnia and herzegovina",
    "turkey":             "turkiye",     # FIFA uses Türkiye (normalised to 'turkiye')
    "turkiye":            "turkiye",
    "türkiye":            "turkiye",
    "curacao":            "curacao",
    "dr congo":           "congo dr",
    "congo dr":           "congo dr",
}


# ---------- cache ----------

def _load_cache() -> dict | None:
    if os.path.exists(CACHE_PATH):
        with open(CACHE_PATH, encoding="utf-8") as f:
            return json.load(f)
    return None


def _save_cache(data: dict) -> None:
    os.makedirs(os.path.dirname(CACHE_PATH), exist_ok=True)
    with open(CACHE_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def _cache_is_fresh(cache: dict) -> bool:
    """Return False if the current ranking window has already closed."""
    window_end = cache.get("window_end")
    if not window_end:
        return True
    try:
        end_dt = datetime.fromisoformat(window_end.replace("Z", "+00:00"))
        return datetime.now(timezone.utc) < end_dt
    except ValueError:
        return True


# ---------- fetch ----------

def _team_name_en(entry: dict) -> str:
    """Extract English team name from the TeamName locale list."""
    for t in entry.get("TeamName", []):
        if "en" in t.get("Locale", "").lower():
            return t["Description"]
    # Fallback to first available
    names = entry.get("TeamName", [])
    return names[0]["Description"] if names else ""


def _fetch_rankings() -> dict:
    """Fetch all team rankings + window dates from FIFA's live-ranking API."""
    r = requests.get(
        RANKINGS_URL,
        params={"gender": "1", "sportType": "0", "language": "en"},
        headers=_HEADERS,
        timeout=15,
    )
    r.raise_for_status()
    results = r.json().get("Results", [])

    # Window endpoint gives us publish date and next-publish date.
    w = requests.get(
        WINDOW_URL,
        params={"locale": "en", "date": str(date.today()), "category": "men"},
        headers=_HEADERS,
        timeout=15,
    ).json()

    last    = w.get("lastWindow", {})
    current = w.get("currentWindow", {})

    teams = {}
    for entry in results:
        name = _team_name_en(entry)
        if not name:
            continue
        teams[_norm(name)] = {
            "name":       name,
            "rank":       entry.get("Rank"),
            "prev_rank":  entry.get("PrevRank"),
            "points":     round(entry.get("TotalPoints", 0), 2),
            "movement":   entry.get("RankingMovement", 0),
        }

    return {
        # last approved ranking window closed on this date
        "publish_date":      last.get("dateTo", "")[:10],
        # current window closes on this date — next official ranking expected after
        "next_publish_date": current.get("dateTo", "")[:10],
        "window_end":        current.get("dateTo", ""),
        "fetched_at":        str(date.today()),
        "team_count":        len(teams),
        "teams":             teams,
    }


# ---------- public API ----------

def refresh_rankings() -> dict:
    """Force a fresh fetch from FIFA and overwrite the cache."""
    data = _fetch_rankings()
    _save_cache(data)
    return data


def get_team_rank(team_name: str) -> dict:
    """
    Return the current FIFA world ranking for a national team.
    Pass the canonical team name from get_team_qualification.

    The cache refreshes automatically once the current ranking window closes.
    Call refresh_rankings() to force an immediate update.
    """
    cache = _load_cache()

    if cache is None or not _cache_is_fresh(cache):
        try:
            cache = refresh_rankings()
        except requests.RequestException as e:
            if cache is not None:
                return _team_result(team_name, cache, stale=True)
            return {"error": f"Could not fetch FIFA rankings: {e}"}

    return _team_result(team_name, cache)


def _team_result(team_name: str, cache: dict, stale: bool = False) -> dict:
    """Look up a team in the cache and return a formatted result dict."""
    raw_key = _norm(team_name)
    key     = _FIFA_ALIASES.get(raw_key, raw_key)
    teams   = cache.get("teams", {})

    # Exact key first, then substring fallback for aliases.
    entry = teams.get(key)
    if entry is None:
        for k, v in teams.items():
            if key in k or k in key:
                entry = v
                break

    if entry is None:
        return {"error": f"'{team_name}' not found in FIFA world rankings."}

    result = {
        "team":             entry["name"],
        "fifa_rank":        entry["rank"],
        "prev_rank":        entry.get("prev_rank"),
        "points":           entry.get("points"),
        "rank_movement":    entry.get("movement"),
        "publish_date":     cache.get("publish_date"),
        "next_publish_date": cache.get("next_publish_date"),
        "fetched_at":       cache.get("fetched_at"),
        "source":           "FIFA live-ranking API",
    }
    if stale:
        result["warning"] = "Serving stale cache — live fetch failed."
    return result
