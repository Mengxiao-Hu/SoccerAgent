"""
Tool: get_team_squad(team_name)
Returns the 26-player World Cup squad for a team from football-data.org.
Caches the full response (all 48 teams) in data/squads.json to avoid
repeated API calls — the squad list is static once the tournament begins.
"""

import json
import os
import requests
from utils import _norm

DATA_FILE = os.path.join(os.path.dirname(__file__), "../data/squads.json")
FD_BASE = "https://api.football-data.org/v4"


# Maps common user variants to the name football-data.org uses.
_ALIASES = {
    "usa": "United States",
    "us": "United States",
    "turkey": "Turkey",
    "turkiye": "Turkey",
    "türkiye": "Turkey",
    "korea": "South Korea",
    "dr congo": "Congo DR",
    "drc": "Congo DR",
    "bosnia": "Bosnia-Herzegovina",
    "ivory coast": "Ivory Coast",
    "cape verde": "Cape Verde Islands",
    "curacao": "Curaçao",
}


def _fetch_and_cache() -> list[dict]:
    """
    Fetch all WC 2026 team squads from football-data.org and write to cache.
    Called once — subsequent lookups read from data/squads.json.
    """
    key = os.environ.get("FOOTBALL_DATA_KEY", "")
    r = requests.get(
        f"{FD_BASE}/competitions/WC/teams",
        headers={"X-Auth-Token": key},
        timeout=10,
    )
    r.raise_for_status()
    teams = r.json().get("teams", [])

    os.makedirs(os.path.dirname(DATA_FILE), exist_ok=True)
    with open(DATA_FILE, "w") as f:
        json.dump(teams, f, indent=2, ensure_ascii=False)
    return teams


def _load_teams() -> list[dict]:
    """Return cached squad data, fetching from API if cache doesn't exist."""
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE) as f:
            return json.load(f)
    return _fetch_and_cache()


def _find_team(team_name: str, teams: list[dict]) -> dict | None:
    """
    Find a team in the football-data.org list by normalized name match.
    Handles differences like 'Türkiye' vs 'Turkey', 'Cape Verde' vs 'Cape Verde Islands'.
    """
    query = _norm(team_name)
    for team in teams:
        fd_name = _norm(team["name"])
        # Match if either name is a substring of the other
        if query == fd_name or query in fd_name or fd_name in query:
            return team
    return None


def get_team_squad(team_name: str) -> dict:
    """
    Return the 26-player WC squad for a team.
    Each player has: name, position (Goalkeeper/Defence/Midfield/Offence), date_of_birth.
    Returns an error dict if the team is not found.
    """
    # Resolve alias before lookup
    team_name = _ALIASES.get(_norm(team_name), team_name)
    teams = _load_teams()
    team = _find_team(team_name, teams)

    if not team:
        return {"error": f"Team '{team_name}' not found in football-data.org WC squads."}

    # Filter to playing positions only — the API sometimes includes coaching staff
    # (e.g. position="Coach") in the squad array.
    PLAYING_POSITIONS = {"Goalkeeper", "Defence", "Midfield", "Offence"}
    players = [
        {
            "name": p["name"],
            "position": p["position"],
            "date_of_birth": p["dateOfBirth"],
        }
        for p in team.get("squad", [])
        if p.get("position") in PLAYING_POSITIONS
    ]

    return {
        "team": team["name"],
        "coach": team.get("coach", {}).get("name"),
        "player_count": len(players),
        "squad": players,
    }
