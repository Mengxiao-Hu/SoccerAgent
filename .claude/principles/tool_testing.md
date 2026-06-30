# Principle: Tool Test Requirements

Every `tests/<tool>/test_tool.py` must cover all 6 categories:

1. **Common case** — well-known inputs with clear, unambiguous results
2. **Ambiguity** — names shared by multiple entities; verify expected entity appears in result or candidates list
3. **Alias** — non-canonical forms: middle names, non-English letters (accents), abbreviations
4. **Infamous** — controversial entities; must exist in the data source and return valid results
5. **Retired** — career-ended players; may have None/zero values (e.g. market_value=None) — tests must accept that
6. **Error** — unknown names, gibberish; must return `{error: ...}` not a hallucinated result

Reference implementation: `tests/player_profile/test_tool.py`
