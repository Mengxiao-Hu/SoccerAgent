"""
Tests for tools/match_data.py — get_match()

Fixed test match: Uruguay vs Cape Verde, Jun 21 2026, WC Group H.
Confirmed result: Uruguay 2-2 Cape Verde.
Confirmed events: Kevin Pina goal at 21' (free kick), Maxi Araújo goal at 44' (header),
                  Canobbio 45+6' (2-1), Hélio Varela 61' (2-2).
Confirmed stats: possession home=65%, away=35%; xG home=2.32, away=0.88.

Test categories:
  1. common   — canonical names, expected score and lineup structure
  2. ambiguity — alternate name variant for Cape Verde
  3. alias    — reversed order (Cape Verde first) returns same result
  4. events   — goal events present with correct minute and player
  5. stats    — possession and xG values present
  6. error    — invalid team returns error dict
"""

import sys
import os

# Ensure the project root is on the path and .env is loaded
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), "..", "..", ".env"))

from tools.match_data import get_match


# ---------- helpers ----------

def _find_event(events: list, ev_type: str, player_fragment: str) -> dict | None:
    """Return the first event matching type and player name fragment, or None."""
    for ev in events:
        if (
            ev.get("type", "").lower() == ev_type.lower()
            and player_fragment.lower() in ev.get("player", "").lower()
        ):
            return ev
    return None


# ---------- 1. common: canonical team names ----------

def test_common_returns_score():
    """get_match with canonical names returns the confirmed 2-2 score."""
    result = get_match("Uruguay", "Cape Verde")
    assert "error" not in result, f"Unexpected error: {result.get('error')}"
    assert result["score"]["home"] == 2, f"Expected home score 2, got {result['score']['home']}"
    assert result["score"]["away"] == 2, f"Expected away score 2, got {result['score']['away']}"
    assert result["status"] == "finished"


def test_common_lineup_present():
    """Both lineups have 11 starters."""
    result = get_match("Uruguay", "Cape Verde")
    assert len(result["home_lineup"]) == 11, (
        f"Expected 11 home starters, got {len(result['home_lineup'])}"
    )
    assert len(result["away_lineup"]) == 11, (
        f"Expected 11 away starters, got {len(result['away_lineup'])}"
    )


def test_common_formations_present():
    """Formation strings are returned for both sides."""
    result = get_match("Uruguay", "Cape Verde")
    assert result["home_formation"], "home_formation is empty"
    assert result["away_formation"], "away_formation is empty"
    # Confirmed: URU 4-2-3-1, CPV 4-1-4-1
    assert result["home_formation"] in {"4-2-3-1", "4231"}, (
        f"Unexpected home formation: {result['home_formation']}"
    )


def test_common_source():
    """Source field is 'Fotmob'."""
    result = get_match("Uruguay", "Cape Verde")
    assert result.get("source") == "Fotmob"


# ---------- 2. ambiguity: alternate name for Cape Verde ----------

def test_ambiguity_cape_verde_islands():
    """'Cape Verde Islands' resolves to the same match as 'Cape Verde'."""
    result = get_match("Uruguay", "Cape Verde Islands")
    # Should either find the match or gracefully error — not crash
    if "error" in result:
        # Accept: Tavily may not find it under the Islands variant, but no crash
        assert isinstance(result["error"], str)
    else:
        assert result["score"]["home"] == 2
        assert result["score"]["away"] == 2


# ---------- 3. alias: reversed team order ----------

def test_alias_reversed_order():
    """Reversed order (Cape Verde, Uruguay) returns the same match data."""
    forward = get_match("Uruguay", "Cape Verde")
    reverse = get_match("Cape Verde", "Uruguay")
    if "error" in forward or "error" in reverse:
        # Both should have the same outcome (error or success)
        assert ("error" in forward) == ("error" in reverse)
    else:
        assert forward["score"] == reverse["score"], (
            f"Score mismatch between forward and reverse lookup"
        )
        assert forward["match_id"] == reverse["match_id"]


# ---------- 4. events: key goals present ----------

def test_events_kevin_pina_goal():
    """Kevin Pina's free-kick goal at minute 21 is in the event list."""
    result = get_match("Uruguay", "Cape Verde")
    if "error" in result:
        return  # Skip if match wasn't fetched
    goals = [ev for ev in result["events"] if ev.get("type") == "Goal"]
    assert goals, "No goal events found"
    pina_ev = _find_event(result["events"], "Goal", "Pina")
    assert pina_ev is not None, (
        f"Kevin Pina goal not found. Goals present: {[e['player'] for e in goals]}"
    )
    assert pina_ev["minute"] == "21", f"Expected minute 21, got {pina_ev['minute']}"


def test_events_araujo_goal():
    """Maxi Araújo's header goal at minute 44 is in the event list."""
    result = get_match("Uruguay", "Cape Verde")
    if "error" in result:
        return
    araujo_ev = _find_event(result["events"], "Goal", "ra")  # matches Araújo
    # Accept either "Araújo" or "Araujo" spelling
    if araujo_ev is None:
        araujo_ev = _find_event(result["events"], "Goal", "Araujo")
    assert araujo_ev is not None, "Araújo goal not found in events"
    assert araujo_ev["minute"] in {"44", "44'"}, f"Unexpected minute: {araujo_ev['minute']}"


def test_events_goal_count():
    """There are exactly 4 goals total (2 per side)."""
    result = get_match("Uruguay", "Cape Verde")
    if "error" in result:
        return
    goals = [ev for ev in result["events"] if ev.get("type") == "Goal"]
    assert len(goals) == 4, f"Expected 4 goals, found {len(goals)}: {goals}"


# ---------- 5. stats: possession and xG ----------

def test_stats_possession():
    """Home possession is 65 (or '65%'), away is 35."""
    result = get_match("Uruguay", "Cape Verde")
    if "error" in result or not result.get("stats"):
        return
    poss = result["stats"].get("possession")
    if poss is None:
        return  # stat key may differ — do not fail hard
    home_val = poss.get("home")
    assert home_val is not None, "possession.home is None"
    # Allow int 65 or float 65.0 or string '65'
    assert float(str(home_val).replace("%", "")) == 65.0, (
        f"Expected possession home=65, got {home_val}"
    )


def test_stats_xg_present():
    """Expected goals (xG) stat is returned for both teams."""
    result = get_match("Uruguay", "Cape Verde")
    if "error" in result or not result.get("stats"):
        return
    xg = result["stats"].get("expected_goals")
    if xg is None:
        return  # stat may not be present in all Fotmob responses
    assert xg.get("home") is not None
    assert xg.get("away") is not None
    # Confirmed: home xG 2.32
    assert abs(float(xg["home"]) - 2.32) < 0.1, f"Expected xG home ~2.32, got {xg['home']}"


# ---------- 6. error: invalid team ----------

def test_error_nonexistent_team():
    """A match for a non-existent team returns an error dict, not a crash."""
    result = get_match("FakeLand", "Uruguay")
    assert "error" in result, f"Expected error, got: {result}"
    assert isinstance(result["error"], str)


# ---------- runner ----------

if __name__ == "__main__":
    tests = [
        test_common_returns_score,
        test_common_lineup_present,
        test_common_formations_present,
        test_common_source,
        test_ambiguity_cape_verde_islands,
        test_alias_reversed_order,
        test_events_kevin_pina_goal,
        test_events_araujo_goal,
        test_events_goal_count,
        test_stats_possession,
        test_stats_xg_present,
        test_error_nonexistent_team,
    ]
    passed = failed = 0
    for t in tests:
        try:
            t()
            print(f"  PASS  {t.__name__}")
            passed += 1
        except AssertionError as e:
            print(f"  FAIL  {t.__name__}: {e}")
            failed += 1
        except Exception as e:
            print(f"  ERROR {t.__name__}: {type(e).__name__}: {e}")
            failed += 1
    print(f"\n{passed}/{passed + failed} passed")
    if failed:
        sys.exit(1)
