# LOWeather

## LOWeather is a small app that will combine weather conditions from a specific location with current wave conditions on Lake of the Woods.

 - Weather defaults to Wheeler's Point, where the Rainy River meets the Lake of the Woods. A dropdown switches to Lino Lakes (55014), and users can also tap **Use my location** or search a city / ZIP.
 - The current wave conditions come from a Wave Buoy located in the middle of Big Traverse Bay on Lake of the Woods (fixed, not affected by the location).
 - Severe weather alerts from the National Weather Service appear in a banner at the top (US locations only).

## How it works

 - `app.py` - Flask web app: the page (`/`) and the alerts banner (`/alerts`, refreshed by the page every 5 minutes). Also reads the user's searched / device location from a cookie.
 - `weather.py` - Current weather, hourly and 5 day forecast, and past 5 days of precipitation and snow depth from the [Open-Meteo API](https://open-meteo.com/) (no API key needed). Preset locations are in `LOCATIONS`; add an entry there to add one to the dropdown.
 - `alerts.py` - Active alerts from the [NWS API](https://www.weather.gov/documentation/services-web-api) (`api.weather.gov`), sorted and colored by severity. Preset locations are cached on disk for 5 minutes (shared by all workers) so NWS is asked at most once per 5 minutes per location.
 - `moon.py` - Moon phase name and % lit, calculated from the date (no API)
 - `buoy.py` - Gets the latest wave height and direction from the Obscape buoy portal (uses the API key in the file)
 - `templates/index.html`, `templates/_alerts.html` and `static/` - The page layout, alerts banner, styling and icon
 - `open-mateo.py` - Old standalone test script, not used by the app

### Requirements

 - Python packages: `flask` and `gunicorn` (listed in `requirements.txt`). Everything else uses the Python standard library.
 - The server needs outbound internet access to `api.open-meteo.com`, `api.weather.gov` and `obscape.com`.
 - City / ZIP search runs in the user's browser and calls `geocoding-api.open-meteo.com` directly (search terms never reach the server).
 - The app runs on port **8090**.
 - **Use my location needs HTTPS.** Browsers only share location over `https://` (or `localhost`). Over plain `http://<server-ip>:8090` the button shows a message suggesting city / ZIP search instead. Put the app behind a reverse proxy with a certificate (for example Caddy or nginx) to enable it.

### Privacy

 - Searched and "Use my location" places are rounded to 2 decimals and kept in a cookie on the user's device (30 days), never in the URL, so they don't appear in access logs.
 - The server reads that cookie per request and does not log or store the coordinates (only the preset locations are cached for alerts).
 - For "Use my location", the browser looks up the nearest city from the rounded coordinates with the NWS `points` API (shown as "My location: Baudette, MN"). Outside the US, or if the lookup fails, it shows "My location".

## Installing with Docker (recommended)

These steps work on any Linux server. Other operating systems work too if Docker is installed.

### 1. Install Docker and Docker Compose

Follow the official instructions for your OS: https://docs.docker.com/engine/install/

Check that it's installed:

```bash
docker --version
docker compose version
```

(Optional) Let your user run Docker without `sudo`, then log out and back in:

```bash
sudo usermod -aG docker $USER
```

### 2. Get the code

```bash
git clone https://github.com/kennyehh/LOWeather.git
cd LOWeather
```

### 3. Set the NWS contact

NWS asks every app to identify itself with a contact address. Create a file named `.env` next to `docker-compose.yml`:

```bash
echo "NWS_CONTACT=you@example.com" > .env
```

It's sent in the `User-Agent` header as `(LOWeather, you@example.com)`. Without it the app still works and sends `(LOWeather)`. Don't commit `.env`.

### 4. Build and start the app

```bash
docker compose up -d --build
```

 - `--build` builds the image from the `Dockerfile`
 - `-d` runs it in the background
 - `restart: unless-stopped` in `docker-compose.yml` makes it start again automatically after a reboot or crash

### 5. Check that it's running

```bash
docker compose ps
docker compose logs -f
```

Then open a browser to:

```
http://<server-ip>:8090
```

If the page doesn't load from another device, make sure port 8090 is open in the server's firewall. For example:

```bash
# Fedora / RHEL (firewalld)
sudo firewall-cmd --permanent --add-port=8090/tcp
sudo firewall-cmd --reload

# Ubuntu / Debian (ufw)
sudo ufw allow 8090/tcp
```

### Updating to a new version

```bash
cd LOWeather
git pull
docker compose up -d --build
```

### Stopping / removing

```bash
docker compose down
```

### Changing the port

To use a different port on the host, change only the left side of the port mapping in `docker-compose.yml`. For example, to serve on port 80:

```yaml
    ports:
      - "80:8090"
```

Then run `docker compose up -d` again.

## Running without Docker (for testing)

Requires Python 3.

```bash
git clone https://github.com/kennyehh/LOWeather.git
cd LOWeather
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

Run with the Flask development server (port 5000):

```bash
python app.py
```

Or run with gunicorn, the same way the Docker container does (port 8090, Linux/macOS only):

```bash
gunicorn --bind 0.0.0.0:8090 --workers 3 --timeout 60 app:app
```
