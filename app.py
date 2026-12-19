from alerts import get_alerts
from buoy import get_wave_data
from moon import get_moon_phase
from flask import Flask, render_template, request
from weather import DEFAULT_LOCATION, LOCATIONS, get_weather_data

app = Flask(__name__)


def selected_location_key():
    location_key = request.args.get("location", DEFAULT_LOCATION)
    return location_key if location_key in LOCATIONS else DEFAULT_LOCATION


@app.route("/")
def index():
    location_key = selected_location_key()

    weather = get_weather_data(location_key)
    wave = get_wave_data()
    return render_template(
        "index.html",
        weather=weather,
        wave=wave,
        moon=get_moon_phase(),
        alerts=get_alerts(LOCATIONS[location_key]),
        locations=LOCATIONS,
        selected_location=location_key,
    )


# Just the alerts banner, so the page can refresh it without reloading
@app.route("/alerts")
def alerts():
    location_key = selected_location_key()
    return render_template("_alerts.html", alerts=get_alerts(LOCATIONS[location_key]))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
