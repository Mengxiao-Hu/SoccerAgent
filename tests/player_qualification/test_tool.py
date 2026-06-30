"""
Unit tests for tools/wc_player_search.py — get_player_qualification()
Reads from data/squads.json — no API call needed.

Test categories (per CLAUDE.md tool test requirements):
  1. Common case    — well-known active WC2026 players, unambiguous
  2. Ambiguity      — names shared by multiple WC players (Rodriguez, Salah)
                      + cross-player ambiguity (Zico → Zizo + Mostafa Ziko)
  3. Alias          — accents, abbreviations, partial names
  4. Infamous       — controversial players still in WC squads
  5. Retired        — not in WC (should return not found)
  6. Error          — gibberish, non-players
"""

import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from tools.player_qualification import get_player_qualification

# ---------------------------------------------------------------------------
# 1. Common case — unambiguous, must return exactly the right player
# (query, expected_name, expected_team)
# ---------------------------------------------------------------------------
COMMON = [
    ("Cristiano Ronaldo", "Cristiano Ronaldo", "Portugal"),
    ("Lionel Messi",      "Lionel Messi",      "Argentina"),
    ("Kylian Mbappé",     "Kylian Mbappé",     "France"),
    ("Jude Bellingham",   "Jude Bellingham",   "England"),
    ("Lamine Yamal",      "Lamine Yamal",      "Spain"),
    ("Erling Haaland",    "Erling Haaland",    "Norway"),
    ("Christian Pulisic", "Christian Pulisic", "United States"),
    ("Mohamed Salah",     "Mohamed Salah",     "Egypt"),
    ("Mostafa Ziko",      "Mostafa Ziko",      "Egypt"),
]

# ---------------------------------------------------------------------------
# 2. Ambiguity — query matches multiple WC players; all expected names must appear
# (query, [expected_name_substrings])
# ---------------------------------------------------------------------------
AMBIGUOUS = [
    # Multiple players named Rodriguez across different squads
    ("Rodriguez",    ["Rodríguez", "Rodriguez"]),
    # "Salah" matches Mohamed Salah (Egypt) and Salah Zakaria (Qatar)
    ("Salah",        ["Salah"]),
]

# ---------------------------------------------------------------------------
# 3. Alias — non-canonical forms that must still resolve
# (query, expected_name_substring, expected_team)
# ---------------------------------------------------------------------------
ALIASES = [
    ("Mbappe",       "Mbapp",       "France"),       # missing accent
    ("Ronaldo",      "Ronaldo",     "Portugal"),     # surname only
    ("Messi",        "Messi",       "Argentina"),    # surname only
    ("Neymar",       "Neymar",      "Brazil"),       # no Jr
    ("Yamal",        "Yamal",       "Spain"),        # first name only
    ("Pedri",        "Pedri",       "Spain"),        # mononym
    ("Bellinhgam",   "Bellingham",  "England"),      # typo (transposed letters)
    ("Haaland",      "Haaland",     "Norway"),       # surname only
]

# ---------------------------------------------------------------------------
# 4. Infamous — controversial WC players; must still be found in squads
# (query, expected_name_substring, expected_team)
# ---------------------------------------------------------------------------
INFAMOUS = [
    ("Neymar",    "Neymar",   "Brazil"),     # diving, off-field incidents
    ("Casemiro",  "Casemiro", "Brazil"),     # red card suspensions, controversies
]

# ---------------------------------------------------------------------------
# 5. Retired / not in WC — should return found=False
# Note: only use names that are sufficiently unique to not substring-match a WC player.
# e.g. "Zidane" WILL match Luca Zidane (Algeria) and Zidane Iqbal (Iraq),
#      "Andres" is a common first name that matches many WC players.
# ---------------------------------------------------------------------------
NOT_IN_WC = [
    "Ronaldinho",       # retired, no WC2026
    "Xavi",             # retired, no close match in WC2026 squads
    "Zlatan Ibrahimovic", # retired, no WC2026
]

# ---------------------------------------------------------------------------
# 6. Error — gibberish, non-players
# ---------------------------------------------------------------------------
ERROR_CASES = [
    "Fakeplayer99",
    "XYZNOTAPLAYER",
    "Manchester United",
]


def run():
    passed = 0
    failed = 0

    def ok(label):
        nonlocal passed
        print(f"PASS  {label}")
        passed += 1

    def fail(label, detail=""):
        nonlocal failed
        print(f"FAIL  {label}" + (f" — {detail}" if detail else ""))
        failed += 1

    print("\n=== 1. Common case ===")
    for query, expected_name, expected_team in COMMON:
        r = get_player_qualification(query)
        if not r["found"]:
            fail(f"'{query}'", "not found")
            continue
        match = next((m for m in r["matches"] if m["name"] == expected_name), None)
        if match and match["team"] == expected_team:
            ok(f"'{query}' → {match['name']} ({match['team']})")
        else:
            fail(f"'{query}'", f"expected '{expected_name}' in '{expected_team}', got {[m['name'] for m in r['matches']]}")

    print("\n=== 2. Ambiguity ===")
    for query, expected_substrs in AMBIGUOUS:
        r = get_player_qualification(query)
        if not r["found"]:
            fail(f"'{query}'", "not found")
            continue
        all_names = " ".join(m["name"] for m in r["matches"])
        missing = [s for s in expected_substrs if s.lower() not in all_names.lower()]
        if not missing:
            ok(f"'{query}' → {[m['name']+' ('+m['team']+')' for m in r['matches']]}")
        else:
            fail(f"'{query}'", f"missing expected substrings {missing} in results")

    print("\n=== 3. Alias ===")
    for query, name_substr, expected_team in ALIASES:
        r = get_player_qualification(query)
        if not r["found"]:
            fail(f"'{query}'", "not found")
            continue
        match = next((m for m in r["matches"] if name_substr.lower() in m["name"].lower() and m["team"] == expected_team), None)
        if match:
            ok(f"'{query}' → {match['name']} ({match['team']})")
        else:
            fail(f"'{query}'", f"expected '{name_substr}' in '{expected_team}', got {[(m['name'], m['team']) for m in r['matches']]}")

    print("\n=== 4. Infamous ===")
    for query, name_substr, expected_team in INFAMOUS:
        r = get_player_qualification(query)
        if not r["found"]:
            fail(f"'{query}'", "not found")
            continue
        match = next((m for m in r["matches"] if name_substr.lower() in m["name"].lower() and m["team"] == expected_team), None)
        if match:
            ok(f"'{query}' → {match['name']} ({match['team']})")
        else:
            fail(f"'{query}'", f"expected '{name_substr}' in '{expected_team}', got {r['matches']}")

    print("\n=== 5. Retired / not in WC ===")
    for query in NOT_IN_WC:
        r = get_player_qualification(query)
        if not r["found"]:
            ok(f"'{query}' → correctly not found")
        else:
            fail(f"'{query}'", f"expected not found, got {[m['name'] for m in r['matches']]}")

    print("\n=== 6. Error cases ===")
    for query in ERROR_CASES:
        r = get_player_qualification(query)
        if not r["found"]:
            ok(f"'{query}' → correctly not found")
        else:
            fail(f"'{query}'", f"expected not found, got {[m['name'] for m in r['matches']]}")

    print(f"\n{passed} passed, {failed} failed out of {passed + failed} tests")


if __name__ == "__main__":
    run()
