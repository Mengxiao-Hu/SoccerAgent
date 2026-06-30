"""
Unit tests for tools/squad.py — get_team_squad()
Covers all 48 WC2026 teams, known aliases, and error cases.
No agent or LLM involved — tests the tool function directly.
"""

import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from dotenv import load_dotenv
load_dotenv()

from tools.team_squad import get_team_squad

# ---------------------------------------------------------------------------
# All 48 teams by canonical ESPN name — every squad must have exactly 26 players
# ---------------------------------------------------------------------------
ALL_48 = [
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

# ---------------------------------------------------------------------------
# Aliases — user-supplied variants that must return a valid squad
# (input, expected team name in response)
# ---------------------------------------------------------------------------
ALIASES = [
    ("Turkey",      "Turkey"),
    ("Turkiye",     "Turkey"),
    ("Türkiye",     "Turkey"),
    ("USA",         "United States"),
    ("Korea",       "South Korea"),
    ("DR Congo",    "Congo DR"),
    ("DRC",         "Congo DR"),
    ("Bosnia",      "Bosnia-Herzegovina"),
    ("Cape Verde",  "Cape Verde Islands"),
    ("Curacao",     "Curaçao"),
]

# ---------------------------------------------------------------------------
# Known players — spot-check that specific players appear in their team's squad
# (team_input, player_name_as_stored_in_api)
# ---------------------------------------------------------------------------
KNOWN_PLAYERS = [
    ("Portugal",        "Cristiano Ronaldo"),
    ("Argentina",       "Lionel Messi"),
    ("United States",   "Christian Pulisic"),
    ("Germany",         "Manuel Neuer"),
    ("Spain",           "Lamine Yamal"),
    ("Brazil",          "Vinicius Junior"),
    ("France",          "Kylian Mbappé"),
    ("England",         "Jude Bellingham"),
]

# ---------------------------------------------------------------------------
# Error cases — not in WC or not a country
# ---------------------------------------------------------------------------
ERROR_CASES = [
    "China", "Russia", "India", "Nigeria",
    "Manchester", "Wakanda", "Real Madrid",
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

    print("\n=== All 48 teams — 26 players each ===")
    for name in ALL_48:
        r = get_team_squad(name)
        if "error" in r:
            fail(f"'{name}'", r["error"])
        elif r.get("player_count") != 26:
            fail(f"'{name}'", f"expected 26 players, got {r.get('player_count')}")
        else:
            ok(f"'{name}' → {r['player_count']} players, coach: {r['coach']}")

    print("\n=== Aliases ===")
    for inp, expected_team in ALIASES:
        r = get_team_squad(inp)
        if "error" in r:
            fail(f"'{inp}'", r["error"])
        elif r.get("team") != expected_team:
            fail(f"'{inp}'", f"expected team='{expected_team}', got '{r.get('team')}'")
        elif r.get("player_count") != 26:
            fail(f"'{inp}'", f"expected 26 players, got {r.get('player_count')}")
        else:
            ok(f"'{inp}' → {r['team']}, {r['player_count']} players")

    print("\n=== Known players ===")
    for team_input, player_name in KNOWN_PLAYERS:
        r = get_team_squad(team_input)
        if "error" in r:
            fail(f"'{team_input}' / '{player_name}'", r["error"])
        else:
            squad_names = [p["name"] for p in r.get("squad", [])]
            if player_name in squad_names:
                ok(f"'{player_name}' found in {r['team']}")
            else:
                fail(f"'{player_name}' not found in {r['team']}", f"squad: {squad_names}")

    print("\n=== Error cases ===")
    for name in ERROR_CASES:
        r = get_team_squad(name)
        if "error" in r:
            ok(f"'{name}' → correctly returned error")
        else:
            fail(f"'{name}'", f"expected error, got squad for '{r.get('team')}'")

    print(f"\n{passed} passed, {failed} failed out of {passed + failed} tests")


if __name__ == "__main__":
    run()
