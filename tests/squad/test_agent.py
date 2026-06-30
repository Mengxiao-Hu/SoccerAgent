"""
Agent-level tests for squad queries.
Calls the full agent pipeline and verifies it returns correct squad information.
Slower than tool tests — costs API calls. Run manually.
"""

import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from dotenv import load_dotenv
load_dotenv()

from agent.agent import Agent

TESTS = [
    # (question, expected_keywords_in_reply)
    ("who are the players in Portugal's squad?",        ["Portugal", "Ronaldo"]),
    ("list USA's world cup squad",                      ["United States", "Pulisic"]),
    ("who is in Turkey's squad?",                       ["Turkiye", "Guler"]),
    ("give me the squad for Kongo",                     ["Congo"]),
    ("what is China's world cup squad?",                ["not", "China"]),  # China not in WC
]


def run():
    passed = 0
    failed = 0

    for question, expected_keywords in TESTS:
        agent = Agent(verbose=True)
        print(f"\nQ: {question}")
        reply = agent.chat(question)

        r = reply.lower()
        missing = [kw for kw in expected_keywords if kw.lower() not in r]

        if not missing:
            print(f"PASS  keywords found: {expected_keywords}")
            passed += 1
        else:
            print(f"FAIL  missing keywords: {missing}")
            print(f"      Reply: {reply}")
            failed += 1

    print(f"\n{passed} passed, {failed} failed out of {len(TESTS)} tests")


if __name__ == "__main__":
    run()
