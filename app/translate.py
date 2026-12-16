"""Translates video titles and descriptions (YouTube "localizations") on your channel with Gemini.

  python translate.py --auth-only            # sign in to YouTube once
  python translate.py --dry-run --limit 2    # preview translations without saving to YouTube
  python translate.py                        # normal run (what "2 - Translate.bat" does)
  python translate.py --video ID --force     # translate one video from scratch
  python translate.py --video ID --translations data/translations/ID.json
                                             # send translations written by you or an AI assistant (no Gemini)
"""

import argparse
import datetime as dt
import hashlib
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

import banner
from common import (CLIENT_SECRET, PREVIEW_DIR, TOKEN_FILE, QuotaExhausted, gemini_key, load_config,
                    load_state, log, log_ok, save_state, setup_console, setup_logging, t)

SCOPES = ["https://www.googleapis.com/auth/youtube.force-ssl"]
TITLE_MAX = 100          # YouTube limit (characters)
DESC_MAX_BYTES = 5000    # YouTube limit (UTF-8 bytes)
UPDATE_COST = 50         # videos.update in quota units


class Quota:
    """YouTube API unit counter. The quota day resets at midnight Pacific Time."""

    def __init__(self, state: dict, budget: int):
        self.state = state
        self.budget = budget
        today = dt.datetime.now(ZoneInfo("America/Los_Angeles")).date().isoformat()
        if state["quota"].get("date") != today:
            state["quota"] = {"date": today, "used": 0}

    @property
    def used(self) -> int:
        return self.state["quota"]["used"]

    def spend(self, units: int) -> None:
        self.state["quota"]["used"] += units

    def can(self, units: int) -> bool:
        return self.used + units <= self.budget

    def exhaust(self) -> None:
        self.state["quota"]["used"] = max(self.used, self.budget)


# ---------------------------------------------------------------- pure functions (testable)

def text_hash(*parts: str) -> str:
    return hashlib.sha256("\x00".join(parts).encode("utf-8")).hexdigest()[:16]


def same_lang(a: str | None, b: str | None) -> bool:
    return bool(a and b) and a.split("-")[0].lower() == b.split("-")[0].lower()


def plan_video(video: dict, targets: list[str], src_lang: str, vstate: dict, force: bool) -> tuple[list[str], str]:
    """Returns (languages to translate, reason for skipping or "").

    Never touches translations added by hand. A translation made by this script is refreshed only
    when the original title/description changed and nobody edited the translated version in Studio.
    """
    sn = video["snippet"]
    default = sn.get("defaultLanguage")
    if default and not same_lang(default, src_lang):
        return [], t(f"język domyślny filmu to {default}, a nie {src_lang}",
                     f"the video's default language is {default}, not {src_lang}")
    existing = video.get("localizations") or {}
    auto = vstate.get("auto", {})
    src_changed = vstate.get("src_hash") not in (None, text_hash(sn["title"], sn.get("description", "")))

    todo = []
    for lang in targets:
        if same_lang(lang, src_lang):
            continue
        if force or lang not in existing:
            todo.append(lang)
            continue
        loc = existing[lang]
        ours_untouched = auto.get(lang) == text_hash(loc.get("title", ""), loc.get("description", ""))
        if ours_untouched and src_changed:
            todo.append(lang)
    return todo, ""


def clean(text: str) -> str:
    # YouTube rejects < and > in titles and descriptions
    return text.replace("<", "‹").replace(">", "›")


def fit_title(title: str) -> str:
    s = " ".join(clean(title).split())
    if len(s) <= TITLE_MAX:
        return s
    cut = s[:TITLE_MAX]
    space = cut.rfind(" ")
    return (cut[:space] if space > TITLE_MAX * 0.6 else cut).rstrip(" -–—|,:;")


def fit_description(desc: str) -> str:
    d = clean(desc).strip()
    raw = d.encode("utf-8")
    if len(raw) <= DESC_MAX_BYTES:
        return d
    cut = raw[:DESC_MAX_BYTES].decode("utf-8", errors="ignore")
    newline = cut.rfind("\n")
    return (cut[:newline] if newline > len(cut) // 2 else cut).rstrip()


def leftover_lines(src: str, translated: str) -> list[str]:
    """Sentences of the original that the model copied untranslated (ignores links, hashtags and short names)."""
    out = {line.strip() for line in translated.splitlines()}
    return [line for line in (x.strip() for x in src.splitlines())
            if line in out and len(re.findall(r"[^\W\d_]{2,}", line)) >= 4
            and not re.search(r"https?://|^[#@]", line)]


def parse_json_reply(text: str) -> dict:
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    return json.loads(text)


def build_prompt(cfg: dict, title: str, desc: str, langs: list[str]) -> str:
    tr = cfg["translation"]
    dnt = ", ".join(tr.get("do_not_translate", [])) or "(none)"
    glossary = "\n".join(f"  - {k} → {v}" for k, v in tr.get("glossary", {}).items()) or "  (none)"
    context = tr.get("channel_context", "").strip()
    return f"""You are a professional YouTube localization specialist. Translate the video TITLE and DESCRIPTION below from {cfg["source_language"]} into each of these languages: {", ".join(langs)}.

Rules:
- Write it the way a native creator would title and describe this video for that market: natural and idiomatic, same promise, same tone, same level of curiosity. No word-for-word translation, and no clickbait that the original does not have.
- Title: at most 90 characters (hard limit {TITLE_MAX}). Keep the capitalization style and emoji of the original.
- Description: translate all human-readable text. Keep line breaks, blank lines, emoji, bullet characters and the overall layout exactly as in the original.
- Do NOT change: URLs, e-mail addresses, @handles, numbers, prices, promo codes. Keep timestamps (e.g. 00:00, 1:23:45) exactly and translate only the chapter names after them.
- Hashtags: translate topic hashtags into the hashtag people would actually use in that language (one word, no spaces, same letter case style as the original, correct spelling with all diacritics, e.g. #nápadynavidea, #idéesdevidéos). Keep #youtube, #shorts and hashtags that are names or brands unchanged. Keep the same number and position of hashtags.
- Never translate these names and terms: {dnt}
- Fixed translations (glossary):
{glossary}
- Never use the characters < and >.
{f"- Channel context: {context}" if context else ""}
Return ONLY a JSON object with exactly these keys: {", ".join(langs)}. Each value: {{"title": "...", "description": "..."}}.
If the description is empty, return an empty string for it.

=== TITLE ===
{title}

=== DESCRIPTION ===
{desc}
"""


# ---------------------------------------------------------------- Gemini

EXHAUSTED_MODELS: set[str] = set()   # models whose daily limit ran out during this run


class ModelUnavailable(Exception):
    """Model overloaded (503), removed (404) or keeps returning unreadable answers."""


def translate_gemini(cfg: dict, title: str, desc: str, langs: list[str]) -> dict:
    g = cfg.get("gemini", {})
    key = gemini_key(cfg)
    if not key:
        raise SystemExit(t("Brak klucza Gemini. Dodaj go w „1 - Setup.bat” (krok 2) albo tłumacz z asystentem AI: "
                           "AGENTS.md, punkt 4 (opcja --translations).",
                           "No Gemini key. Add one in '1 - Setup.bat' (step 2) or translate with an AI assistant: "
                           "AGENTS.md, section 4 (the --translations option)."))
    body = json.dumps({
        "contents": [{"role": "user", "parts": [{"text": build_prompt(cfg, title, desc, langs)}]}],
        "generationConfig": {"temperature": g.get("temperature", 0.4), "responseMimeType": "application/json"},
    }).encode("utf-8")

    reasons = []
    for model in g.get("models") or ["gemini-flash-latest", "gemini-flash-lite-latest"]:
        if model in EXHAUSTED_MODELS:
            continue
        try:
            return gemini_call(key, model, body)
        except QuotaExhausted:
            reason = t("dzienny limit wyczerpany", "daily limit used up")
        except ModelUnavailable as e:
            reason = str(e)
        EXHAUSTED_MODELS.add(model)
        reasons.append(f"{model}: {reason}")
        log.info(t("   %s: %s, próbuję następnego modelu", "   %s: %s, trying the next model"), model, reason)
    raise QuotaExhausted(t("Gemini niedostępny we wszystkich modelach", "Gemini unavailable in all models")
                         + " (" + "; ".join(reasons) + ")")


def gemini_call(key: str, model: str, body: bytes) -> dict:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    overloaded = 0
    for attempt in range(5):
        req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json", "x-goog-api-key": key})
        try:
            with urllib.request.urlopen(req, timeout=300) as resp:
                data = json.load(resp)
        except urllib.error.HTTPError as e:
            msg = e.read().decode("utf-8", errors="replace")
            if e.code == 429:
                if "PerDay" in msg:
                    raise QuotaExhausted(model) from None
                delay = re.search(r'"retryDelay":\s*"(\d+)', msg)
                wait = int(delay.group(1)) + 2 if delay else 60
                log.info(t("Gemini: limit na minutę, czekam %ss", "Gemini: per-minute limit, waiting %ss"), wait)
                time.sleep(wait)
                continue
            if e.code in (500, 502, 503, 504):
                overloaded += 1   # overload can last long: two short retries, then the next model
                if overloaded > 2:
                    raise ModelUnavailable(t(f"przeciążony (HTTP {e.code})", f"overloaded (HTTP {e.code})")) from None
                time.sleep(15 * overloaded)
                continue
            if e.code == 404:
                raise ModelUnavailable(t("model niedostępny (HTTP 404), zmień listę models w data/config.toml",
                                         "model not available (HTTP 404), change 'models' in data/config.toml")) from None
            if e.code in (400, 401, 403) and ("API_KEY" in msg or "API key" in msg):
                raise SystemExit(t("Klucz Gemini jest nieprawidłowy albo usunięty. Uruchom ponownie „1 - Setup.bat”.",
                                   "The Gemini key is invalid or deleted. Run '1 - Setup.bat' again.")) from None
            raise RuntimeError(f"Gemini HTTP {e.code}: {msg[:400]}") from None
        except (urllib.error.URLError, TimeoutError) as e:
            log.warning(t("Gemini: błąd sieci (%s), ponawiam", "Gemini: network error (%s), retrying"), e)
            time.sleep(20 * (attempt + 1))
            continue

        try:
            parts = data["candidates"][0]["content"]["parts"]
            return parse_json_reply("".join(p.get("text", "") for p in parts if not p.get("thought")))
        except (KeyError, IndexError, json.JSONDecodeError) as e:
            log.warning(t("Gemini: nieczytelna odpowiedź (%s), ponawiam", "Gemini: unreadable answer (%s), retrying"), e)
    raise ModelUnavailable(t("brak poprawnej odpowiedzi po 5 próbach", "no valid answer after 5 attempts"))


class Translator:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.batch = cfg["translation"].get("languages_per_request", 0) or 100

    def translate(self, title: str, desc: str, langs: list[str]) -> dict:
        out = {}
        for i in range(0, len(langs), self.batch):
            chunk = langs[i:i + self.batch]
            log.info(t("   tłumaczę: %s (zwykle 1-2 min)", "   translating: %s (usually 1-2 min)"), ", ".join(chunk))
            out.update(translate_gemini(self.cfg, title, desc, chunk))
        missing = [l for l in langs if not (out.get(l) or {}).get("title") or leftover_lines(desc, out[l].get("description", ""))]
        if missing:  # the model sometimes skips a language or leaves lines untranslated: one more try
            log.info(t("   niepełne tłumaczenie, ponawiam: %s", "   incomplete translation, retrying: %s"), ", ".join(missing))
            out.update(translate_gemini(self.cfg, title, desc, missing))
        for l in langs:
            if (out.get(l) or {}).get("title") and (left := leftover_lines(desc, out[l].get("description", ""))):
                log.warning(t("   %s: w opisie zostało nieprzetłumaczone: %s", "   %s: left untranslated in the description: %s"),
                            l, " | ".join(left))
        return {l: out[l] for l in langs if (out.get(l) or {}).get("title")}


# ---------------------------------------------------------------- YouTube

def youtube_client():
    from google.auth.exceptions import RefreshError
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES) if TOKEN_FILE.exists() else None
    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
        except RefreshError:
            log.info(t("Logowanie do YouTube wygasło (normalne co 7 dni). Otwieram przeglądarkę: wybierz konto i kliknij Kontynuuj.",
                       "YouTube sign-in expired (normal every 7 days). Opening the browser: pick the account and click Continue."))
            creds = None
    if not creds or not creds.valid:
        if not CLIENT_SECRET.exists():
            raise SystemExit(t("Brak data/client_secret.json. Uruchom „1 - Setup.bat”.",
                               "Missing data/client_secret.json. Run '1 - Setup.bat'."))
        flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_SECRET), SCOPES)
        creds = flow.run_local_server(
            port=0, access_type="offline", prompt="consent",
            success_message=t("Zalogowano. Możesz zamknąć tę kartę i wrócić do okna Channel Translator.",
                              "Signed in. You can close this tab and go back to the Channel Translator window."))
    TOKEN_FILE.write_text(creds.to_json(), encoding="utf-8")
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def api_reason(e: Exception) -> str:
    return str(getattr(e, "content", b"")) + str(e)


def is_quota_error(e: Exception) -> bool:
    return "quotaExceeded" in api_reason(e)


def explain_api_error(e: Exception) -> str | None:
    """Plain-language hint for the YouTube API errors beginners hit most."""
    r = api_reason(e)
    if "accessNotConfigured" in r or "has not been used in project" in r or "SERVICE_DISABLED" in r:
        return t("YouTube Data API v3 nie jest włączone w Twoim projekcie Google Cloud. Uruchom ponownie „1 - Setup.bat” (krok 1).",
                 "YouTube Data API v3 is not enabled in your Google Cloud project. Run '1 - Setup.bat' again (step 1).")
    if "youtubeSignupRequired" in r or "channelNotFound" in r:
        return t("To konto Google nie ma kanału. Uruchom „1 - Setup.bat” i przy logowaniu wybierz konto kanału.",
                 "This Google account has no channel. Run '1 - Setup.bat' and pick the channel's account when signing in.")
    if "insufficientPermissions" in r or "forbidden" in r:
        return t("Brak uprawnień do tego filmu albo kanału. Zaloguj się kontem, które jest właścicielem kanału.",
                 "No permission for this video or channel. Sign in with the account that owns the channel.")
    return None


def channel_info(yt) -> dict | None:
    ch = yt.channels().list(part="contentDetails,snippet", mine=True).execute()
    return (ch.get("items") or [None])[0]


def list_upload_ids(yt, quota: Quota) -> list[str]:
    item = channel_info(yt)
    quota.spend(1)
    if not item:
        raise SystemExit(t("To konto Google nie ma kanału. Uruchom „1 - Setup.bat” i przy logowaniu wybierz konto kanału.",
                           "This Google account has no channel. Run '1 - Setup.bat' and pick the channel's account."))
    log.info(t("Kanał: %s", "Channel: %s"), item["snippet"]["title"])
    uploads = item["contentDetails"]["relatedPlaylists"]["uploads"]
    ids, page = [], None
    while True:
        r = yt.playlistItems().list(part="contentDetails", playlistId=uploads, maxResults=50, pageToken=page).execute()
        quota.spend(1)
        ids += [i["contentDetails"]["videoId"] for i in r.get("items", [])]
        page = r.get("nextPageToken")
        if not page:
            return ids


def fetch_videos(yt, ids: list[str], quota: Quota) -> list[dict]:
    by_id = {}
    for i in range(0, len(ids), 50):
        r = yt.videos().list(part="snippet,localizations,status", id=",".join(ids[i:i + 50]), maxResults=50).execute()
        quota.spend(1)
        by_id.update({v["id"]: v for v in r.get("items", [])})
    return [by_id[i] for i in ids if i in by_id]


def supported_languages(yt, quota: Quota) -> set[str]:
    r = yt.i18nLanguages().list(part="snippet").execute()
    quota.spend(1)
    return {i["snippet"]["hl"] for i in r.get("items", [])}


def build_update(video: dict, new_locs: dict, src_lang: str) -> tuple[str, dict]:
    """Body for videos.update. The API needs snippet.defaultLanguage in every localization save, so the
    snippet always goes along with a copy of all editable fields (an omitted field would be cleared)."""
    sn = video["snippet"]
    locs = dict(video.get("localizations") or {})
    locs.update(new_locs)
    default = sn.get("defaultLanguage") or src_lang
    if default in locs:  # the default-language version must match the snippet
        locs[default] = {"title": sn["title"], "description": sn.get("description", "")}
    snippet = {k: sn[k] for k in ("title", "description", "tags", "categoryId", "defaultAudioLanguage") if k in sn}
    snippet["defaultLanguage"] = default
    return "snippet,localizations", {"id": video["id"], "snippet": snippet, "localizations": locs}


# ---------------------------------------------------------------- translations from a file (no Gemini)

def write_template(path: Path, video: dict, langs: list[str]) -> None:
    """A file to fill in: the current original plus an empty entry for every language that needs a translation."""
    sn = video["snippet"]
    data = {"source": {"title": sn["title"], "description": sn.get("description", "")}}
    data.update({l: {"title": "", "description": ""} for l in langs})
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def read_translation_file(path: Path, video: dict) -> dict:
    """{lang: {title, description}} from a file filled in by the user or an AI assistant."""
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        raise SystemExit(t(f"Nie mogę odczytać {path}: {e}", f"Cannot read {path}: {e}")) from None
    if not isinstance(data, dict):
        raise SystemExit(t(f"{path}: oczekiwany obiekt JSON.", f"{path}: expected a JSON object."))
    sn = video["snippet"]
    src = data.get("source") if isinstance(data.get("source"), dict) else {}
    if (src.get("title"), src.get("description", "")) != (sn["title"], sn.get("description", "")):
        raise SystemExit(t(
            f"Oryginał w {path} różni się od obecnego tytułu albo opisu na YouTube, więc tłumaczenia mogą być nieaktualne. "
            "Usuń plik i uruchom to samo polecenie, żeby dostać nowy szablon.",
            f"The original in {path} differs from the current title or description on YouTube, so the translations may be "
            "outdated. Delete the file and run the same command to get a fresh template."))
    out = {}
    for lang, loc in data.items():
        if lang == "source" or not isinstance(loc, dict):
            continue
        title = (loc.get("title") or "").strip()
        desc = (loc.get("description") or "").strip()
        if not title:
            continue
        if sn.get("description", "").strip() and not desc:
            log.warning(t("   %s: brak opisu w pliku, pomijam ten język", "   %s: no description in the file, skipping this language"), lang)
            continue
        out[lang] = {"title": fit_title(title), "description": fit_description(desc)}
    return out


# ---------------------------------------------------------------- main loop

def run(args) -> int:
    cfg = load_config()
    state = load_state()
    quota = Quota(state, cfg.get("youtube", {}).get("daily_quota_budget", 10000))
    src = cfg["source_language"]

    yt = youtube_client()
    if args.auth_only:
        log_ok(t("Zalogowano do YouTube.", "Signed in to YouTube."))
        return 0

    from googleapiclient.errors import HttpError

    try:
        supported = supported_languages(yt, quota)
        targets = [l for l in cfg["target_languages"] if l in supported]
        for bad in set(cfg["target_languages"]) - set(targets):
            log.warning(t("YouTube nie obsługuje kodu języka '%s', pomijam", "YouTube does not support language code '%s', skipping"), bad)
        ids = args.video or list_upload_ids(yt, quota)
        videos = fetch_videos(yt, ids, quota)
    except HttpError as e:
        if is_quota_error(e):
            log.warning(t("Dzienny limit YouTube API wyczerpany. Spróbuj jutro (reset o północy czasu pacyficznego, 9:00 w Polsce).",
                          "Daily YouTube API limit used up. Try tomorrow (resets at midnight Pacific Time)."))
            quota.exhaust()
            save_state(state)
            return 0
        if hint := explain_api_error(e):
            raise SystemExit(hint) from None
        raise

    file_locs = None   # translations from --translations: Gemini is not used at all
    if getattr(args, "translations", None):
        if not videos:
            raise SystemExit(t(f"Nie znaleziono filmu {args.video[0]}.", f"Video {args.video[0]} not found."))
        path, v0 = Path(args.translations), videos[0]
        if not path.exists():
            todo, reason = plan_video(v0, targets, src, state["videos"].get(v0["id"], {}), args.force)
            write_template(path, v0, todo)
            save_state(state)
            if reason:
                log.info(t("Uwaga: %s.", "Note: %s."), reason)
            log_ok(t("Zapisałem szablon %s (języki: %s). Wpisz tłumaczenia tytułu i opisu, potem uruchom to samo "
                       "polecenie ponownie. Nic nie trafiło na YouTube.",
                       "Template saved to %s (languages: %s). Fill in the translated title and description, then run "
                       "the same command again. Nothing was sent to YouTube."), path, ", ".join(todo) or "-")
            return 0
        file_locs = read_translation_file(path, v0)
        for bad in [l for l in file_locs if l not in supported]:
            log.warning(t("YouTube nie obsługuje kodu języka '%s', pomijam", "YouTube does not support language code '%s', skipping"), bad)
            del file_locs[bad]
        targets = targets + [l for l in file_locs if l not in targets]

    translator = Translator(cfg)
    skip_private = cfg.get("youtube", {}).get("skip_private", False)
    done = errors = 0

    for v in videos:
        if args.limit and done >= args.limit:
            break
        sn = v["snippet"]
        status = v["status"]   # a scheduled premiere is also "private", but has publishAt: translate it
        if skip_private and status["privacyStatus"] == "private" and not status.get("publishAt") and not args.video:
            continue
        vstate = state["videos"].get(v["id"], {})
        todo, reason = plan_video(v, targets, src, vstate, args.force)
        if reason:
            log.debug(t("%s pomijam: %s", "%s skipped: %s"), v["id"], reason)
        if not todo:
            continue
        if not args.dry_run and not quota.can(UPDATE_COST):
            log.info(t("Dzienny budżet YouTube API wykorzystany (%s j.), reszta przy kolejnym uruchomieniu.",
                       "Daily YouTube API budget used (%s units), the rest on the next run."), quota.used)
            break

        log.info("» %s „%s” → %s", v["id"], sn["title"], ", ".join(todo))
        # Translations from a preview or a failed save are reused if the original text did not change
        src_hash = text_hash(sn["title"], sn.get("description", ""))
        pending = vstate.get("pending", {})
        cached = pending.get("locs", {}) if pending.get("src_hash") == src_hash else {}
        if file_locs is not None:
            new_locs = {l: file_locs[l] for l in todo if l in file_locs}
            need = []
            if left := [l for l in file_locs if l not in todo]:
                log.info(t("   pomijam (tłumaczenie ręczne albo aktualne; nadpisanie: --force): %s",
                           "   skipped (manual or up-to-date translation; to overwrite: --force): %s"), ", ".join(left))
            if missing := [l for l in todo if l not in file_locs]:
                log.info(t("   brak w pliku, zostają bez tłumaczenia: %s", "   not in the file, left untranslated: %s"),
                         ", ".join(missing))
        else:
            new_locs = {l: cached[l] for l in todo if l in cached}
            need = [l for l in todo if l not in new_locs]
        if new_locs and file_locs is None:
            log.info(t("   z pamięci (bez Gemini): %s", "   from cache (no Gemini): %s"), ", ".join(new_locs))
        if need:
            try:
                translated = translator.translate(sn["title"], sn.get("description", ""), need)
            except QuotaExhausted as e:
                log.info(t("%s. Reszta przy kolejnym uruchomieniu.", "%s. The rest on the next run."), e)
                break
            except Exception as e:  # one broken video does not stop the rest
                log.error(t("%s: tłumaczenie nieudane: %s", "%s: translation failed: %s"), v["id"], e)
                log.debug("details", exc_info=True)
                errors += 1
                continue
            new_locs.update({l: {"title": fit_title(x["title"]), "description": fit_description(x.get("description", ""))}
                             for l, x in translated.items()})
        if not new_locs:
            continue
        # Mirror versions (e.g. en-US = en): refreshed with their source unless someone edited them by hand
        existing = v.get("localizations") or {}
        for dst, src_lang in cfg["translation"].get("mirror", {}).items():
            cur = existing.get(dst)
            if src_lang in new_locs and cur and \
                    vstate.get("auto", {}).get(dst) == text_hash(cur.get("title", ""), cur.get("description", "")):
                new_locs[dst] = new_locs[src_lang]
        vstate["pending"] = {"src_hash": src_hash, "locs": {**cached, **new_locs}}
        state["videos"][v["id"]] = vstate
        save_state(state)

        if args.dry_run:
            PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
            (PREVIEW_DIR / f"{v['id']}.json").write_text(
                json.dumps({"source": {"title": sn["title"], "description": sn.get("description", "")}, **new_locs},
                           ensure_ascii=False, indent=2), encoding="utf-8")
            for l, loc in new_locs.items():
                log.info("   %-6s %s", l, loc["title"])
            done += 1
            continue

        part, body = build_update(v, new_locs, src)
        try:
            yt.videos().update(part=part, body=body).execute()
            quota.spend(UPDATE_COST)
        except HttpError as e:
            if is_quota_error(e):
                log.warning(t("Dzienny limit YouTube API wyczerpany, reszta jutro.", "Daily YouTube API limit used up, the rest tomorrow."))
                quota.exhaust()
                break
            log.error(t("%s: zapis na YouTube nieudany (tłumaczenia zostają w pamięci): %s",
                        "%s: saving to YouTube failed (translations kept in cache): %s"),
                      v["id"], explain_api_error(e) or getattr(e, "reason", e))
            errors += 1
            continue

        auto = vstate.get("auto", {})
        auto.update({l: text_hash(loc["title"], loc["description"]) for l, loc in new_locs.items()})
        state["videos"][v["id"]] = {"src_hash": src_hash, "auto": auto,
                                    "updated": dt.datetime.now().isoformat(timespec="seconds")}
        save_state(state)
        done += 1
        log_ok(t("   OK, zapisano języki: %s", "   OK, languages saved: %s"), len(new_locs))

    save_state(state)
    summary = log.warning if errors else log_ok
    if args.dry_run:
        summary(t("Koniec podglądu: %s filmów (pliki w data/preview), błędy: %s.",
                   "Preview done: %s videos (files in data/preview), errors: %s."), done, errors)
    else:
        summary(t("Koniec: zaktualizowano %s filmów, błędy: %s. Limit YouTube dziś: %s/%s.",
                   "Done: %s videos updated, errors: %s. YouTube quota today: %s/%s."), done, errors, quota.used, quota.budget)
    return 1 if errors and not done else 0


def main() -> int:
    setup_console()
    p = argparse.ArgumentParser(description="Channel Translator: translate YouTube titles and descriptions")
    p.add_argument("--dry-run", action="store_true", help="translate and save a preview to data/preview, send nothing to YouTube")
    p.add_argument("--limit", type=int, default=0, help="max number of videos in this run")
    p.add_argument("--video", action="append", help="video ID (can be repeated); default: the whole channel")
    p.add_argument("--force", action="store_true", help="re-translate existing languages too (overwrites manual ones!)")
    p.add_argument("--translations", metavar="FILE",
                   help="with one --video: send translations from this JSON file instead of Gemini; "
                        "if the file does not exist, a template to fill in is written there")
    p.add_argument("--auth-only", action="store_true", help="only sign in to YouTube and save the token")
    p.add_argument("-v", "--verbose", action="store_true")
    args = p.parse_args()
    if args.force and not args.video:
        p.error("--force works only with --video ID, so you cannot overwrite the whole channel by accident")
    if args.translations and len(args.video or []) != 1:
        p.error("--translations needs exactly one --video ID")
    if sys.stdout.isatty():  # not in AI-assistant shells or logs
        banner.logo()
        print()
    setup_logging(args.verbose)
    try:
        return run(args)
    except SystemExit as e:
        if isinstance(e.code, str):  # a message for the user: red in the console, also in the log file
            log.error(e.code)
            return 1
        raise
    except Exception as e:
        log.error(t("Nieoczekiwany błąd: %s. Szczegóły: data/logs/channel-translator.log",
                    "Unexpected error: %s. Details: data/logs/channel-translator.log"), e)
        log.debug("details", exc_info=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
