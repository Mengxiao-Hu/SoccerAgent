"""Web search via Tavily — used as fallback when structured tools can't find a player."""
import os
import re
from tavily import TavilyClient


def web_search(query: str) -> dict:
    """Search the web and return top results with title, URL, and content snippet."""
    api_key = os.environ.get("TAVILY_API_KEY")
    if not api_key:
        return {"error": "TAVILY_API_KEY not set"}
    try:
        client = TavilyClient(api_key=api_key)
        response = client.search(query, max_results=5)
        results = []
        for r in response.get("results", []):
            entry = {
                "title": r.get("title", ""),
                "url": r.get("url", ""),
                "content": r.get("content", ""),
            }
            # Extract Transfermarkt player ID from URL if present
            tm_match = re.search(r"transfermarkt\.[a-z.]+/.+/spieler/(\d+)", r.get("url", ""))
            if tm_match:
                entry["transfermarkt_id"] = tm_match.group(1)
            results.append(entry)
        return {"results": results}
    except Exception as e:
        return {"error": str(e)}
