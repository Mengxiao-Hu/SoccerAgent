# Principle: Player Lookup

## Workflow

1. **Always call `get_player_qualification` first** — confirms WC participation and gives you the player's `team`, `date_of_birth`, and `position`.

2. **Call `get_player_profile` with both `player_name` and `team_name`** — the tool handles everything internally:
   - Checks squads.json for a stored Transfermarkt ID (direct fetch if found)
   - Searches TM API with name variants, validates candidates against squad nationality + age
   - Falls back to Tavily web search if TM API returns no valid match
   - Persists the found ID in squads.json for future calls

3. **If the tool returns an error**, report "data not available" for that player.

## Why

The tool needs `team_name` to look up the player's ground truth (nationality, DOB) from squads.json for candidate validation, and to construct the Tavily query. Without it, validation is blind and Tavily results may be ambiguous.
