"""
Unit tests for tools/teams.py — get_team_qualification()
Covers all 48 WC2026 teams, known aliases, typos, ambiguous inputs, and error cases.
No agent or LLM involved — tests the tool function directly.
"""

import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from tools.team_qualification import get_team_qualification

# ---------------------------------------------------------------------------
# All 48 canonical team names — must all return True with exact matched_name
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
# Known aliases — common user-supplied variants that must resolve to True
# (input, expected_matched_name)
# ---------------------------------------------------------------------------
ALIASES = [
    ("Turkey",              "Türkiye"),
    ("turkey",              "Türkiye"),
    ("Turkiye",             "Türkiye"),
    ("USA",                 "United States"),
    ("usa",                 "United States"),
    ("US",                  "United States"),
    ("Korea",               "South Korea"),
    ("south korea",         "South Korea"),
    ("Korea Republic",      "South Korea"),
    ("DR Congo",            "Congo DR"),
    ("DRC",                 "Congo DR"),
    ("Ivory Coast",         "Ivory Coast"),
    ("Bosnia",              "Bosnia-Herzegovina"),
    ("Bosnia Herzegovina",  "Bosnia-Herzegovina"),
    ("Curacao",             "Curaçao"),
    ("Cape Verde",          "Cape Verde"),
    ("Saudi Arabia",        "Saudi Arabia"),
    ("South Africa",        "South Africa"),
    ("New Zealand",         "New Zealand"),
]

# ---------------------------------------------------------------------------
# Case variants — exact names in different cases
# ---------------------------------------------------------------------------
CASE_VARIANTS = [
    ("spain",           "Spain"),
    ("BRAZIL",          "Brazil"),
    ("france",          "France"),
    ("GERMANY",         "Germany"),
    ("south korea",     "South Korea"),
    ("congo dr",        "Congo DR"),
]

# ---------------------------------------------------------------------------
# Typos — tool should return in_world_cup=None with correct candidate
# (input, expected candidate in candidates list)
# ---------------------------------------------------------------------------
TYPOS = [
    ("Spane",       "Spain"),
    ("Portugul",    "Portugal"),
    ("Turky",       "Türkiye"),
    ("Kongo",       "Congo DR"),
    ("Mexiko",      "Mexico"),
    ("Argantina",   "Argentina"),
    ("Brasilia",    "Brazil"),
    ("Fronce",      "France"),
    ("Germeny",     "Germany"),
    ("Ingland",     "England"),
]

# ---------------------------------------------------------------------------
# Ambiguous inputs — tool returns candidates, not a confident True
# (input, expected candidates that should appear)
# ---------------------------------------------------------------------------
AMBIGUOUS = [
    ("Congo", ["Congo DR"]),  # two Congos exist; tool surfaces Congo DR as candidate
]

# ---------------------------------------------------------------------------
# Error cases — not in WC or not a country, tool returns in_world_cup=None
# ---------------------------------------------------------------------------
NOT_IN_WC = [
    "China", "Russia", "India", "Nigeria", "Romania",
    "Indonesia", "Pakistan", "Ukraine",
]

NOT_A_COUNTRY = [
    "Manchester", "Wakanda", "Real Madrid", "Barcelona", "FIFA",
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

    print("\n=== All 48 canonical team names ===")
    for name in ALL_48:
        r = get_team_qualification(name)
        if r.get("in_world_cup") is True and r.get("matched_name") == name:
            ok(f"'{name}'")
        else:
            fail(f"'{name}'", str(r))

    print("\n=== Aliases ===")
    for inp, expected_match in ALIASES:
        r = get_team_qualification(inp)
        if r.get("in_world_cup") is True and r.get("matched_name") == expected_match:
            ok(f"'{inp}' → '{expected_match}'")
        else:
            fail(f"'{inp}'", f"expected matched_name='{expected_match}', got {r}")

    print("\n=== Case variants ===")
    for inp, expected_match in CASE_VARIANTS:
        r = get_team_qualification(inp)
        if r.get("in_world_cup") is True and r.get("matched_name") == expected_match:
            ok(f"'{inp}' → '{expected_match}'")
        else:
            fail(f"'{inp}'", str(r))

    print("\n=== Typos (expect in_world_cup=None, correct candidate) ===")
    for inp, expected_candidate in TYPOS:
        r = get_team_qualification(inp)
        candidates = r.get("candidates", [])
        if r.get("in_world_cup") is None and expected_candidate in candidates:
            ok(f"'{inp}' → candidate '{expected_candidate}'")
        else:
            fail(f"'{inp}'", f"expected candidate '{expected_candidate}', got {r}")

    print("\n=== Ambiguous inputs ===")
    for inp, expected_candidates in AMBIGUOUS:
        r = get_team_qualification(inp)
        candidates = r.get("candidates", [])
        missing = [c for c in expected_candidates if c not in candidates]
        if r.get("in_world_cup") is None and not missing:
            ok(f"'{inp}' → candidates include {expected_candidates}")
        else:
            fail(f"'{inp}'", f"missing candidates {missing}, got {r}")

    print("\n=== Not in WC ===")
    for name in NOT_IN_WC:
        r = get_team_qualification(name)
        if r.get("in_world_cup") is None:
            ok(f"'{name}'")
        else:
            fail(f"'{name}'", str(r))

    print("\n=== Not a country ===")
    for name in NOT_A_COUNTRY:
        r = get_team_qualification(name)
        if r.get("in_world_cup") is None:
            ok(f"'{name}'")
        else:
            fail(f"'{name}'", str(r))

    print(f"\n{passed} passed, {failed} failed out of {passed + failed} tests")


if __name__ == "__main__":
    run()
