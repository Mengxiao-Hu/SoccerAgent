import json
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
import anthropic
from tools.team_qualification import get_team_qualification
from tools.team_squad import get_team_squad
from tools.team_rank import get_team_rank
from tools.player_profile import get_player_profile
from tools.player_qualification import get_player_qualification
from tools.web_search import web_search
from tools.match_data import get_match

def _load_principle(name: str) -> str:
    """Load a principle file from disk at startup."""
    path = os.path.join(os.path.dirname(__file__), "..", ".claude", "principles", f"{name}.md")
    with open(path) as f:
        return f.read()

SYSTEM_PROMPT = (
    "You are a World Cup 2026 assistant.\n\n"
    "Rules:\n"
    "- You MAY use training knowledge to reason and decide which tools to call\n"
    "- You MUST NOT state tournament facts (scores, standings, injuries, lineups) without a tool call confirming them\n"
    "- If a tool does not confirm the information, say \"data not available\"\n"
    "- For players who could represent multiple countries, check all candidate squads before concluding\n"
    "- No emojis\n"
    "- Do NOT mention specific players, squad depth, or player quality unless you have called get_team_squad or get_player_profile to verify it. Using training knowledge to describe squad quality is forbidden — call the tools or say the data was not checked.\n"
    "- For match predictions or team comparisons: simulate a 4-3-3 lineup battle. After fetching both squads, profile players across ALL position groups — not just attackers. Specifically, call get_player_profile for:\n"
    "  * 1 goalkeeper per team (the likely #1 starter)\n"
    "  * 2 key defenders per team (e.g. the central CB pairing)\n"
    "  * 2 key midfielders per team\n"
    "  * 2-3 forwards per team\n"
    "  Run all profiles in parallel. Then structure the analysis as a line-by-line matchup: GK vs opponent attack, defensive line vs opponent forwards, midfield battle, forward line vs opponent defense. Market value is the best proxy for current quality; injury history reveals fitness risks.\n"
    "- For match results, lineups, events, or stats: call get_match. Always call get_team_qualification first on both team names to get their canonical names, then pass those to get_match.\n"
    "- When analyzing injury history from get_player_profile, classify each injury into one of three tiers:\n"
    "  TIER 1 — CERTAINLY ABSENT (state this clearly, do not hedge):\n"
    "    * 'until' date is null/missing AND 'from' date is within the past 60 days — player is actively injured with no confirmed return.\n"
    "    * Bone fractures (tibia, fibula, femur, fibula, etc.) or cruciate ligament tears where 'from' is within the past 4 months — these require months of recovery; player is out for the tournament.\n"
    "    * Any injury where 'until' date is in June 2026 or later AND the injury was severe (>30 days, >8 games missed).\n"
    "  TIER 2 — FITNESS CONCERN (flag with the resolved date, say 'monitor' or 'watch'):\n"
    "    * 'until' date is within the past 90 days (2026-03-27 or later) — recently recovered.\n"
    "    * Severe injuries (>60 days OR >15 games missed) where 'until' date is within the past 6 months (2025-12-25 or later).\n"
    "  TIER 3 — IGNORE:\n"
    "    * Minor ailments (<=14 days, <=3 games missed) that resolved more than 3 months ago.\n"
    "    * Any injury whose 'from' date is after its 'until' date — data artifact, skip entirely.\n"
    "  * Always cite the actual 'from' and 'until' dates so the reader can verify.\n\n"
    "---\n\n"
    + _load_principle("player_lookup")
)

TOOLS = [
    {
        "name": "get_team_qualification",
        "description": "Check whether a national team is participating in the 2026 FIFA World Cup. Returns the official matched_name if found, or candidates if the name is ambiguous.",
        "input_schema": {
            "type": "object",
            "properties": {
                "team_name": {"type": "string", "description": "Team name, e.g. 'Spain', 'USA', 'Korea', 'Turkey'"}
            },
            "required": ["team_name"],
        },
    },
    {
        "name": "get_player_qualification",
        "description": (
            "Search all 48 WC2026 squads for a player by name. "
            "Handles accents, partial names, and typos. "
            "ALWAYS call this first for any player question — it confirms WC participation and provides "
            "nationality, date_of_birth, and position needed to disambiguate get_player_profile candidates. "
            "Returns all matching players with name, team, position, and date of birth."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "player_name": {"type": "string", "description": "Player name or partial name to search across all WC2026 squads"}
            },
            "required": ["player_name"],
        },
    },
    {
        "name": "get_player_profile",
        "description": (
            "Get a player's full Transfermarkt profile: market value (current + history), club, contract expiry, "
            "position, nationality, transfer history, injury history, and achievements. "
            "Always pass team_name alongside player_name — it enables squad ID lookup and Tavily fallback search. "
            "The tool handles all search internally: checks stored IDs, tries TM API name variants, "
            "falls back to Tavily if needed, and persists the found ID for future calls. "
            "Pass player_id only when you already know the Transfermarkt ID. "
            "Source: Transfermarkt (self-hosted API) with Tavily web search fallback.\n"
            "USE FOR PREDICTIONS: When predicting match outcomes or comparing teams, call this for players "
            "across all position groups — goalkeeper, defenders, midfielders, and forwards. A 4-3-3 lineup "
            "simulation needs coverage of every line, not just attackers. Market value is the best available "
            "proxy for current player quality, and injury history reveals fitness risks."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "player_name": {"type": "string", "description": "Player name, e.g. 'Kylian Mbappe', 'Ronaldo', 'Pedri'"},
                "team_name":   {"type": "string", "description": "National team name from get_player_qualification, e.g. 'Cape Verde Islands'"},
                "player_id":   {"type": "string", "description": "Transfermarkt player ID, e.g. '623965'. Only pass if already known."},
            },
            "required": [],
        },
    },
    {
        "name": "web_search",
        "description": (
            "Search the web via Tavily for news, injury updates, match previews, or any question "
            "the structured tools cannot answer. Returns title, URL, and content snippet per result. "
            "Note: player profile search (including Transfermarkt lookup) is handled internally by "
            "get_player_profile — do not use web_search for that."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search query, e.g. 'Joao Paulo Cape Verde 2026 world cup transfermarkt'"}
            },
            "required": ["query"],
        },
    },
    {
        "name": "get_team_rank",
        "description": (
            "Get a national team's current FIFA world ranking, ranking points, "
            "and the publish/next-publish dates so you can judge whether the data is current. "
            "Data is crawled from the official FIFA ranking page (all ~210 teams in one shot) "
            "and cached locally. Always call get_team_qualification first and pass the matched_name here."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "team_name": {"type": "string", "description": "Canonical team name from get_team_qualification, e.g. 'France', 'South Korea'"}
            },
            "required": ["team_name"],
        },
    },
    {
        "name": "get_match",
        "description": (
            "Get match data for a completed or upcoming WC 2026 game: score, full starting lineup "
            "and bench with shirt numbers, formations, coaches, all events (goals with description, "
            "yellow/red cards, substitutions — each with minute), and aggregate stats (possession, "
            "xG, shots on/off target, corners, big chances). "
            "Always call get_team_qualification first and pass the matched canonical names here. "
            "Source: Fotmob (scraped via __NEXT_DATA__). Completed matches are cached locally."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "team1": {"type": "string", "description": "Canonical team name from get_team_qualification, e.g. 'Uruguay'"},
                "team2": {"type": "string", "description": "Canonical team name from get_team_qualification, e.g. 'Cape Verde Islands'"},
            },
            "required": ["team1", "team2"],
        },
    },
    {
        "name": "get_team_squad",
        "description": (
            "Get the full 26-player World Cup squad for a team, including each player's position and date of birth. Also returns the coach name. "
            "IMPORTANT: always call get_team_qualification first and use the returned matched_name as input here. "
            "Never call this tool if get_team_qualification returned no match."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "team_name": {"type": "string", "description": "Use the matched_name returned by get_team_qualification, not the raw user input."}
            },
            "required": ["team_name"],
        },
    },
]

TOOL_MAP = {
    "get_team_qualification":   lambda inp: get_team_qualification(inp["team_name"]),
    "get_team_squad":           lambda inp: get_team_squad(inp["team_name"]),
    "get_team_rank":            lambda inp: get_team_rank(inp["team_name"]),
    "get_player_qualification": lambda inp: get_player_qualification(inp["player_name"]),
    "get_player_profile":       lambda inp: get_player_profile(inp.get("player_name"), inp.get("player_id"), inp.get("team_name")),
    "web_search":               lambda inp: web_search(inp["query"]),
    "get_match":                lambda inp: get_match(inp["team1"], inp["team2"]),
}


class Agent:
    def __init__(self, verbose: bool = False):
        self.client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
        self.model = "claude-sonnet-4-6"
        self.history = []
        self.verbose = verbose

    def _print(self, label: str, content: str):
        """Print a labeled verbose line."""
        print(f"[{label}] {content}")

    def chat(self, user_message: str) -> str:
        self.history.append({"role": "user", "content": user_message})

        while True:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=4096,
                system=SYSTEM_PROMPT,
                tools=TOOLS,
                messages=self.history,
            )

            if response.stop_reason == "tool_use":
                # Print any think blocks first (order matters for readability)
                if self.verbose:
                    for block in response.content:
                        if block.type == "text":
                            self._print("Think", block.text)

                tool_blocks = [b for b in response.content if b.type == "tool_use"]

                # Execute all tool calls in parallel
                results_by_id: dict[str, str] = {}
                with ThreadPoolExecutor(max_workers=len(tool_blocks)) as pool:
                    futures = {
                        pool.submit(TOOL_MAP[b.name], b.input): b
                        for b in tool_blocks
                    }
                    for future in as_completed(futures):
                        block = futures[future]
                        result = future.result()
                        results_by_id[block.id] = json.dumps(result, ensure_ascii=False)
                        if self.verbose:
                            self._print("Tool", f"{block.name}({json.dumps(block.input)})")
                            self._print("Result", results_by_id[block.id])

                tool_results = [
                    {
                        "type": "tool_result",
                        "tool_use_id": b.id,
                        "content": results_by_id[b.id],
                    }
                    for b in tool_blocks
                ]

                self.history.append({"role": "assistant", "content": response.content})
                self.history.append({"role": "user", "content": tool_results})

            else:
                reply = next(b.text for b in response.content if hasattr(b, "text"))
                self.history.append({"role": "assistant", "content": reply})

                if self.verbose:
                    self._print("Reply", reply)

                return reply
