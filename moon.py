import math
from datetime import datetime, timezone

# Average length of a lunar cycle (new moon to new moon) in days
SYNODIC_MONTH = 29.530588853
# A known new moon: January 6, 2000 at 18:14 UTC
KNOWN_NEW_MOON = datetime(2000, 1, 6, 18, 14, tzinfo=timezone.utc)

PHASE_NAMES = [
    "New Moon",
    "Waxing Crescent",
    "First Quarter",
    "Waxing Gibbous",
    "Full Moon",
    "Waning Gibbous",
    "Last Quarter",
    "Waning Crescent",
]

def get_moon_phase(now=None):
    now = now or datetime.now(timezone.utc)

    days_since_new = (now - KNOWN_NEW_MOON).total_seconds() / 86400
    # 0 = new moon, 0.25 = first quarter, 0.5 = full moon, 0.75 = last quarter
    phase = (days_since_new % SYNODIC_MONTH) / SYNODIC_MONTH

    # Each name covers 1/8 of the cycle, centered on its exact phase
    name = PHASE_NAMES[round(phase * 8) % 8]
    illumination = round((1 - math.cos(2 * math.pi * phase)) / 2 * 100)

    return {
        "name": name,
        "illumination": illumination,
        "age_days": round(phase * SYNODIC_MONTH, 1),
    }
