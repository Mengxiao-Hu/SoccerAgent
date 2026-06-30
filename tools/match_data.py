"""
Tool: get_match(team1, team2)

Returns match data from Fotmob for a WC 2026 game between two teams.
Covers: score, lineups with formations and shirts, match events (goals/cards/subs),
and aggregate stats (possession, xG, shots, corners).

Discovery: Tavily search finds the Fotmob match URL (site:fotmob.com constraint).
Extraction: __NEXT_DATA__ JSON embedded in every Fotmob match page — one GET covers
            all four UI tabs (lineup / facts / stats / commentary).
Cache: data/matches.json — completed matches cached indefinitely; upcoming re-fetch
       each call so the score and lineup update as soon as the match kicks off.
"""

import json
import os
import re

import requests
from tavily import TavilyClient

from utils import _norm

CACHE_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "matches.json")
# Fotmob numeric positionId → readable role abbreviation
_POSITION_MAP: dict[int, str] = {
    11: "GK",
    32: "RB", 33: "CB", 34: "CB", 35: "CB", 36: "LB", 38: "LB", 39: "LB",
    62: "DM", 64: "DM", 65: "DM", 66: "CM", 68: "CM", 80: "CM",
    82: "RM", 83: "AM", 84: "CAM", 85: "AM", 86: "AM", 87: "LM", 88: "LM",
    90: "RW", 91: "LW",
    100: "SS", 115: "ST",
}

FOTMOB_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.fotmob.com/",
}


# ---------- cache ----------

def _load_cache() -> dict:
    if os.path.exists(CACHE_PATH):
        with open(CACHE_PATH, encoding="utf-8") as f:
            return json.load(f)
    return {}


def _save_cache(data: dict) -> None:
    os.makedirs(os.path.dirname(CACHE_PATH), exist_ok=True)
    with open(CACHE_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def _cache_key(team1: str, team2: str) -> str:
    """Canonical key: sorted normalized names joined with _vs_."""
    a, b = sorted([_norm(team1), _norm(team2)])
    return f"{a}_vs_{b}"


# ---------- discovery ----------

def _find_fotmob_url(team1: str, team2: str) -> str | None:
    """Tavily search for the Fotmob match page; returns URL or None."""
    api_key = os.environ.get("TAVILY_API_KEY")
    if not api_key:
        return None
    try:
        client = TavilyClient(api_key=api_key)
        query = f"{team1} vs {team2} 2026 World Cup site:fotmob.com"
        for r in client.search(query, max_results=5).get("results", []):
            url = r.get("url", "")
            # Must be a match detail page, not a team or league overview
            if "fotmob.com/matches/" in url:
                # Drop fragment (#tab=...) and query string — they all return the same HTML
                return url.split("#")[0].split("?")[0]
    except Exception:
        pass
    return None


# ---------- fetch ----------

def _fetch_page_props(url: str) -> dict:
    """Fetch a Fotmob match page and extract props.pageProps from __NEXT_DATA__."""
    resp = requests.get(url, headers=FOTMOB_HEADERS, timeout=20)
    resp.raise_for_status()
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>([^<]+)</script>', resp.text)
    if not m:
        raise ValueError("__NEXT_DATA__ block not found in Fotmob page")
    return json.loads(m.group(1))["props"]["pageProps"]


# ---------- parse helpers ----------

def _player_name(p: dict) -> str:
    """Extract the best available name from a Fotmob player/event object."""
    # Lineup player objects have a plain "name" string (not nested)
    # Event objects have "fullName" at the top level
    return (
        p.get("fullName")
        or p.get("name")
        or p.get("nameStr")
        or ""
    )


def _pos_label(position_id) -> str:
    """Convert a Fotmob numeric positionId to a readable label."""
    try:
        return _POSITION_MAP.get(int(position_id), str(position_id))
    except (TypeError, ValueError):
        return str(position_id) if position_id is not None else ""


def _extract_player(p: dict) -> dict:
    return {
        "name":     _player_name(p),
        "shirt":    p.get("shirtNumber") or p.get("shirt"),
        "position": _pos_label(p.get("positionId") or p.get("role")),
    }


def _extract_lineup(team_data: dict) -> tuple[list, list, str, str]:
    """Returns (starters, bench, formation, coach_name)."""
    starters = [_extract_player(p) for p in team_data.get("starters", [])]
    bench    = [_extract_player(p) for p in team_data.get("subs", [])]

    formation = team_data.get("formation", "")

    # Coach field is a plain dict in Fotmob (not a list)
    coach_raw = team_data.get("coach") or {}
    if isinstance(coach_raw, list):
        coach_raw = coach_raw[0] if coach_raw else {}
    # Coach object has a plain "name" string (not nested)
    coach_name = coach_raw.get("name", "") if isinstance(coach_raw, dict) else str(coach_raw)

    return starters, bench, formation, coach_name


def _extract_events(events_list: list, home_id, away_id) -> list:
    """
    Parse Fotmob event objects into clean dicts.

    Fotmob event field notes (verified against actual __NEXT_DATA__):
    - timeStr: integer minute; overloadTime: added minutes (e.g. 5 for 90+5)
    - isHome: boolean — use this for team side (teamId is absent from most events)
    - fullName / player.name: primary player name
    - Goal events: newScore = [home, away] after goal; goalDescription = readable description
    - Card events: card = "Yellow" / "Red"
    - Substitution events: swap = [{name, id}, {name, id}] where [0]=in, [1]=out
    Administrative events (AddedTime, Half, etc.) are skipped.
    """
    skip_types = {"AddedTime", "Half", "HalfTime", "FullTime", "ExtraTimeHalfTime", "PenaltyShootout"}

    result = []
    for ev in events_list:
        ev_type = ev.get("type") or ev.get("eventType", "")
        if ev_type in skip_types:
            continue

        # timeStr is the display-ready minute: an int for normal time (e.g. 21),
        # or a pre-formatted string for stoppage-time events (e.g. "45 + 6").
        minute = str(ev.get("timeStr") or ev.get("time", "?"))

        # Player: top-level fullName is most reliable; fallback to player.name
        player = ev.get("fullName") or ""
        if not player:
            p_obj = ev.get("player") or {}
            if isinstance(p_obj, dict):
                player = p_obj.get("name", "")

        # Team side: isHome is always present and reliable
        is_home = ev.get("isHome")
        if is_home is True:
            team = "home"
        elif is_home is False:
            team = "away"
        else:
            team = "unknown"

        entry: dict = {
            "minute": minute,
            "type":   ev_type,
            "player": player,
            "team":   team,
        }

        if ev_type == "Goal":
            new_score = ev.get("newScore")  # [home_goals, away_goals] after this goal
            if isinstance(new_score, list) and len(new_score) == 2:
                entry["score"] = f"{new_score[0]}-{new_score[1]}"
            desc = ev.get("goalDescription") or ""
            if desc:
                entry["description"] = desc

        if ev_type == "Card":
            entry["card"] = ev.get("card") or ev.get("cardType", "")

        if ev_type == "Substitution":
            # swap[0] = player coming IN, swap[1] = player going OUT
            swap = ev.get("swap") or []
            entry["player_in"]  = swap[0].get("name", "") if len(swap) > 0 else ""
            entry["player_out"] = swap[1].get("name", "") if len(swap) > 1 else ""
            entry.pop("player", None)  # avoid confusion — swap fields are the source of truth

        result.append(entry)
    return result


def _parse_stat_value(raw) -> float | int | str | None:
    """Convert a Fotmob stat string like '65%', '2.32', '17' to a number where possible."""
    if raw is None:
        return None
    s = str(raw).replace("%", "").strip()
    try:
        return int(s)
    except ValueError:
        pass
    try:
        return float(s)
    except ValueError:
        pass
    return raw  # keep as string if not numeric


def _extract_stats(stats_raw) -> dict:
    """
    Parse Fotmob stats section into {label: {home: val, away: val}}.

    Fotmob stats structure (verified against __NEXT_DATA__):
      stats_raw = {"Periods": {"All": {"stats": [...category groups...]}, ...}}
    Each category group has a nested "stats" list of individual stat items.
    Individual items: {"title": "Ball possession", "stats": [65, 35], ...}
    """
    if not stats_raw:
        return {}

    # Navigate to the "All" period category groups
    if isinstance(stats_raw, dict):
        periods = stats_raw.get("Periods") or {}
        all_period = periods.get("All") or {}
        category_groups = all_period.get("stats", [])
    elif isinstance(stats_raw, list):
        # Fallback: older format was a flat list of periods
        all_period = next((s for s in stats_raw if (s.get("period") or "").lower() == "all"), stats_raw[0] if stats_raw else {})
        category_groups = all_period.get("stats", [])
    else:
        return {}

    # Map Fotmob stat keys to our output keys
    key_map = {
        "BallPossesion":        "possession",    # Fotmob typo — no 's' in middle
        "expected_goals":       "expected_goals",
        "ShotsOnTarget":        "shots_on_target",
        "total_shots":          "shots_total",
        "corners":              "corners",
        "big_chance":           "big_chances",
        "accurate_passes":      "accurate_passes",
        "yellow_cards":         "yellow_cards",
        "Offsides":             "offsides",
    }

    result = {}
    for group in category_groups:
        for stat in group.get("stats", []):
            stat_key = stat.get("key", "")
            mapped = key_map.get(stat_key)
            if not mapped:
                continue
            values = stat.get("stats")
            if isinstance(values, list) and len(values) >= 2 and values[0] is not None:
                result[mapped] = {
                    "home": _parse_stat_value(values[0]),
                    "away": _parse_stat_value(values[1]),
                }

    return result


# ---------- main parser ----------

def _parse_match(pp: dict) -> dict:
    """Convert props.pageProps into a clean match result dict."""
    general = pp.get("general") or {}
    header  = pp.get("header")  or {}
    content = pp.get("content") or {}

    home_team_gen = general.get("homeTeam") or {}
    away_team_gen = general.get("awayTeam") or {}
    home_id   = home_team_gen.get("id")
    away_id   = away_team_gen.get("id")
    home_name = home_team_gen.get("name", "")
    away_name = away_team_gen.get("name", "")

    # Score and status
    status_obj = header.get("status") or {}
    score_str  = status_obj.get("scoreStr", "")
    finished   = bool(status_obj.get("finished") or general.get("finished"))
    started    = bool(status_obj.get("started")  or general.get("started"))

    score: dict = {"home": None, "away": None}
    if score_str and "-" in score_str:
        try:
            h, a = score_str.split("-", 1)
            score = {"home": int(h.strip()), "away": int(a.strip())}
        except (ValueError, AttributeError):
            pass

    status = "finished" if finished else ("in_progress" if started else "not_played")

    # Lineups
    lineup_sec  = content.get("lineup") or {}
    home_lu     = lineup_sec.get("homeTeam") or lineup_sec.get("home") or {}
    away_lu     = lineup_sec.get("awayTeam") or lineup_sec.get("away") or {}
    h_starters, h_bench, h_formation, h_coach = _extract_lineup(home_lu)
    a_starters, a_bench, a_formation, a_coach = _extract_lineup(away_lu)

    # Events from matchFacts
    mf          = content.get("matchFacts") or {}
    events_wrap = mf.get("events") or {}
    if isinstance(events_wrap, dict):
        events_list = events_wrap.get("events", [])
    elif isinstance(events_wrap, list):
        events_list = events_wrap
    else:
        events_list = []
    events = _extract_events(events_list, home_id, away_id)

    # Stats
    stats = _extract_stats(content.get("stats"))

    # Date: matchTimeUTCDate is ISO 8601 ("2026-06-21T22:00:00.000Z"); matchTimeUTC is human-readable
    match_time = general.get("matchTimeUTCDate") or general.get("matchTimeUTC", "")
    date = match_time[:10] if match_time else ""

    return {
        "match_id":       str(general.get("matchId", "")),
        "home_team":      home_name,
        "away_team":      away_name,
        "date":           date,
        "stage":          general.get("leagueName") or general.get("parentLeagueName", ""),
        "score":          score,
        "status":         status,
        "home_formation": h_formation,
        "away_formation": a_formation,
        "home_lineup":    h_starters,
        "home_bench":     h_bench,
        "away_lineup":    a_starters,
        "away_bench":     a_bench,
        "home_coach":     h_coach,
        "away_coach":     a_coach,
        "events":         events,
        "stats":          stats,
        "source":         "Fotmob",
    }


# ---------- public API ----------

def get_match(team1: str, team2: str) -> dict:
    """
    Return match data for the WC 2026 game between team1 and team2.

    Returns score, full lineups with bench, formations, coaches, all match events
    (goals, cards, substitutions with minutes), and aggregate stats (possession, xG,
    shots, corners). Source: Fotmob, scraped via __NEXT_DATA__ JSON embedding.

    Completed matches are cached in data/matches.json.
    Upcoming/live matches re-fetch on every call.
    """
    cache = _load_cache()
    key   = _cache_key(team1, team2)

    # Resolve alias keys (reverse-order keys stored as strings pointing to canonical)
    cached = cache.get(key)
    if isinstance(cached, str):
        cached = cache.get(cached)
    if isinstance(cached, dict) and cached.get("status") == "finished":
        return cached

    # Discover Fotmob URL via Tavily
    url = _find_fotmob_url(team1, team2)
    if not url:
        return {"error": f"No Fotmob match page found for '{team1}' vs '{team2}' at WC 2026."}

    try:
        pp = _fetch_page_props(url)
    except Exception as e:
        return {"error": f"Failed to fetch or parse Fotmob page ({url}): {e}"}

    result = _parse_match(pp)
    result["fotmob_url"] = url

    # Cache finished matches; store reverse-order alias too
    if result.get("status") == "finished":
        cache[key] = result
        rev_key = _cache_key(team2, team1)
        if rev_key != key:
            cache[rev_key] = key
        _save_cache(cache)

    return result
