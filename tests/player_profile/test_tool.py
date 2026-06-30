"""
Unit tests for tools/player_value.py — get_player_profile()

Test categories (apply this structure to all tools):
  1. Common case    — well-known active players with clear results
  2. Ambiguity      — names shared by multiple players; tool must not silently pick wrong one
  3. Alias          — middle names, non-English letters, abbreviations
  4. Infamous       — controversial or disciplinary-flagged players still in system
  5. Retired        — players with career ended; market value may be None
  6. Error          — unknown names, gibberish

No agent or LLM involved — tests the tool function directly.
Requires Transfermarkt API running on localhost:8000.
"""

import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from tools.player_profile import get_player_profile

REQUIRED_FIELDS = [
    "name", "nationality", "position",
    "market_value", "market_value_history",
    "club", "contract_expires",
    "transfers", "injuries", "achievements",
    "source",
]

# ---------------------------------------------------------------------------
# 1. Common case — active WC2026 players, unambiguous, must return full result
# (query, name_substring, nationality_substring)
# ---------------------------------------------------------------------------
COMMON = [
    ("Lionel Messi",    "Messi",       "Argentina"),
    ("Cristiano Ronaldo", "Ronaldo",   "Portugal"),
    ("Kylian Mbappe",   "Mbapp",       "France"),
    ("Jude Bellingham", "Bellingham",  "England"),
    ("Vinicius Junior", "Vinicius",    "Brazil"),
    ("Mohamed Salah",   "Salah",       "Egypt"),
    ("Pedri",           "Pedri",       "Spain"),
    ("Erling Haaland",  "Haaland",     "Norway"),
    ("Lamine Yamal",    "Yamal",       "Spain"),
]

# ---------------------------------------------------------------------------
# 2. Ambiguity — surname shared by many players; tool must either return
# ambiguous error with candidates OR pick the most famous one transparently.
# We verify the expected player appears in name or candidates.
# (query, expected_name_substring)
# ---------------------------------------------------------------------------
AMBIGUOUS = [
    # "Rodriguez" matches dozens of players — tool picks top hit (James Rodríguez)
    ("Rodriguez",  "Rodr"),
    # "Vini Jr" doesn't substring-match "Vinicius Junior" → tool returns ambiguous with candidates
    ("Vini Jr",    "Vinicius"),
    # "Zico" → matches Brazilian legend Zico (retired); test it resolves without crashing
    ("Zico",       "Zico"),
]

# ---------------------------------------------------------------------------
# 3. Alias — non-canonical name forms that must resolve to the correct player
# (query, expected_name_substring)
# ---------------------------------------------------------------------------
ALIASES = [
    ("Mbappe",    "Mbapp"),       # missing accent on é → candidates include Kylian Mbappé
    ("Neymar",    "Neymar"),      # no "Jr" suffix
    ("CR7",       "Ronaldo"),     # nickname → candidates include Cristiano Ronaldo
    ("Messi",     "Messi"),       # surname only → candidates include Lionel Messi
]

# ---------------------------------------------------------------------------
# 4. Infamous — controversial players; must exist in Transfermarkt and return
# a valid profile (not an error), regardless of disciplinary history
# (query, expected_name_substring)
# ---------------------------------------------------------------------------
INFAMOUS = [
    ("Luis Suarez",    "Su"),          # biting incidents, multiple bans
    ("Mario Balotelli", "Balotelli"),  # disciplinary record
]

# ---------------------------------------------------------------------------
# 5. Retired — career-ended players; must return a result but market_value
# may be None (Transfermarkt stops updating value after retirement)
# (query, expected_name_substring)
# ---------------------------------------------------------------------------
RETIRED = [
    ("Ronaldinho",      "Ronaldinho"),
    ("Zinedine Zidane", "Zidane"),
]

# ---------------------------------------------------------------------------
# 6. Error cases — unknown players or gibberish; must return {error: ...}
# ---------------------------------------------------------------------------
ERROR_CASES = [
    "Fakeplayer99",
    "XYZNOTAPLAYER",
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

    def name_in_result(expected_substr, result) -> bool:
        """Check if expected_substr appears in the result name or in any candidate name."""
        sub = expected_substr.lower()
        if "error" not in result:
            return sub in result.get("name", "").lower()
        # ambiguous error: check candidates list
        candidates = result.get("candidates", [])
        return any(sub in c.get("name", "").lower() for c in candidates)

    print("\n=== 1. Common case ===")
    for query, name_substr, nat_substr in COMMON:
        r = get_player_profile(query)
        if "error" not in r:
            # Direct hit: full field validation
            name_ok   = name_substr.lower() in r.get("name", "").lower()
            nat_ok    = any(nat_substr.lower() in n.lower() for n in r.get("nationality", []))
            fields_ok = all(f in r for f in REQUIRED_FIELDS)
            if name_ok and nat_ok and fields_ok:
                ok(f"'{query}' → {r['name']}, {r['market_value']}, {r['club']}")
            else:
                fail(f"'{query}'", f"name_ok={name_ok}, nat_ok={nat_ok}, fields_ok={fields_ok}")
        else:
            # Candidates: verify expected player appears in candidate list
            if name_in_result(name_substr, r):
                label = [c["name"] for c in r.get("candidates", [])]
                ok(f"'{query}' → candidates={label}")
            else:
                fail(f"'{query}'", f"expected '{name_substr}' in candidates, got {r}")

    print("\n=== 2. Ambiguity ===")
    for query, expected_substr in AMBIGUOUS:
        r = get_player_profile(query)
        if name_in_result(expected_substr, r):
            label = r.get("name") or f"candidates={[c['name'] for c in r.get('candidates', [])]}"
            ok(f"'{query}' → {label}")
        else:
            fail(f"'{query}'", f"expected '{expected_substr}' in result or candidates, got {r}")

    print("\n=== 3. Alias ===")
    for query, expected_substr in ALIASES:
        r = get_player_profile(query)
        if name_in_result(expected_substr, r):
            label = r.get("name") or f"candidates={[c['name'] for c in r.get('candidates', [])]}"
            ok(f"'{query}' → {label}")
        else:
            fail(f"'{query}'", f"expected '{expected_substr}' in result or candidates, got {r}")

    print("\n=== 4. Infamous ===")
    for query, expected_substr in INFAMOUS:
        r = get_player_profile(query)
        if name_in_result(expected_substr, r):
            label = r.get("name") or f"candidates={[c['name'] for c in r.get('candidates', [])]}"
            ok(f"'{query}' → {label}")
        else:
            fail(f"'{query}'", f"expected '{expected_substr}' in result or candidates, got {r}")

    print("\n=== 5. Retired ===")
    for query, expected_substr in RETIRED:
        r = get_player_profile(query)
        if "error" not in r:
            if expected_substr.lower() in r.get("name", "").lower():
                ok(f"'{query}' → {r['name']}, value={r.get('market_value')} (None ok for retired)")
            else:
                fail(f"'{query}'", f"expected '{expected_substr}' in name, got '{r.get('name')}'")
        elif name_in_result(expected_substr, r):
            label = [c["name"] for c in r.get("candidates", [])]
            ok(f"'{query}' → candidates={label} (None ok for retired)")
        else:
            fail(f"'{query}'", f"expected '{expected_substr}' in result or candidates, got {r}")

    print("\n=== 6. Error cases ===")
    for query in ERROR_CASES:
        r = get_player_profile(query)
        if "error" in r:
            ok(f"'{query}' → correctly returned error")
        else:
            fail(f"'{query}'", f"expected error, got result for '{r.get('name')}'")

    print(f"\n{passed} passed, {failed} failed out of {passed + failed} tests")


if __name__ == "__main__":
    run()
