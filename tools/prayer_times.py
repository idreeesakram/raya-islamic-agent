"""
Prayer times tool — hits the Aladhan public API.
https://aladhan.com/prayer-times-api
"""

import requests
from datetime import datetime


ALADHAN_BASE = "https://api.aladhan.com/v1"

# Calculation method codes (Aladhan convention)
METHODS = {
    "MWL": 3,       # Muslim World League
    "ISNA": 2,      # Islamic Society of North America
    "Egypt": 5,     # Egyptian General Authority
    "Makkah": 4,    # Umm Al-Qura, Makkah
    "Karachi": 1,   # University of Islamic Sciences, Karachi
    "Tehran": 7,    # Institute of Geophysics, Tehran
    "Jafari": 0,    # Shia Ithna-Ashari
}


def get_prayer_times(city: str, country: str, date: str = None, method: str = "MWL") -> dict:
    """
    Fetch five daily prayer times for a given city.

    Args:
        city: City name (e.g. "London", "Chennai", "New York")
        country: Country name or ISO code (e.g. "India", "UK", "US")
        date: Date string in DD-MM-YYYY format. Defaults to today.
        method: Calculation method name (default "MWL"). One of MWL, ISNA,
                Egypt, Makkah, Karachi, Tehran, Jafari.

    Returns:
        dict with keys: city, country, date, method, timings (dict of prayer→time),
        or error key if something went wrong.
    """
    if date is None:
        date = datetime.today().strftime("%d-%m-%Y")

    method_code = METHODS.get(method, METHODS["MWL"])

    try:
        resp = requests.get(
            f"{ALADHAN_BASE}/timingsByCity",
            params={
                "city": city,
                "country": country,
                "method": method_code,
                "date": date,
            },
            timeout=8,
        )

        if resp.status_code == 400:
            return {"error": f"City '{city}' in '{country}' was not recognised by the prayer times API."}

        if resp.status_code != 200:
            return {"error": f"Prayer times API returned status {resp.status_code}. Please try again."}

        data = resp.json().get("data", {})
        timings_raw = data.get("timings", {})

        # Keep only the five fard prayers + Sunrise/Midnight for context
        keep = ["Fajr", "Sunrise", "Dhuhr", "Asr", "Maghrib", "Isha", "Midnight"]
        timings = {k: v for k, v in timings_raw.items() if k in keep}

        date_info = data.get("date", {}).get("readable", date)
        hijri_info = data.get("date", {}).get("hijri", {})
        hijri_str = (
            f"{hijri_info.get('day')} {hijri_info.get('month', {}).get('en')} "
            f"{hijri_info.get('year')} AH"
            if hijri_info else None
        )

        return {
            "city": city,
            "country": country,
            "date_gregorian": date_info,
            "date_hijri": hijri_str,
            "method": method,
            "timings": timings,
        }

    except requests.Timeout:
        return {"error": "The prayer times API timed out. Please try again."}
    except Exception as exc:
        return {"error": f"Unexpected error fetching prayer times: {str(exc)}"}