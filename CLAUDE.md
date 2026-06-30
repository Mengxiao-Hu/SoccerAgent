# CLAUDE.md — SoccerAgent

## What This Project Is

A World Cup 2026 chatbot. Answers factual questions (scores, standings, injuries, market values) and makes match predictions with sourced, grounded reasoning.

## Architecture

Single flat agent. Tools added one by one, each verified before use.

- `tools/` — external data fetchers, one file per source
- `agent/agent.py` — ReAct loop, calls tools directly
- `tests/` — one test file per tool; tool must pass before being wired into agent

## Tool Build Status

| Tool | File | Status |
|---|---|---|
| get_team_qualification | tools/team_qualification.py | done |
| get_team_squad | tools/team_squad.py | done |
| get_player_qualification | tools/player_qualification.py | done |
| get_player_profile | tools/player_profile.py | done |
| web_search | tools/web_search.py | done |
| get_team_rank | tools/team_rank.py | done |
| get_match | tools/match_data.py | done |

## Infrastructure

- Transfermarkt API self-hosted at localhost:8000 (clone: /root/transfermarkt-api, start: `uvicorn app.main:app --host 0.0.0.0 --port 8000` from that dir)
- Tavily API key in `.env` as `TAVILY_API_KEY` — used by `get_player_profile` (internal fallback) and `web_search` (agent-level news/general queries)
- FIFA live-ranking API accessed directly (no key): `api.fifa.com/api/v3/fifarankings/rankings/live` — discovered via Playwright network interception; results cached in `data/rankings.json`

## Conventions

- Comments required on all non-obvious code
- No emojis in responses
- Source attribution in responses: "Per Transfermarkt:", "Per web search:", etc.
- Tools return JSON; agent responses are plain prose
- Every claim must cite a source tool; gaps flagged explicitly ("data not available")

## Agent Verbose Mode

`Agent(verbose=True)` prints the full workflow per turn:
- `[Think]` — model reasoning before or between tool calls
- `[Tool]` — tool name and input
- `[Result]` — tool output
- `[Reply]` — final response to the user

## Player Profile Lookup

`get_player_profile` is self-contained — the agent passes `player_name` + `team_name` and the tool handles everything:
1. Checks `data/squads.json` for a stored Transfermarkt ID → direct fetch if found
2. Searches TM API with name variants, validates candidates against squad nationality + age
3. Falls back to Tavily web search if TM API finds no valid match
4. Persists the found ID into `squads.json` under `player.transfermarkt = {id, name}`

Full workflow documented in `.claude/principles/player_lookup.md`.

## Tool Test Requirements

`.claude/principles/tool_testing.md` — 6 required test categories for every tool.

## Ground Truth Reference

`.claude/gold_standard.md` — benchmark facts and response quality examples.
