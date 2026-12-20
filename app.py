import json
from urllib.parse import unquote
from zoneinfo import ZoneInfo

from alerts import get_alerts
from buoy import get_wave_data
from moon import get_moon_phase
from flask import Flask, render_template, request
from weather import DEFAULT_LOCATION, LOCATIONS, get_weather_data

app = Flask(__name__)

# A searched or "Use my location" place. The browser keeps it in this cookie
# (never in the URL), so its coordinates don't show up in access logs, and the
# server only reads it per request: nothing is logged or stored here.
CUSTOM_KEY = "custom"
CUSTOM_COOKIE = "custom_location"
DEFAULT_TIMEZONE = "America/Chicago"


def parse_custom_location(cookie_value):
    """Validate the custom location cookie. Returns a location dict or None."""
    if not cookie_value:
        return None
    try:
        data = json.loads(unquote(cookie_value))
        lat = round(float(data["lat"]), 2)
        lon = round(float(data["lon"]), 2)
    except (ValueError, TypeError, KeyError):
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None

    timezone_name = str(data.get("tz") or "")
    try:
        ZoneInfo(timezone_name)
    except (ValueError, KeyError, OSError):
        timezone_name = DEFAULT_TIMEZONE

    country = str(data.get("cc") or "").upper()[:2]
    return {
        "name": str(data.get("name") or "My location")[:60],
        "latitude": lat,
        "longitude": lon,
        "timezone": timezone_name,
        "country_code": country or None,  # unknown for "Use my location"
        "custom": True,
    }


def selected_location():
    """Return (key, location) for the dropdown selection."""
    location_key = request.args.get("location", DEFAULT_LOCATION)
    if location_key == CUSTOM_KEY:
        custom = parse_custom_location(request.cookies.get(CUSTOM_COOKIE))
        if custom:
            return CUSTOM_KEY, custom
    if location_key not in LOCATIONS:
        location_key = DEFAULT_LOCATION
    return location_key, LOCATIONS[location_key]


@app.route("/")
def index():
    location_key, location = selected_location()
    custom = parse_custom_location(request.cookies.get(CUSTOM_COOKIE))

    weather = get_weather_data(location)
    wave = get_wave_data()
    return render_template(
        "index.html",
        weather=weather,
        wave=wave,
        moon=get_moon_phase(),
        alerts=get_alerts(location),
        locations=LOCATIONS,
        custom_location=custom,
        selected_location=location_key,
    )


# Just the alerts banner, so the page can refresh it without reloading
@app.route("/alerts")
def alerts():
    _, location = selected_location()
    return render_template("_alerts.html", alerts=get_alerts(location))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
