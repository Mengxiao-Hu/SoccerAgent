"""
Tool: get_player_profile(player_name, team_name, player_id)

Returns full Transfermarkt data for a player: market value (current + history),
club, contract, position, nationality, transfers, injuries, and achievements.

Search chain (when player_name + team_name are given):
  1. squads.json — if a Transfermarkt ID is already stored, fetch directly.
  2. TM API — search name variants, validate candidates against squad nationality + age.
  3. Tavily — web search fallback when TM API finds no valid match.
  4. On success at steps 2–3, persist the TM entry (id + name) into squads.json.

When only player_name is given (no team context), returns a single result if
unambiguous or a candidates list so the caller can disambiguate.
"""

import json
import os
import re
import threading

import requests
from tavily import TavilyClient

from utils import _norm

TM_API = "http://localhost:8000"
SQUADS_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "squads.json")
_squads_lock = threading.Lock()


# ---------- squads.json helpers ----------

def _load_squads() -> list:
    with _squads_lock, open(SQUADS_PATH, encoding="utf-8") as f:
        return json.load(f)


def _save_squads(data: list) -> None:
    # Caller must hold _squads_lock before calling this.
    with open(SQUADS_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def _lookup_squad_player(player_name: str, team_name: str) -> dict | None:
    """Return the squad player entry for (player_name, team_name), or None."""
    norm_player = _norm(player_name)
    norm_team = _norm(team_name)

    for team in _load_squads():
        t_name = _norm(team.get("name", ""))
        t_area = _norm(team.get("area", {}).get("name", ""))
        if norm_team not in t_name and norm_team not in t_area:
            continue
        for player in team.get("squad", []):
            if _norm(player.get("name", "")) == norm_player:
                return player

    return None


def _store_tm_entry(player_name: str, team_name: str, tm_id: str, tm_name: str) -> None:
    """Persist Transfermarkt id + name into the matching squad player entry."""
    norm_player = _norm(player_name)
    norm_team = _norm(team_name)

    with _squads_lock:
        squads = json.load(open(SQUADS_PATH, encoding="utf-8"))
        for team in squads:
            t_name = _norm(team.get("name", ""))
            t_area = _norm(team.get("area", {}).get("name", ""))
            if norm_team not in t_name and norm_team not in t_area:
                continue
            for player in team.get("squad", []):
                if _norm(player.get("name", "")) == norm_player:
                    player["transfermarkt"] = {"id": tm_id, "name": tm_name}
                    _save_squads(squads)
                    return


# ---------- TM API helpers ----------

def _get(path: str) -> dict:
    r = requests.get(f"{TM_API}{path}", timeout=10)
    r.raise_for_status()
    return r.json()


def _search(term: str) -> list[dict]:
    try:
        return _get(f"/players/search/{requests.utils.quote(term)}").get("results", [])
    except requests.RequestException:
        return []


def _name_variants(name: str) -> list[str]:
    """Return search variants: original, accent-stripped, dot-stripped, both."""
    seen, variants = set(), []
    for candidate in [name, _norm(name), re.sub(r"\.", "", name).strip(), _norm(re.sub(r"\.", "", name))]:
        if candidate and candidate not in seen:
            seen.add(candidate)
            variants.append(candidate)
    return variants


def _validate_candidate(candidate: dict, squad_player: dict) -> bool:
    """True if TM candidate nationality and age match the known squad player."""
    cand_nats = [n.lower() for n in candidate.get("nationalities", [])]
    squad_nat = squad_player.get("nationality", "").lower()
    if not any(squad_nat in n or n in squad_nat for n in cand_nats):
        return False

    dob = squad_player.get("dateOfBirth", "")
    if dob:
        birth_year, birth_month = int(dob[:4]), int(dob[5:7])
        expected_age = 2026 - birth_year
        if birth_month > 6:
            expected_age -= 1
        cand_age = candidate.get("age")
        if cand_age is not None and abs(cand_age - expected_age) > 1:
            return False

    return True


def _candidate(r: dict) -> dict:
    return {
        "id":            r["id"],
        "name":          r["name"],
        "age":           r.get("age"),
        "club":          r.get("club", {}).get("name"),
        "nationalities": r.get("nationalities", []),
        "market_value":  _format_value(r.get("marketValue")),
    }


def _search_tm(player_name: str, squad_player: dict | None) -> str | dict | None:
    """
    Try TM API with name variants.
    - With squad context: validates candidates, returns ID on single hit.
    - Without squad context: returns ID if unambiguous, else candidates dict.
    Returns None if all variants exhausted with no result.
    """
    for variant in _name_variants(player_name):
        results = _search(variant)
        if not results:
            continue

        norm_v = _norm(variant)
        exact = [r for r in results if _norm(r.get("name", "")) == norm_v]
        pool = exact if exact else results[:5]

        if squad_player:
            hits = [r for r in pool if _validate_candidate(r, squad_player)]
            if len(hits) == 1:
                return str(hits[0]["id"])
        else:
            if len(pool) == 1:
                return str(pool[0]["id"])
            return {"error": "ambiguous", "query": player_name, "candidates": [_candidate(r) for r in pool]}

    return None


def _search_tavily(player_name: str, team_name: str) -> str | None:
    """Tavily fallback: search for player's Transfermarkt page and extract the player ID."""
    api_key = os.environ.get("TAVILY_API_KEY")
    if not api_key:
        return None
    try:
        query = f"{player_name} {team_name} 2026 world cup transfermarkt"
        client = TavilyClient(api_key=api_key)
        for r in client.search(query, max_results=5).get("results", []):
            m = re.search(r"transfermarkt\.[a-z.]+/.+/spieler/(\d+)", r.get("url", ""))
            if m:
                return m.group(1)
    except Exception:
        pass
    return None


# ---------- profile builder ----------

def _format_value(euros: int | None) -> str | None:
    if euros is None:
        return None
    if euros >= 1_000_000:
        return f"€{euros / 1_000_000:.1f}m"
    if euros >= 1_000:
        return f"€{euros / 1_000:.0f}k"
    return f"€{euros}"


def _build_result(player_id: str, name_hint: str = "") -> dict:
    """Fetch all detail endpoints sequentially and merge into a single response dict.
    Sequential rather than parallel because the agent already runs multiple player
    lookups concurrently; inner parallelism would multiply TM API requests and hit
    the rate limit (e.g. 6 players × 5 endpoints = 30 simultaneous requests).
    """
    endpoints = {
        "profile":      f"/players/{player_id}/profile",
        "market_value": f"/players/{player_id}/market_value",
        "transfers":    f"/players/{player_id}/transfers",
        "achievements": f"/players/{player_id}/achievements",
        "injuries":     f"/players/{player_id}/injuries",
    }
    fetched = {}
    for key, path in endpoints.items():
        try:
            fetched[key] = _get(path)
        except Exception:
            fetched[key] = {}

    profile   = fetched.get("profile", {})
    mv_data   = fetched.get("market_value", {})
    transfers = fetched.get("transfers", {})
    achiev    = fetched.get("achievements", {})
    inj_data  = fetched.get("injuries", {})

    club_raw     = profile.get("club") or {}
    position_raw = profile.get("position") or {}

    mv_history = [
        {
            "date":         e.get("date"),
            "age":          e.get("age"),
            "club":         e.get("clubName"),
            "market_value": _format_value(e.get("marketValue")),
        }
        for e in mv_data.get("marketValueHistory", [])
    ]

    transfer_list = [
        {
            "from":         t.get("clubFrom", {}).get("name"),
            "to":           t.get("clubTo", {}).get("name"),
            "date":         t.get("date"),
            "season":       t.get("season"),
            "market_value": _format_value(t.get("marketValue")),
        }
        for t in transfers.get("transfers", [])
    ]

    injury_list = [
        {
            "season":       inj.get("season"),
            "injury":       inj.get("injury"),
            "from":         inj.get("fromDate"),
            "until":        inj.get("untilDate"),
            "days":         inj.get("days"),
            "games_missed": inj.get("gamesMissed"),
        }
        for inj in inj_data.get("injuries", [])
    ]

    achievement_list = [
        {"title": a.get("title"), "count": a.get("count")}
        for a in achiev.get("achievements", [])
    ]

    return {
        "name":                 profile.get("name") or name_hint,
        "nationality":          profile.get("citizenship") or [],
        "position":             position_raw.get("main"),
        "market_value":         _format_value(profile.get("marketValue")),
        "market_value_history": mv_history,
        "club":                 club_raw.get("name"),
        "contract_expires":     club_raw.get("contractExpires"),
        "transfers":            transfer_list,
        "injuries":             injury_list,
        "achievements":         achievement_list,
        "transfermarkt_id":     player_id,
        "source":               "Transfermarkt",
    }


# ---------- public API ----------

def get_player_profile(player_name: str = None, player_id: str = None, team_name: str = None) -> dict:
    """
    Return full Transfermarkt profile for a player.

    player_id  — skip search, fetch directly by Transfermarkt ID.
    player_name + team_name — full search chain: squads.json → TM API → Tavily.
    player_name only — TM search; returns profile if unambiguous, candidates if not.
    """
    if player_id:
        try:
            return _build_result(player_id, name_hint=player_name or "")
        except requests.RequestException as e:
            return {"error": f"Transfermarkt API unavailable: {e}"}

    if not player_name:
        return {"error": "player_name or player_id required"}

    # With team context: check squads.json for a stored TM ID
    squad_player = _lookup_squad_player(player_name, team_name) if team_name else None

    if squad_player:
        tm = squad_player.get("transfermarkt") or {}
        if tm.get("id"):
            try:
                return _build_result(tm["id"], name_hint=tm.get("name") or player_name)
            except requests.RequestException as e:
                return {"error": f"Transfermarkt API unavailable: {e}"}

    # Search TM API with name variants
    found = _search_tm(player_name, squad_player)

    # Candidates returned (no squad context, ambiguous result) — surface to caller
    if isinstance(found, dict):
        return found

    # Tavily fallback (only when we have team context for a targeted query)
    if found is None and team_name:
        found = _search_tavily(player_name, team_name)

    if found is None:
        return {"error": f"No Transfermarkt profile found for '{player_name}'."}

    try:
        result = _build_result(found, name_hint=player_name)
    except requests.RequestException as e:
        return {"error": f"Transfermarkt API unavailable: {e}"}

    if team_name:
        _store_tm_entry(player_name, team_name, found, result.get("name") or player_name)

    return result
