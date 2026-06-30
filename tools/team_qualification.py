import difflib
from utils import _norm

# The 48 teams participating in the 2026 FIFA World Cup group stage.
# Static — does not change once the tournament begins.
WC2026_TEAMS = [
    "Algeria", "Argentina", "Australia", "Austria", "Belgium",
    "Bosnia-Herzegovina", "Brazil", "Canada", "Cape Verde", "Colombia",
    "Congo DR", "Croatia", "Curaçao", "Czechia", "Ecuador", "Egypt",
    "England", "France", "Germany", "Ghana", "Haiti", "Iran", "Iraq",
    "Ivory Coast", "Japan", "Jordan", "Mexico", "Morocco", "Netherlands",
    "New Zealand", "Norway", "Panama", "Paraguay", "Portugal", "Qatar",
    "Saudi Arabia", "Scotland", "Senegal", "South Africa", "South Korea",
    "Spain", "Sweden", "Switzerland", "Tunisia", "Türkiye",
    "United States", "Uruguay", "Uzbekistan",
]

# Unambiguous aliases: user-supplied variant → canonical ESPN name.
# These resolve directly to True without needing agent disambiguation.
_ALIASES = {
    "turkey": "Türkiye",
    "turkiye": "Türkiye",
    "usa": "United States",
    "us": "United States",
    "united states of america": "United States",
    "dr congo": "Congo DR",
    "drc": "Congo DR",
    "democratic republic of congo": "Congo DR",
    "democratic republic of the congo": "Congo DR",
    "korea": "South Korea",
    "south korea": "South Korea",
    "korea republic": "South Korea",
    "ivory coast": "Ivory Coast",
    "cote d'ivoire": "Ivory Coast",
    "bosnia": "Bosnia-Herzegovina",
    "bosnia herzegovina": "Bosnia-Herzegovina",
    "curacao": "Curaçao",
    "cape verde": "Cape Verde",
    "saudi arabia": "Saudi Arabia",
    "south africa": "South Africa",
    "new zealand": "New Zealand",
}



def _close_matches(query: str, n: int = 3) -> list[str]:
    """
    Return up to n candidate team names that closely match the query.
    Matches against both full name and individual words so 'kongo' surfaces 'Congo DR'
    via the word 'congo'.
    """
    normed_query = _norm(query)
    scores = {}
    for team in WC2026_TEAMS:
        candidates = [_norm(team)] + _norm(team).split()
        best = max(difflib.SequenceMatcher(None, normed_query, c).ratio() for c in candidates)
        scores[team] = best

    threshold = 0.7
    ranked = sorted((t for t in WC2026_TEAMS if scores[t] >= threshold),
                    key=lambda t: scores[t], reverse=True)
    return ranked[:n]


def get_team_qualification(team_name: str) -> dict:
    """
    Check whether a team is one of the 48 WC 2026 participants.

    Resolution order:
    1. Alias table — unambiguous common variants (Turkey, USA, DR Congo…) → True immediately
    2. Exact match (case- and accent-insensitive) → True immediately
    3. Close candidates (fuzzy) → returns candidates list for agent to disambiguate
    4. No match → empty candidates
    """
    query = _norm(team_name)

    # 1. Alias table — these are unambiguous, resolve directly
    canonical = _ALIASES.get(query)
    if canonical:
        return {"in_world_cup": True, "matched_name": canonical}

    # 2. Exact match
    for team in WC2026_TEAMS:
        if query == _norm(team):
            return {"in_world_cup": True, "matched_name": team}

    # 3 & 4. Fuzzy candidates — let the agent reason about which one the user meant
    candidates = _close_matches(team_name)
    return {
        "in_world_cup": None,
        "queried": team_name,
        "candidates": candidates,
    }
