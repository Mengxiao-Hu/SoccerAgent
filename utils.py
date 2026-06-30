import unicodedata


def _norm(s: str) -> str:
    """Lowercase, strip unicode accents, and collapse whitespace for fuzzy name comparison."""
    ascii_s = unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode("ascii")
    return " ".join(ascii_s.lower().split())
