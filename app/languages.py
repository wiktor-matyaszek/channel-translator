"""Suggests target languages from the countries your viewers watch from (YouTube Analytics API).

Optional: the setup wizard offers it after sign-in, "advanced/Suggest languages.bat" runs it on its own.
The sign-in is separate from the main one, read-only and used once: nothing is saved to disk, and people
who skip the suggestion never have to enable the Analytics API.

YouTube reports countries, not languages, so the shares are estimates: each country counts towards the
languages spoken there (COUNTRY_LANGS). Viewers abroad can also be speakers of the channel's own language.
"""
import datetime as dt

from common import CLIENT_SECRET, t

SCOPES = ["https://www.googleapis.com/auth/youtube.readonly"]   # the only scope reports.query requires
ENABLE_URL = "https://console.cloud.google.com/apis/library/youtubeanalytics.googleapis.com"
DAYS = 365
MIN_VIEWS = 100      # fewer views from other languages: too little to suggest anything
MIN_SHARE = 0.01     # a language below 1% of them is not suggested

# Rough share of each country's viewers per language (main languages only; they do not have to add up to 1)
COUNTRY_LANGS = {
    # Europe
    "AL": {"sq": 1}, "AT": {"de": 1}, "BA": {"bs": 1}, "BE": {"nl": .6, "fr": .4}, "BG": {"bg": 1}, "BY": {"ru": 1},
    "CH": {"de": .65, "fr": .25, "it": .1}, "CY": {"el": 1}, "CZ": {"cs": 1}, "DE": {"de": 1}, "DK": {"da": 1},
    "EE": {"et": .7, "ru": .3}, "ES": {"es": 1}, "FI": {"fi": 1}, "FR": {"fr": 1}, "GB": {"en": 1}, "GR": {"el": 1},
    "HR": {"hr": 1}, "HU": {"hu": 1}, "IE": {"en": 1}, "IS": {"is": 1}, "IT": {"it": 1}, "LT": {"lt": 1},
    "LU": {"fr": .6, "de": .4}, "LV": {"lv": .65, "ru": .35}, "MD": {"ro": .8, "ru": .2}, "ME": {"sr": 1}, "MK": {"mk": 1},
    "MT": {"en": 1}, "NL": {"nl": 1}, "NO": {"no": 1}, "PL": {"pl": 1}, "PT": {"pt": 1}, "RO": {"ro": 1}, "RS": {"sr": 1},
    "RU": {"ru": 1}, "SE": {"sv": 1}, "SI": {"sl": 1}, "SK": {"sk": 1}, "UA": {"uk": .75, "ru": .25}, "XK": {"sq": 1},
    # Americas
    "AR": {"es": 1}, "BO": {"es": 1}, "BR": {"pt": 1}, "CA": {"en": .78, "fr": .22}, "CL": {"es": 1}, "CO": {"es": 1},
    "CR": {"es": 1}, "CU": {"es": 1}, "DO": {"es": 1}, "EC": {"es": 1}, "GT": {"es": 1}, "HN": {"es": 1}, "JM": {"en": 1},
    "MX": {"es": 1}, "NI": {"es": 1}, "PA": {"es": 1}, "PE": {"es": 1}, "PR": {"es": 1}, "PY": {"es": 1}, "SV": {"es": 1},
    "TT": {"en": 1}, "US": {"en": .87, "es": .13}, "UY": {"es": 1}, "VE": {"es": 1},
    # Asia and Oceania
    "AM": {"hy": 1}, "AU": {"en": 1}, "AZ": {"az": 1}, "BD": {"bn": 1}, "GE": {"ka": 1}, "HK": {"zh-HK": 1}, "ID": {"id": 1},
    "IN": {"hi": .6, "en": .15}, "JP": {"ja": 1}, "KG": {"ru": .6, "ky": .4}, "KH": {"km": 1}, "KR": {"ko": 1},
    "KZ": {"ru": .6, "kk": .4}, "LA": {"lo": 1}, "LK": {"si": .8, "ta": .2}, "MM": {"my": 1}, "MN": {"mn": 1}, "MY": {"ms": 1},
    "NP": {"ne": 1}, "NZ": {"en": 1}, "PH": {"fil": .6, "en": .4}, "PK": {"ur": 1}, "SG": {"en": 1}, "TH": {"th": 1},
    "TW": {"zh-TW": 1}, "UZ": {"uz": .8, "ru": .2}, "VN": {"vi": 1},
    # Middle East and Africa
    "AE": {"ar": .5, "en": .5}, "BH": {"ar": 1}, "CI": {"fr": 1}, "CM": {"fr": 1}, "DZ": {"ar": .8, "fr": .2}, "EG": {"ar": 1},
    "ET": {"am": 1}, "GH": {"en": 1}, "IL": {"iw": 1}, "IQ": {"ar": 1}, "IR": {"fa": 1}, "JO": {"ar": 1}, "KE": {"en": .6, "sw": .4},
    "KW": {"ar": 1}, "LB": {"ar": 1}, "LY": {"ar": 1}, "MA": {"ar": .75, "fr": .25}, "NG": {"en": 1}, "OM": {"ar": 1},
    "PS": {"ar": 1}, "QA": {"ar": 1}, "SA": {"ar": 1}, "SN": {"fr": 1}, "SY": {"ar": 1}, "TN": {"ar": .8, "fr": .2},
    "TR": {"tr": 1}, "TZ": {"sw": 1}, "UG": {"en": 1}, "YE": {"ar": 1}, "ZA": {"en": 1},
}
# Different codes for the same language: people type one, YouTube may list the other
SAME = (("iw", "he"), ("zh-CN", "zh-Hans"), ("zh-TW", "zh-Hant"), ("no", "nb"), ("fil", "tl"), ("id", "in"))
# If YouTube has no code for a country's variant, the closest one
CLOSEST = {"zh-HK": "zh-TW", "sr": "sr-Latn"}


class AnalyticsDisabled(Exception):
    """The YouTube Analytics API is not enabled in the user's Google Cloud project."""


def youtube_code(lang: str, known) -> str | None:
    """The code from `known` that means the same language: exact, other letter case, or the other name (he = iw)."""
    by_lower = {c.lower(): c for c in known}
    names = next((pair for pair in SAME if lang.lower() in (x.lower() for x in pair)), (lang,))
    return next((by_lower[x.lower()] for x in (lang, *names) if x.lower() in by_lower), None)


def resolve(langs: list[str], known) -> tuple[list[str], list[str]]:
    """(codes as YouTube writes them, without repeats; codes it does not know)"""
    found = [(l, youtube_code(l, known)) for l in langs]
    return list(dict.fromkeys(c for _, c in found if c)), [l for l, c in found if not c]


def base(lang: str) -> str:
    return {"he": "iw", "nb": "no"}.get(lang.lower(), lang.lower()).split("-")[0]


def suggest(countries: list[tuple[str, int]], source: str, targets: list[str], supported: set[str]) -> dict:
    """Languages of the viewers, most watched first. `share` is the part of all views from other languages.

    Returns {"languages": [{"lang", "share", "have"}], "views": views from other languages, "source_views": ...}.
    """
    views, source_views = {}, 0.0
    for country, n in countries:
        for lang, part in COUNTRY_LANGS.get(country, {}).items():
            if base(lang) == base(source):
                source_views += n * part
            else:
                views[lang] = views.get(lang, 0.0) + n * part
    total = sum(views.values())
    have = {base(x) for x in targets}
    out = []
    for lang, n in sorted(views.items(), key=lambda x: (-x[1], x[0])):
        code = youtube_code(lang, supported) or youtube_code(CLOSEST.get(lang, lang), supported)
        if code and n / total >= MIN_SHARE:
            out.append({"lang": code, "share": n / total, "have": base(lang) in have})
    return {"languages": out, "views": round(total), "source_views": round(source_views)}


def parse_choice(answer: str, new: list[str], supported: set[str]) -> tuple[list[str], list[str]]:
    """What the user typed -> (codes to add, codes YouTube does not know). "" = all the new ones, "n" = none."""
    answer = answer.strip()
    if not answer:
        return list(new), []
    if answer.lower() in ("n", "nie", "no", "nein"):
        return [], []
    return resolve([x for x in answer.replace(";", ",").replace(" ", ",").split(",") if x], supported)


# ---------------------------------------------------------------- Google (read-only)

def sign_in():
    """One-time read-only sign-in. The credentials stay in memory: no file, no refresh token.
    Do not revoke them afterwards: Google would revoke the whole app, including the main sign-in."""
    from google_auth_oauthlib.flow import InstalledAppFlow
    flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_SECRET), SCOPES)
    return flow.run_local_server(
        port=0, access_type="online", prompt="consent",
        success_message=t("Gotowe. Możesz zamknąć tę kartę i wrócić do okna Channel Translator.",
                          "Done. You can close this tab and go back to the Channel Translator window."))


def services(creds):
    """(YouTube Data API, YouTube Analytics API) clients."""
    from googleapiclient.discovery import build
    return (build("youtube", "v3", credentials=creds, cache_discovery=False),
            build("youtubeAnalytics", "v2", credentials=creds, cache_discovery=False))


def fetch_countries(analytics, today: dt.date | None = None) -> list[tuple[str, int]]:
    """[(country code, views)] for the last year."""
    from googleapiclient.errors import HttpError
    today = today or dt.date.today()
    try:
        r = analytics.reports().query(
            ids="channel==MINE", startDate=(today - dt.timedelta(days=DAYS)).isoformat(), endDate=today.isoformat(),
            metrics="views", dimensions="country", sort="-views").execute()
    except HttpError as e:
        reason = str(getattr(e, "content", b"")) + str(e)
        if any(x in reason for x in ("accessNotConfigured", "SERVICE_DISABLED", "has not been used in project")):
            raise AnalyticsDisabled from None
        raise
    return [(row[0], int(row[1])) for row in r.get("rows") or []]
