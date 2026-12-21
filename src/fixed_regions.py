"""Deterministic representative points for regions spanning multiple countries."""

FIXED = {
    "Persian Gulf": {"lat": 26.0, "lon": 52.0, "country": None},
    "Middle East": {"lat": 29.0, "lon": 41.0, "country": None},
}

REGION_ALIASES = {
    "persian gulf": "Persian Gulf",
    "gulf": "Persian Gulf",
    "arabian gulf": "Persian Gulf",
    "middle east": "Middle East",
}


def fixed_name(name):
    """Recognize the fixed-region aliases regardless of case or leading 'the'."""
    key = " ".join(name.split()).casefold().removeprefix("the ").strip(" ,-/")
    return REGION_ALIASES.get(key)
