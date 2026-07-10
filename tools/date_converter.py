"""
Hijri ↔ Gregorian date converter — uses the Aladhan calendar API.
https://aladhan.com/calendar-api
"""

import requests
from datetime import datetime


ALADHAN_BASE = "https://api.aladhan.com/v1"


def gregorian_to_hijri(date: str) -> dict:
    """
    Convert a Gregorian date to Hijri (Islamic calendar).

    Args:
        date: Date in DD-MM-YYYY format. Pass "today" to use today's date.

    Returns:
        dict with gregorian, hijri (day/month/year/month_name_en/month_name_ar), weekday.
        Or error key on failure.
    """
    if date.lower() == "today":
        date = datetime.today().strftime("%d-%m-%Y")

    try:
        resp = requests.get(
            f"{ALADHAN_BASE}/gToH",
            params={"date": date},
            timeout=8,
        )

        if resp.status_code != 200:
            return {"error": f"Date converter API returned status {resp.status_code} for date '{date}'."}

        data = resp.json().get("data", {})
        hijri = data.get("hijri", {})
        gregorian = data.get("gregorian", {})

        return {
            "gregorian_date": gregorian.get("date"),
            "gregorian_weekday": gregorian.get("weekday", {}).get("en"),
            "hijri_day": hijri.get("day"),
            "hijri_month_number": hijri.get("month", {}).get("number"),
            "hijri_month_en": hijri.get("month", {}).get("en"),
            "hijri_month_ar": hijri.get("month", {}).get("ar"),
            "hijri_year": hijri.get("year"),
            "hijri_designation": hijri.get("designation", {}).get("abbreviated", "AH"),
            "hijri_full": f"{hijri.get('day')} {hijri.get('month', {}).get('en')} {hijri.get('year')} AH",
        }

    except requests.Timeout:
        return {"error": "The date converter API timed out."}
    except Exception as exc:
        return {"error": f"Unexpected error converting date: {str(exc)}"}


def hijri_to_gregorian(day: int, month: int, year: int) -> dict:
    """
    Convert a Hijri date to Gregorian.

    Args:
        day: Hijri day (1–30)
        month: Hijri month number (1–12)
        year: Hijri year (e.g. 1446)

    Returns:
        dict with hijri_date, gregorian_date, gregorian_weekday.
        Or error key on failure.
    """
    date_str = f"{day:02d}-{month:02d}-{year}"

    try:
        resp = requests.get(
            f"{ALADHAN_BASE}/hToG",
            params={"date": date_str},
            timeout=8,
        )

        if resp.status_code != 200:
            return {"error": f"Date converter API returned status {resp.status_code} for Hijri date '{date_str}'."}

        data = resp.json().get("data", {})
        hijri = data.get("hijri", {})
        gregorian = data.get("gregorian", {})

        return {
            "hijri_date": f"{hijri.get('day')} {hijri.get('month', {}).get('en')} {hijri.get('year')} AH",
            "gregorian_date": gregorian.get("date"),
            "gregorian_day": gregorian.get("day"),
            "gregorian_month": gregorian.get("month"),
            "gregorian_year": gregorian.get("year"),
            "gregorian_weekday": gregorian.get("weekday", {}).get("en"),
        }

    except requests.Timeout:
        return {"error": "The date converter API timed out."}
    except Exception as exc:
        return {"error": f"Unexpected error converting Hijri date: {str(exc)}"}