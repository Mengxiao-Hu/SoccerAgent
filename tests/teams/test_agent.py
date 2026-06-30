"""
Agent-level tests for team membership queries.
Calls the full agent pipeline and verifies the final answer is correct.
These are slower and cost API calls — run manually to verify agent behaviour.
"""

import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from dotenv import load_dotenv
load_dotenv()

from agent.agent import Agent


def agent_says_yes(reply: str) -> bool:
    """Return True if the reply confirms the team is in the WC."""
    r = reply.lower()
    return any(p in r for p in ["is participating", "is in the", "confirmed in", "yes,", "yes."])


def agent_says_no(reply: str) -> bool:
    """Return True if the reply denies the team is in the WC."""
    r = reply.lower()
    return any(p in r for p in [
        "not participating", "is not in", "did not qualify", "not among",
        "does not appear", "cannot be a participant", "cannot participate",
        "not in the", "is not a", "does not exist", "no matching",
    ])


TESTS = [
    # (query, expected: True=in WC, False=not in WC)

    # --- Exact / well-known names ---
    ("Spain",       True),
    ("Brazil",      True),
    ("Portugal",    True),

    # --- Aliases ---
    ("Turkey",      True),
    ("USA",         True),
    ("Korea",       True),
    ("DR Congo",    True),
    ("Bosnia",      True),

    # --- Typos — agent should still resolve correctly ---
    ("Spane",       True),
    ("Portugul",    True),
    ("Kongo",       True),
    ("Mexiko",      True),

    # --- Not in WC ---
    ("China",       False),
    ("Russia",      False),
    ("India",       False),

    # --- Not a country ---
    ("Manchester",  False),
    ("Wakanda",     False),
]


def run():
    passed = 0
    failed = 0

    for team_name, expected_in_wc in TESTS:
        agent = Agent(verbose=True)
        question = f"is {team_name} in the world cup?"
        print(f"\nQ: {question}")
        reply = agent.chat(question)

        ok = agent_says_yes(reply) if expected_in_wc else agent_says_no(reply)
        status = "PASS" if ok else "FAIL"
        print(f"{status}  '{team_name}' (expected {'IN' if expected_in_wc else 'NOT IN'} WC)")
        if not ok:
            print(f"      Reply: {reply}")
            failed += 1
        else:
            passed += 1

    print(f"\n{passed} passed, {failed} failed out of {len(TESTS)} tests")


if __name__ == "__main__":
    run()
