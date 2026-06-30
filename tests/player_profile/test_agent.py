"""
Agent-level tests for player value queries.
Calls the full agent pipeline and verifies it returns correct market value information.
Slower than tool tests — costs API calls. Run manually.
Requires Transfermarkt API running on localhost:8000.
"""

import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from dotenv import load_dotenv
load_dotenv()

from agent.agent import Agent

TESTS = [
    # (question, expected_keywords_in_reply)
    ("what is Mbappe worth?",                   ["180", "Real Madrid"]),
    ("how much is Jude Bellingham valued at?",  ["130", "Bellingham"]),
    ("what's Messi's market value?",            ["Messi", "15"]),
    ("how much is Ronaldo worth?",              ["Ronaldo", "10"]),
    ("what is the value of Erling Haaland?",    ["Haaland", "200"]),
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
