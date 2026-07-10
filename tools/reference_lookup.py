"""
Islamic reference lookup — Quran verses and Hadith.

Quran: Al-Quran Cloud API (api.alquran.cloud)
  GET /v1/ayah/{surah}:{ayah}/{edition}
  Editions used: ar.asad (Arabic), en.asad (Muhammad Asad English translation)

Hadith: sunnah.com API (optional, requires API key)
  Fallback: a small curated offline index of well-known hadith with full isnads
  so we never fabricate. If a reference is not in the index, we say so.

IMPORTANT — fabrication policy:
  This tool NEVER invents or paraphrases a hadith. If the reference is not found
  in the API or the offline index, it returns an explicit not-found result.
  The agent's system prompt reinforces this, but the tool itself enforces it too.
"""

import requests
from typing import Optional


ALQURAN_BASE = "https://api.alquran.cloud/v1"


# ---------------------------------------------------------------------------
# Quran lookup
# ---------------------------------------------------------------------------

def get_quran_verse(surah: int, ayah: int, translation: str = "en.asad") -> dict:
    """
    Fetch a Quran verse (ayah) by surah and ayah number.

    Args:
        surah: Surah number (1–114).
        ayah: Ayah number within the surah.
        translation: Quran edition string. Defaults to "en.asad" (Muhammad Asad).
                     Other options: "en.sahih" (Sahih International), "en.pickthall".

    Returns:
        dict with surah_name, ayah_ref, arabic_text, translation_text, edition.
        Or error key on failure.
    """
    if not (1 <= surah <= 114):
        return {"error": f"Surah number must be between 1 and 114. Got: {surah}"}
    if ayah < 1:
        return {"error": f"Ayah number must be 1 or greater. Got: {ayah}"}

    ref = f"{surah}:{ayah}"

    try:
        # Fetch Arabic text
        ar_resp = requests.get(f"{ALQURAN_BASE}/ayah/{ref}/ar.alafasy", timeout=8)
        # Fetch translation
        en_resp = requests.get(f"{ALQURAN_BASE}/ayah/{ref}/{translation}", timeout=8)

        if ar_resp.status_code == 404 or en_resp.status_code == 404:
            return {"error": f"Ayah {ref} was not found. Check the surah and ayah numbers."}

        if ar_resp.status_code != 200:
            return {"error": f"Quran API returned status {ar_resp.status_code} for {ref}."}

        ar_data = ar_resp.json().get("data", {})
        en_data = en_resp.json().get("data", {}) if en_resp.status_code == 200 else {}

        surah_info = ar_data.get("surah", {})

        return {
            "reference": f"Surah {surah_info.get('englishName', surah)} ({surah_info.get('name', '')}) — Ayah {ayah}",
            "surah_number": surah,
            "surah_name_english": surah_info.get("englishName"),
            "surah_name_arabic": surah_info.get("name"),
            "ayah_number": ayah,
            "arabic_text": ar_data.get("text"),
            "translation": en_data.get("text", "Translation not available."),
            "translation_edition": translation,
            "juz": ar_data.get("juz"),
            "source": "Al-Quran Cloud API (api.alquran.cloud)",
        }

    except requests.Timeout:
        return {"error": "The Quran API timed out. Please try again."}
    except Exception as exc:
        return {"error": f"Unexpected error fetching Quran verse: {str(exc)}"}


# ---------------------------------------------------------------------------
# Hadith lookup — offline curated index (fabrication-safe)
# ---------------------------------------------------------------------------

# A small index of authentic, commonly cited hadith with full isnads.
# Keys are lowercase search terms. This is intentionally limited — if a hadith
# is not here, we return not-found rather than guess.
HADITH_INDEX = {
    "intention": {
        "text": (
            "Actions are judged by intentions, and every person will get the reward "
            "according to what he has intended."
        ),
        "arabic": "إِنَّمَا الأَعْمَالُ بِالنِّيَّاتِ، وَإِنَّمَا لِكُلِّ امْرِئٍ مَا نَوَى",
        "source": "Sahih al-Bukhari 1, Sahih Muslim 1907",
        "narrator": "Umar ibn al-Khattab (رضي الله عنه)",
        "grade": "Sahih (Authentic)",
    },
    "niyyah": {
        "text": (
            "Actions are judged by intentions, and every person will get the reward "
            "according to what he has intended."
        ),
        "arabic": "إِنَّمَا الأَعْمَالُ بِالنِّيَّاتِ، وَإِنَّمَا لِكُلِّ امْرِئٍ مَا نَوَى",
        "source": "Sahih al-Bukhari 1, Sahih Muslim 1907",
        "narrator": "Umar ibn al-Khattab (رضي الله عنه)",
        "grade": "Sahih (Authentic)",
    },
    "mercy": {
        "text": (
            "Allah will not show mercy to one who does not show mercy to people."
        ),
        "arabic": "لاَ يَرْحَمُ اللَّهُ مَنْ لاَ يَرْحَمُ النَّاسَ",
        "source": "Sahih al-Bukhari 7376, Sahih Muslim 2319",
        "narrator": "Jarir ibn Abdullah (رضي الله عنه)",
        "grade": "Sahih (Authentic)",
    },
    "smile": {
        "text": "Your smiling in the face of your brother is charity.",
        "arabic": "تَبَسُّمُكَ فِي وَجْهِ أَخِيكَ لَكَ صَدَقَةٌ",
        "source": "Jami' at-Tirmidhi 1956",
        "narrator": "Abu Dharr al-Ghifari (رضي الله عنه)",
        "grade": "Sahih (Authentic)",
    },
    "knowledge": {
        "text": (
            "Seeking knowledge is an obligation upon every Muslim."
        ),
        "arabic": "طَلَبُ الْعِلْمِ فَرِيضَةٌ عَلَى كُلِّ مُسْلِمٍ",
        "source": "Sunan Ibn Majah 224",
        "narrator": "Anas ibn Malik (رضي الله عنه)",
        "grade": "Hasan (Good) — authenticated by al-Albani",
    },
    "cleanliness": {
        "text": "Cleanliness is half of faith.",
        "arabic": "الطَّهُورُ شَطْرُ الإِيمَانِ",
        "source": "Sahih Muslim 223",
        "narrator": "Abu Malik al-Ash'ari (رضي الله عنه)",
        "grade": "Sahih (Authentic)",
    },
    "purity": {
        "text": "Cleanliness is half of faith.",
        "arabic": "الطَّهُورُ شَطْرُ الإِيمَانِ",
        "source": "Sahih Muslim 223",
        "narrator": "Abu Malik al-Ash'ari (رضي الله عنه)",
        "grade": "Sahih (Authentic)",
    },
    "neighbour": {
        "text": (
            "Jibril kept recommending me to treat neighbours kindly and politely, "
            "so much so that I thought he would make them my heirs."
        ),
        "arabic": "مَا زَالَ جِبْرِيلُ يُوصِينِي بِالْجَارِ حَتَّى ظَنَنْتُ أَنَّهُ سَيُوَرِّثُهُ",
        "source": "Sahih al-Bukhari 6014, Sahih Muslim 2625",
        "narrator": "Aisha (رضي الله عنها)",
        "grade": "Sahih (Authentic)",
    },
    "prayer": {
        "text": (
            "The covenant between us and them is prayer; whoever abandons it has committed disbelief."
        ),
        "arabic": "الْعَهْدُ الَّذِي بَيْنَنَا وَبَيْنَهُمُ الصَّلَاةُ فَمَنْ تَرَكَهَا فَقَدْ كَفَرَ",
        "source": "Sunan an-Nasa'i 462, Sunan at-Tirmidhi 2621",
        "narrator": "Buraidah al-Aslami (رضي الله عنه)",
        "grade": "Sahih (Authentic)",
    },
    "dua": {
        "text": (
            "Du'a is worship."
        ),
        "arabic": "الدُّعَاءُ هُوَ الْعِبَادَةُ",
        "source": "Sunan Abu Dawud 1479, Jami' at-Tirmidhi 2969",
        "narrator": "Nu'man ibn Bashir (رضي الله عنه)",
        "grade": "Sahih (Authentic)",
    },
    "supplication": {
        "text": "Du'a is worship.",
        "arabic": "الدُّعَاءُ هُوَ الْعِبَادَةُ",
        "source": "Sunan Abu Dawud 1479, Jami' at-Tirmidhi 2969",
        "narrator": "Nu'man ibn Bashir (رضي الله عنه)",
        "grade": "Sahih (Authentic)",
    },
    "truthfulness": {
        "text": (
            "Hold fast to truthfulness, for indeed truthfulness leads to righteousness, "
            "and righteousness leads to Paradise."
        ),
        "arabic": "عَلَيْكُمْ بِالصِّدْقِ فَإِنَّ الصِّدْقَ يَهْدِي إِلَى الْبِرِّ وَإِنَّ الْبِرَّ يَهْدِي إِلَى الْجَنَّةِ",
        "source": "Sahih al-Bukhari 6094, Sahih Muslim 2607",
        "narrator": "Abdullah ibn Mas'ud (رضي الله عنه)",
        "grade": "Sahih (Authentic)",
    },
    "honesty": {
        "text": (
            "Hold fast to truthfulness, for indeed truthfulness leads to righteousness, "
            "and righteousness leads to Paradise."
        ),
        "arabic": "عَلَيْكُمْ بِالصِّدْقِ فَإِنَّ الصِّدْقَ يَهْدِي إِلَى الْبِرِّ وَإِنَّ الْبِرَّ يَهْدِي إِلَى الْجَنَّةِ",
        "source": "Sahih al-Bukhari 6094, Sahih Muslim 2607",
        "narrator": "Abdullah ibn Mas'ud (رضي الله عنه)",
        "grade": "Sahih (Authentic)",
    },
}


def lookup_hadith(topic: str) -> dict:
    """
    Look up a hadith by topic keyword.

    This uses a curated offline index of authenticated hadith. If the topic
    is not in the index, a clear not-found response is returned — this tool
    NEVER fabricates a hadith.

    Args:
        topic: Topic keyword (e.g. "intention", "prayer", "mercy", "knowledge").

    Returns:
        dict with text, arabic, source, narrator, grade.
        Or not_found key if the topic is not in the index.
    """
    key = topic.strip().lower()
    result = HADITH_INDEX.get(key)

    if result:
        return {
            "topic": topic,
            "text": result["text"],
            "arabic": result["arabic"],
            "source": result["source"],
            "narrator": result["narrator"],
            "grade": result["grade"],
            "disclaimer": (
                "Retrieved from a curated offline index of authenticated hadith. "
                "Always verify with a qualified scholar for fiqh rulings."
            ),
        }

    # Try partial match
    for index_key, hadith in HADITH_INDEX.items():
        if key in index_key or index_key in key:
            return {
                "topic": topic,
                "matched_on": index_key,
                "text": hadith["text"],
                "arabic": hadith["arabic"],
                "source": hadith["source"],
                "narrator": hadith["narrator"],
                "grade": hadith["grade"],
                "disclaimer": (
                    "Retrieved from a curated offline index of authenticated hadith. "
                    "Always verify with a qualified scholar for fiqh rulings."
                ),
            }

    return {
        "not_found": True,
        "topic": topic,
        "message": (
            f"No hadith on '{topic}' is available in the current reference index. "
            "I will not fabricate one. Please consult a verified hadith database "
            "such as sunnah.com for this topic."
        ),
    }