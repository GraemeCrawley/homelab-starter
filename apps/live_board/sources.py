"""Outbound feed sources. Swap DEFAULT_SOURCE to change what live-board shows.

Alternatives (all free, no API key):
  - ISS location:  https://api.open-notify.org/iss-now.json
  - Hacker News:   https://hacker-news.firebaseio.com/v0/topstories.json
"""
import httpx

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"


def fetch_open_meteo(lat: float, lon: float, timeout: float = 5.0) -> dict:
    params = {"latitude": lat, "longitude": lon, "current": "temperature_2m"}
    resp = httpx.get(OPEN_METEO_URL, params=params, timeout=timeout)
    resp.raise_for_status()
    data = resp.json()
    return {"temperature_c": data["current"]["temperature_2m"]}


# The active source. Swap this to one of the alternatives above to change the feed.
DEFAULT_SOURCE = fetch_open_meteo
