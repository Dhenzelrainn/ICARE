"""Barangay names of Pila, Laguna from PSGC Cloud (PSGC_API_BASE_URL)."""
import json
import os
from functools import lru_cache
from urllib.request import Request, urlopen

# The PSGC code of Pila, Laguna.
PILA = "0403422000"


class PlacesUnavailable(Exception):
    pass


# shortcut: cached until the process restarts; add expiry if the list must refresh live.
@lru_cache(maxsize=1)
def barangays():
    base = (os.environ.get("PSGC_API_BASE_URL") or "").strip().rstrip("/")
    if not base.startswith("https://"):
        raise PlacesUnavailable("PSGC_API_BASE_URL is not set")
    request = Request(
        f"{base}/cities-municipalities/{PILA}/barangays",
        headers={"Accept": "application/json", "User-Agent": "icare-web"},
    )
    try:
        with urlopen(request, timeout=10) as response:
            rows = json.load(response)
        names = sorted(row["name"].strip() for row in rows)
        if not names:
            raise ValueError("empty list")
        return names
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise PlacesUnavailable(type(exc).__name__) from None
