"""Active severe weather alerts from the National Weather Service (api.weather.gov).

Independent from the Open-Meteo forecast in weather.py: different API, different
caching, and a failure here never affects the weather data.
"""

import fcntl
import json
import os
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

NWS_ALERTS_URL = "https://api.weather.gov/alerts/active?point={lat},{lon}"
# NWS asks every client to identify itself with a contact address.
# Set NWS_CONTACT in the environment (see docker-compose.yml).
NWS_CONTACT = os.environ.get("NWS_CONTACT", "").strip()
NWS_USER_AGENT = f"(LOWeather, {NWS_CONTACT})" if NWS_CONTACT else "(LOWeather)"
# NWS can take several seconds on a cold request (seen ~7.5s), so match Open-Meteo
REQUEST_TIMEOUT_SECONDS = 10

# Never ask NWS about the same location more than once per 5 minutes.
# The cache lives on disk so all gunicorn workers share it.
CACHE_SECONDS = 300
CACHE_DIR = os.path.join(tempfile.gettempdir(), "loweather-alerts")

# Most severe first
SEVERITY_ORDER = ["Extreme", "Severe", "Moderate", "Minor", "Unknown"]


# "2026-12-19T18:00:00-06:00" -> "Sat 12/19 6:00 PM" in the location's timezone
def format_time(timestamp, tz_name):
    if not timestamp:
        return None
    moment = datetime.fromisoformat(timestamp).astimezone(ZoneInfo(tz_name))
    clock = moment.strftime("%I:%M %p").lstrip("0")
    return f"{moment.strftime('%a')} {moment.month}/{moment.day} {clock}"


# NWS text is hard-wrapped at ~70 characters. Keep paragraph breaks
# (blank lines) and join the wrapped lines so text reflows on a phone.
def to_paragraphs(text):
    if not text:
        return []
    paragraphs = []
    for block in text.replace("\r\n", "\n").split("\n\n"):
        joined = " ".join(line.strip() for line in block.split("\n") if line.strip())
        if joined:
            paragraphs.append(joined)
    return paragraphs


def fetch_from_nws(lat, lon):
    """Return the list of alert properties, or None if NWS could not be reached."""
    request = urllib.request.Request(
        NWS_ALERTS_URL.format(lat=lat, lon=lon),
        headers={
            "Accept": "application/geo+json",
            "User-Agent": NWS_USER_AGENT,
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            data = json.load(response)
        return [feature["properties"] for feature in data["features"]]
    except (urllib.error.URLError, TimeoutError, OSError, ValueError, KeyError, TypeError):
        # urlopen raises HTTPError (a URLError) for any non-200 response
        return None


def get_cached_alerts(lat, lon):
    """Fetch through the shared disk cache.

    Returns {"alerts": [...] or None, "stale": bool}. On a failed fetch the last
    good result is kept, so a brief NWS outage doesn't hide alerts already shown.
    """
    os.makedirs(CACHE_DIR, exist_ok=True)
    cache_path = os.path.join(CACHE_DIR, f"{lat},{lon}.json")

    # Lock so only one worker fetches a given location at a time
    with open(cache_path + ".lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)

        cached = None
        try:
            with open(cache_path) as f:
                cached = json.load(f)
        except (OSError, ValueError):
            pass

        if cached and time.time() - cached["checked_at"] < CACHE_SECONDS:
            return cached

        alerts = fetch_from_nws(lat, lon)
        if alerts is not None:
            entry = {"alerts": alerts, "stale": False, "checked_at": time.time()}
        else:
            # Keep the last good alerts but wait the full 5 minutes before retrying
            entry = {
                "alerts": cached["alerts"] if cached else None,
                "stale": True,
                "checked_at": time.time(),
            }

        temp_path = cache_path + ".tmp"
        with open(temp_path, "w") as f:
            json.dump(entry, f)
        os.replace(temp_path, cache_path)
        return entry


def get_alerts(location):
    """Active alerts for a location from weather.LOCATIONS.

    Returns {"available": bool, "alerts": [...]}, alerts sorted most severe first.
    available=False means NWS couldn't be reached and nothing was cached.
    """
    lat = round(location["latitude"], 4)
    lon = round(location["longitude"], 4)
    tz_name = location["timezone"]

    try:
        entry = get_cached_alerts(lat, lon)
    except OSError:
        # Cache directory problems: still try NWS directly
        entry = {"alerts": fetch_from_nws(lat, lon)}

    if entry["alerts"] is None:
        return {"available": False, "alerts": []}

    now = datetime.now(timezone.utc)
    alerts = []
    for props in entry["alerts"]:
        expires = props.get("expires")
        try:
            # Cached alerts from before an outage may have run out since
            if expires and datetime.fromisoformat(expires) < now:
                continue
            effective_text = format_time(props.get("effective"), tz_name)
            expires_text = format_time(expires, tz_name)
        except (ValueError, TypeError):
            effective_text = expires_text = None

        severity = props.get("severity") or "Unknown"
        if severity not in SEVERITY_ORDER:
            severity = "Unknown"

        alerts.append({
            "event": props.get("event") or "Weather Alert",
            "severity": severity,
            "headline": props.get("headline"),
            "description": to_paragraphs(props.get("description")),
            "instruction": to_paragraphs(props.get("instruction")),
            "effective": effective_text,
            "expires": expires_text,
            "area": props.get("areaDesc"),
        })

    alerts.sort(key=lambda alert: SEVERITY_ORDER.index(alert["severity"]))
    return {"available": True, "alerts": alerts}
