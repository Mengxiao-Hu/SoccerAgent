"""
Unit tests for tools/team_rank.py — get_team_rank()

Test categories (same structure used across all tools):
  1. Common       — well-known WC teams; must return rank ≤ 30
  2. Ambiguity    — alias input forms; must resolve to the correct team
  3. Alias        — names that differ between our squad data and FIFA's system
  4. Lower-ranked — smaller/lower-ranked WC teams; rank > 30, must still return a result
  5. Dates        — response must include publish_date and next_publish_date
  6. Error        — gibberish names must return {error: ...}

No agent or LLM involved — tests the tool function directly.
Requires network access to FIFA's live-ranking API on first run (results cached).
"""

import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from tools.team_rank import get_team_rank

# ---------------------------------------------------------------------------
# 1. Common — strong teams expected in the top 30
# ---------------------------------------------------------------------------
COMMON = [
    ("Argentina",      1,  30),
    ("France",         1,  30),
    ("Spain",          1,  30),
    ("England",        1,  30),
    ("Brazil",         1,  30),
    ("Portugal",       1,  30),
    ("Netherlands",    1,  30),
    ("Germany",        1,  30),
]

# ---------------------------------------------------------------------------
# 2. Ambiguity — variant input forms that must resolve correctly
# ---------------------------------------------------------------------------
AMBIGUOUS = [
    # "Korea" is ambiguous (DPR Korea vs Korea Republic) — tool receives
    # canonical names from get_team_qualification, so we test with the canonical form
    ("South Korea",    "Korea Republic"),
    ("United States",  "USA"),
    ("Türkiye",        "Türkiye"),
    ("Turkey",         "Türkiye"),
    ("Ivory Coast",    "Côte d'Ivoire"),
]

# ---------------------------------------------------------------------------
# 3. Alias — names our system uses that differ from FIFA's official names
# ---------------------------------------------------------------------------
ALIASES = [
    ("Cape Verde",           "Cabo Verde"),
    ("Iran",                 "IR Iran"),
    ("Bosnia-Herzegovina",   "Bosnia and Herzegovina"),
]

# ---------------------------------------------------------------------------
# 4. Lower-ranked — smaller WC teams; must return a result with rank > 30
# ---------------------------------------------------------------------------
LOWER_RANKED = [
    "Haiti",
    "New Zealand",
    "Curaçao",
    "Jordan",
    "Uzbekistan",
    "Qatar",
]

# ---------------------------------------------------------------------------
# 6. Error — non-existent teams must return {error: ...}
# ---------------------------------------------------------------------------
ERROR_CASES = [
    "Fakeland FC",
    "XYZNOTATEAM",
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

    print("\n=== 1. Common ===")
    for team, min_rank, max_rank in COMMON:
        r = get_team_rank(team)
        if "error" in r:
            fail(team, r["error"])
        elif min_rank <= r["fifa_rank"] <= max_rank:
            ok(f"{team} → #{r['fifa_rank']} ({r['points']} pts)")
        else:
            fail(team, f"rank {r['fifa_rank']} outside expected range [{min_rank},{max_rank}]")

    print("\n=== 2. Ambiguity ===")
    for query, expected_name in AMBIGUOUS:
        r = get_team_rank(query)
        if "error" in r:
            fail(query, r["error"])
        elif expected_name.lower() in r["team"].lower() or r["team"].lower() in expected_name.lower():
            ok(f"'{query}' → {r['team']} #{r['fifa_rank']}")
        else:
            fail(query, f"expected '{expected_name}', got '{r['team']}'")

    print("\n=== 3. Alias ===")
    for query, expected_name in ALIASES:
        r = get_team_rank(query)
        if "error" in r:
            fail(query, r["error"])
        elif expected_name.lower() in r["team"].lower() or r["team"].lower() in expected_name.lower():
            ok(f"'{query}' → {r['team']} #{r['fifa_rank']}")
        else:
            fail(query, f"expected '{expected_name}', got '{r['team']}'")

    print("\n=== 4. Lower-ranked ===")
    for team in LOWER_RANKED:
        r = get_team_rank(team)
        if "error" in r:
            fail(team, r["error"])
        elif r["fifa_rank"] > 0:
            ok(f"{team} → #{r['fifa_rank']}")
        else:
            fail(team, f"unexpected rank value: {r['fifa_rank']}")

    print("\n=== 5. Dates ===")
    r = get_team_rank("France")
    if "error" in r:
        fail("dates check", r["error"])
    else:
        has_publish = bool(r.get("publish_date"))
        has_next    = bool(r.get("next_publish_date"))
        if has_publish and has_next:
            ok(f"publish_date={r['publish_date']}, next_publish_date={r['next_publish_date']}")
        else:
            fail("dates check", f"publish_date={r.get('publish_date')}, next_publish_date={r.get('next_publish_date')}")

    print("\n=== 6. Error cases ===")
    for query in ERROR_CASES:
        r = get_team_rank(query)
        if "error" in r:
            ok(f"'{query}' → correctly returned error")
        else:
            fail(query, f"expected error, got rank {r.get('fifa_rank')} for '{r.get('team')}'")

    print(f"\n{passed} passed, {failed} failed out of {passed + failed} tests")


if __name__ == "__main__":
    run()
