import sys, os
from dotenv import load_dotenv

# Allow tests to import from the project root without PYTHONPATH
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# Load .env so TAVILY_API_KEY and ANTHROPIC_API_KEY are available to all tests
load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))
