"""
Tool: get_player_qualification(player_name)
Searches all 48 WC2026 squads for a player by name.
Reads from the locally cached data/squads.json — no API call needed.

Matching strategy (in order):
  1. Exact full-name match (accent-insensitive)
  2. Substring match — query contained in player name or vice versa
  3. Word-level fuzzy match — any word in query fuzzy-matches any word in player name
     (handles typos like "Zico" → "Ziko", "Mbappe" → "Mbappé")

Returns all matches so the agent can surface ambiguity rather than silently picking one.
"""

import json
import os
from utils import _norm

DATA_FILE = os.path.join(os.path.dirname(__file__), "../data/squads.json")

PLAYING_POSITIONS = {"Goalkeeper", "Defence", "Midfield", "Offence"}



def _edit_distance(a: str, b: str) -> int:
    """Levenshtein edit distance between two strings."""
    if len(a) < len(b):
        a, b = b, a
    if not b:
        return len(a)
    row = list(range(len(b) + 1))
    for ch in a:
        new_row = [row[0] + 1]
        for j, d in enumerate(b):
            new_row.append(min(row[j + 1] + 1, new_row[-1] + 1, row[j] + (ch != d)))
        row = new_row
    return row[-1]


def _max_edits(word_len: int) -> int:
    """
    Maximum allowed edit distance for a word of given length.
    Short words require near-exact match; longer words allow more typos.
    """
    if word_len <= 3:
        return 0   # 'el', 'de', etc. — must be exact
    if word_len <= 6:
        return 1   # 'zico'→'ziko' ✓, 'zico'→'zion' ✗ (2 edits)
    if word_len <= 9:
        return 2   # 'bellingham'→'bellinghame' ✓
    return 3       # 'roderiques'→'rodriguez' ✓ (3 edits across 10 chars)


def _word_fuzzy_match(query_norm: str, name_norm: str) -> bool:
    """
    Return True if any word in query matches any word in name within _max_edits(len).
    Two guards before comparing edit distance:
      1. First 2 chars must match — blocks 'zico'→'nico' (prefix 'ni' ≠ 'zi')
      2. Word lengths must be within 2 of each other — blocks 'ronaldinho'→'ronaldo'
         (3 char length diff, clearly different words, not a typo)
    """
    q_words = query_norm.split()
    n_words = name_norm.split()
    return any(
        qw[:2] == nw[:2]
        and abs(len(qw) - len(nw)) <= 2
        and _edit_distance(qw, nw) <= _max_edits(max(len(qw), len(nw)))
        for qw in q_words
        for nw in n_words
    )


def _load_players() -> list[dict]:
    """Load all WC players from cache, filtering out non-playing staff."""
    with open(DATA_FILE) as f:
        teams = json.load(f)

    players = []
    for team in teams:
        for p in team.get("squad", []):
            if p.get("position") not in PLAYING_POSITIONS:
                continue
            players.append({
                "name":          p["name"],
                "team":          team["name"],
                "position":      p["position"],
                "date_of_birth": p.get("dateOfBirth"),
            })
    return players


def get_player_qualification(player_name: str) -> dict:
    """
    Search all WC2026 squads for players whose name matches the query.

    Returns:
      {found: True,  matches: [{name, team, position, date_of_birth}]}  — one or more hits
      {found: False, query: str}                                          — no match
    """
    query_norm = _norm(player_name)
    players = _load_players()

    exact    = []  # full name exact match (accent-insensitive)
    substring = [] # query substring of name or name substring of query
    fuzzy    = []  # word-level fuzzy match

    for p in players:
        name_norm = _norm(p["name"])

        if query_norm == name_norm:
            exact.append(p)
        elif query_norm in name_norm or name_norm in query_norm:
            substring.append(p)
        elif _word_fuzzy_match(query_norm, name_norm):
            fuzzy.append(p)

    # Return the highest-confidence tier that has results
    matches = exact or substring or fuzzy

    if not matches:
        return {"found": False, "query": player_name}

    return {"found": True, "matches": matches}
