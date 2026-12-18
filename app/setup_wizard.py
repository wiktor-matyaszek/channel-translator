"""Step-by-step setup for beginners. Started by "1 - Setup.bat".

Language → Google Cloud (your own OAuth client) → Gemini key → channel settings → YouTube sign-in → preview.
Every step checks whether it is already done, so running the wizard again continues where it stopped.
Nothing leaves this computer except calls to Google; all files land in data/ (git-ignored).
"""

import argparse
import getpass
import json
import os
import shutil
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from datetime import datetime
from pathlib import Path

import banner
import common as c
from common import t

B, G, Y, R, D, X = "\033[1m", "\033[32m", "\033[33m", "\033[31m", "\033[2m", "\033[0m"
STEPS = 5
DEFAULT_TARGETS = ["en", "es", "pt", "fr", "de", "it", "pl", "ru", "uk", "id"]
DEFAULTS = {
    "ui_language": "en",
    "source_language": "pl",
    "target_languages": [l for l in DEFAULT_TARGETS if l != "pl"],
    "daily_quota_budget": 10000,
    "skip_private": False,
    "languages_per_request": 0,
    "channel_context": "",
    "do_not_translate": [],
    "mirror": {"en-US": "en"},
    "playlists": True,
    "channel": True,
    "glossary": {},
    "upload_source": False,
    "language_order": [],
    "api_key": "",
    "provider": "gemini",
    "openai_key": "",
    "openai_model": "",
    "claude_key": "",
    "claude_model": "claude-opus-5-5",
    "deepl_key": "",
    "local_base_url": "http://localhost:11434/v1",
    "local_model": "",
    "models": ["gemini-flash-latest", "gemini-flash-lite-latest"],
    "temperature": 0.4,
}


class Abort(Exception):
    """No more input (window closed or input not interactive)."""


# ---------------------------------------------------------------- console helpers

def ask(prompt: str, default: str = "") -> str:
    hint = f" {D}[{default}]{X}" if default else ""
    try:
        value = input(f"{prompt}{hint}: ").strip()
    except EOFError:
        raise Abort from None
    return value or default


def yes(prompt: str, default: bool = True) -> bool:
    options = t("T/n", "Y/n") if default else t("t/N", "y/N")
    value = ask(f"{prompt} ({options})").lower()
    return default if not value else value[0] in "ty" + options[0].lower()   # "J/n" in German, "S/n" in Spanish


def step(n: int, pl: str, en: str) -> None:
    print(f"\n{B}━━ {t('Krok', 'Step')} {n}/{STEPS}: {t(pl, en)} ━━{X}")


def ok(msg: str) -> None:
    print(f"{G}✔ {msg}{X}")


def warn(msg: str) -> None:
    print(f"{Y}! {msg}{X}")


def bullet(lines: list[str]) -> None:
    for i, line in enumerate(lines, 1):
        print(f"   {i}. {line}")


def open_page(url: str) -> None:
    print(f"   {D}{t('Otwieram', 'Opening')}: {url}{X}")
    webbrowser.open(url)


def guided(pl_title: str, en_title: str, url: str, pl_lines: list[str], en_lines: list[str]) -> None:
    """One sub-step in the browser: Enter opens the page, 's' skips it when it is already done."""
    print(f"\n{B}» {t(pl_title, en_title)}{X}")
    choice = ask(t("Enter = otwórz stronę, s = pomiń (już zrobione)", "Enter = open the page, s = skip (already done)")).lower()
    if choice.startswith("s"):
        return
    open_page(url)
    bullet(t(pl_lines, en_lines))
    ask(t("Enter, gdy skończysz", "Press Enter when done"))


# ---------------------------------------------------------------- settings file

def toml_value(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, str):
        if "\n" in v and '"""' not in v and "\\" not in v:
            return f'"""{v}"""'
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, list):
        return "[" + ", ".join(toml_value(x) for x in v) + "]"
    if isinstance(v, dict):
        return "{ " + ", ".join(f"{json.dumps(k, ensure_ascii=False)} = {toml_value(x)}" for k, x in v.items()) + " }"
    raise TypeError(type(v))


def render_config(v: dict) -> str:
    glossary = "\n".join(f"{json.dumps(k, ensure_ascii=False)} = {toml_value(x)}" for k, x in v["glossary"].items())
    order = (f"language_order = {toml_value(v['language_order'])}" if v["language_order"]
             else '# language_order = ["en", "es", "de"]')
    return f"""# Channel Translator settings. Created by "1 - Setup.bat"; you can edit it by hand or run the setup again.
# Ustawienia Channel Translator. Tworzy je „1 - Setup.bat”; możesz je edytować ręcznie albo uruchomić konfigurację ponownie.

# Language of the program's messages: "pl", "en" or a file in app/locales ("de", "es") / Język komunikatów programu
ui_language = {toml_value(v["ui_language"])}

# Language you write titles and descriptions in / Język, w którym piszesz tytuły i opisy
source_language = {toml_value(v["source_language"])}

# Target languages (YouTube codes) / Języki docelowe (kody YouTube)
target_languages = {toml_value(v["target_languages"])}

[youtube]
# Free quota: 10,000 units/day. Saving one video's translations = 50, one caption track = 400.
daily_quota_budget = {toml_value(v["daily_quota_budget"])}
# true = skip private videos (scheduled and unlisted ones are always translated)
skip_private = {toml_value(v["skip_private"])}

[translation]
# Languages per Gemini request. 0 = all at once (1 request per video, saves the free daily limit).
languages_per_request = {toml_value(v["languages_per_request"])}

# About the channel, the viewers and the tone. Improves translations the most.
channel_context = {toml_value(v["channel_context"])}

# Names never to translate (your name, brand, series) / Nazwy, których nigdy nie tłumaczyć
do_not_translate = {toml_value(v["do_not_translate"])}

# After refreshing "en", copy it to "en-US" too (only where en-US exists and nobody edited it by hand)
mirror = {toml_value(v["mirror"])}

# Also translate the titles and descriptions of your playlists, and the channel name and description
# Tłumacz też tytuły i opisy playlist oraz nazwę i opis kanału
playlists = {toml_value(v["playlists"])}
channel = {toml_value(v["channel"])}

# Fixed term translations: "term" = "translation" / Stałe tłumaczenia terminów
[translation.glossary]
{glossary}

[captions]
# Caption upload order (default: target_languages)
{order}
# true = also upload captions in the source language (YouTube already makes automatic ones)
upload_source = {toml_value(v["upload_source"])}

[ai]
# Service that translates titles and descriptions / Usługa, która tłumaczy tytuły i opisy:
# "gemini" (free / darmowa), "openai", "claude", "deepl", "local" (Ollama, LM Studio on this computer / na tym komputerze)
provider = {toml_value(v["provider"])}

[openai]
# On Windows the key is kept in the OPENAI_API_KEY environment variable, not here.
api_key = {toml_value(v["openai_key"])}
model = {toml_value(v["openai_model"])}

[claude]
# On Windows the key is kept in ANTHROPIC_API_KEY, not here (an "ant auth login" sign-in works too).
api_key = {toml_value(v["claude_key"])}
model = {toml_value(v["claude_model"])}

[deepl]
# On Windows the key is kept in DEEPL_API_KEY, not here. Free API keys end with ":fx".
api_key = {toml_value(v["deepl_key"])}

[local]
# Any OpenAI-compatible server on this computer: Ollama http://localhost:11434/v1, LM Studio http://localhost:1234/v1
base_url = {toml_value(v["local_base_url"])}
model = {toml_value(v["local_model"])}

[gemini]
# On Windows the key is kept in the GEMINI_API_KEY environment variable, not here.
api_key = {toml_value(v["api_key"])}
# Models in order: when one is overloaded, removed or out of its daily limit, the next one is used.
models = {toml_value(v["models"])}
temperature = {toml_value(v["temperature"])}
"""


def current_values() -> dict:
    v = json.loads(json.dumps(DEFAULTS))
    if not c.CONFIG_FILE.exists():
        return v
    cfg = c.load_config()
    trn, yt, cap, gem = (cfg.get(k, {}) for k in ("translation", "youtube", "captions", "gemini"))
    v.update({k: cfg[k] for k in ("ui_language", "source_language", "target_languages") if k in cfg})
    v.update({k: yt[k] for k in ("daily_quota_budget", "skip_private") if k in yt})
    v.update({k: trn[k] for k in ("languages_per_request", "channel_context", "do_not_translate", "mirror", "playlists", "channel", "glossary") if k in trn})
    v.update({k: cap[k] for k in ("upload_source", "language_order") if k in cap})
    v.update({k: gem[k] for k in ("api_key", "models", "temperature") if k in gem})
    v["provider"] = cfg.get("ai", {}).get("provider", v["provider"])
    for sec, keys in (("openai", ("api_key", "model")), ("claude", ("api_key", "model")), ("deepl", ("api_key",)),
                      ("local", ("base_url", "model"))):
        for k in keys:
            name = f"{sec}_{'key' if k == 'api_key' else k}"
            if k in cfg.get(sec, {}):
                v[name] = cfg[sec][k]
    return v


def save_config(values: dict) -> None:
    c.DATA.mkdir(parents=True, exist_ok=True)
    tmp = c.CONFIG_FILE.with_suffix(".tmp")
    tmp.write_text(render_config(values), encoding="utf-8")
    import tomllib
    tomllib.loads(tmp.read_text(encoding="utf-8"))  # never leave a broken file behind
    tmp.replace(c.CONFIG_FILE)


# ---------------------------------------------------------------- step 0: language

def choose_language() -> None:
    values = current_values()
    banner.logo()
    print()
    names = c.ui_languages()
    codes = list(names)
    print("Wybierz język / Choose your language:   " + "   ".join(f"{i} = {names[x]}" for i, x in enumerate(codes, 1)))
    current = str(codes.index(values["ui_language"]) + 1) if values["ui_language"] in codes else "2"
    prompt = " / ".join(str(i) for i in range(1, len(codes) + 1))
    by_answer = {**{str(i): x for i, x in enumerate(codes, 1)}, **{x: x for x in codes}}
    choice = ask(prompt, current if c.CONFIG_FILE.exists() else "").lower()
    while choice not in by_answer:
        choice = ask(prompt).lower()
    values["ui_language"] = by_answer[choice]
    if not c.CONFIG_FILE.exists():
        values["source_language"] = values["ui_language"]
        values["target_languages"] = [l for l in DEFAULT_TARGETS if l != values["source_language"]]
    c.set_ui_lang(values["ui_language"])
    save_config(values)
    print(t("\nKonfiguracja zajmie ok. 15 minut. Wszystko zostaje na tym komputerze, w folderze „data”.\n"
            "Nie udostępniaj nikomu folderu „data”: są w nim Twoje klucze i dostęp do kanału.\n"
            "Każdy krok możesz przerwać (zamknij okno) i wrócić do niego później.",
            "\nSetup takes about 15 minutes. Everything stays on this computer, in the 'data' folder.\n"
            "Never share the 'data' folder: it holds your keys and access to your channel.\n"
            "You can stop at any step (close the window) and come back later."))


# ---------------------------------------------------------------- step 1: Google Cloud

def downloads_dir() -> Path:
    if sys.platform == "win32":
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
                return Path(os.path.expandvars(winreg.QueryValueEx(k, "{374DE290-123F-4565-9164-39C4925E467B}")[0]))
        except OSError:
            pass
    return Path.home() / "Downloads"


def client_type(path: Path) -> str:
    """'installed' = Desktop app (correct), 'web' = wrong type, '' = not a client file."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    return "installed" if "installed" in data else "web" if "web" in data else ""


def find_client_files() -> list[Path]:
    files = list(downloads_dir().glob("client_secret*.json")) + [p for p in c.DATA.glob("client_secret*.json") if p != c.CLIENT_SECRET]
    return sorted(files, key=lambda p: p.stat().st_mtime, reverse=True)


def take_client_file(path: Path) -> None:
    c.DATA.mkdir(parents=True, exist_ok=True)
    shutil.move(str(path), c.CLIENT_SECRET)
    ok(t("Plik klienta przeniesiony do data/client_secret.json (z: {0}).",
         "Client file moved to data/client_secret.json (from: {0}).",
         path.parent))


def step_google_cloud() -> None:
    step(1, "Dostęp do YouTube (Google Cloud)", "YouTube access (Google Cloud)")
    if client_type(c.CLIENT_SECRET) == "installed":
        ok(t("Gotowe wcześniej: data/client_secret.json jest na miejscu.", "Done before: data/client_secret.json is in place."))
        return
    existing = [p for p in find_client_files() if client_type(p) == "installed"]
    if existing:
        p = existing[0]
        when = datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
        if yes(t("Znalazłem plik klienta {0} ({1}). Użyć go?",
                 "Found client file {0} ({1}). Use it?",
                 p.name, when)):
            take_client_file(p)
            return

    print(t("Tworzysz własną, prywatną „aplikację” Google, przez którą skrypt zapisuje tłumaczenia na Twoim kanale.\n"
            "Zaloguj się w przeglądarce na konto Google, na którym jest kanał. Nazwy przycisków w nawiasach są z angielskiej wersji.",
            "You create your own private Google 'app' that the script uses to save translations on your channel.\n"
            "In the browser, sign in with the Google account that owns the channel."))

    guided("1.1 Nowy projekt", "1.1 New project", "https://console.cloud.google.com/projectcreate",
           ["Nazwa projektu: Channel Translator → Utwórz (Create).",
            "Poczekaj kilka sekund. Na górnym pasku musi być wybrany projekt Channel Translator (kliknij listę projektów, jeśli nie jest)."],
           ["Project name: Channel Translator → Create.",
            "Wait a few seconds. The top bar must show the Channel Translator project (click the project list if it does not)."])
    guided("1.2 Włącz YouTube Data API", "1.2 Enable the YouTube Data API",
           "https://console.cloud.google.com/apis/library/youtube.googleapis.com",
           ["Sprawdź na górnym pasku, że wybrany jest projekt Channel Translator.", "Kliknij Włącz (Enable)."],
           ["Check that the top bar shows the Channel Translator project.", "Click Enable."])
    guided("1.3 Ekran zgody", "1.3 Consent screen", "https://console.cloud.google.com/auth/overview",
           ["Kliknij Rozpocznij (Get started).",
            "Nazwa aplikacji: Channel Translator, e-mail pomocy: Twój → Dalej (Next).",
            "Odbiorcy (Audience): Z zewnątrz (External) → Dalej.",
            "Dane kontaktowe: Twój e-mail → Dalej.",
            "Zaznacz zgodę na zasady → Kontynuuj (Continue) → Utwórz (Create).",
            "Jeśli zamiast „Rozpocznij” widzisz już przegląd aplikacji, ten krok jest zrobiony."],
           ["Click Get started.",
            "App name: Channel Translator, user support e-mail: yours → Next.",
            "Audience: External → Next.",
            "Contact information: your e-mail → Next.",
            "Accept the policy → Continue → Create.",
            "If you see the app overview instead of 'Get started', this step is already done."])
    guided("1.4 Użytkownik testowy", "1.4 Test user", "https://console.cloud.google.com/auth/audience",
           ["W sekcji Użytkownicy testowi (Test users) kliknij Add users.",
            "Wpisz e-mail konta Google z kanałem → Zapisz (Save).",
            "NIE klikaj „Opublikuj aplikację” (Publish app). Tryb testowy jest właściwy."],
           ["In the Test users section click Add users.",
            "Enter the e-mail of the Google account with the channel → Save.",
            "Do NOT click 'Publish app'. Testing mode is the right one."])
    guided("1.5 Klient OAuth", "1.5 OAuth client", "https://console.cloud.google.com/auth/clients/create",
           ["Typ aplikacji (Application type): Aplikacja komputerowa (Desktop app). Nazwa: Channel Translator → Utwórz (Create).",
            "W okienku kliknij Pobierz plik JSON (Download JSON). Zrób to od razu: później nie da się go pobrać."],
           ["Application type: Desktop app. Name: Channel Translator → Create.",
            "In the dialog click Download JSON. Do it right away: you cannot download it later."])

    print(t("\nCzekam na pobrany plik client_secret_….json w folderze {0} …\n(Możesz też sam wrzucić go do"
            " folderu {1}. Ctrl+C = przerwij.)",
            "\nWaiting for the downloaded client_secret_….json in {0} …\n(You can also drop it into {1}"
            " yourself. Ctrl+C = stop.)",
            downloads_dir(), c.DATA))
    warned = set()
    while True:
        for p in find_client_files():
            kind = client_type(p)
            if kind == "installed":
                take_client_file(p)
                return
            if kind == "web" and p not in warned:
                warned.add(p)
                warn(t("{0} to klient typu „Aplikacja internetowa”. Utwórz nowego klienta typu „Aplikacja komputerowa”"
                       " (krok 1.5).",
                       "{0} is a 'Web application' client. Create a new 'Desktop app' client (step 1.5).",
                       p.name))
        time.sleep(2)


# ---------------------------------------------------------------- step 2: Gemini key

def check_gemini_key(key: str) -> bool | None:
    """True = works, False = rejected, None = could not check (no internet)."""
    req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models?pageSize=1",
                                 headers={"x-goog-api-key": key})
    try:
        with urllib.request.urlopen(req, timeout=20):
            return True
    except urllib.error.HTTPError as e:
        return False if e.code in (400, 401, 403) else None
    except (urllib.error.URLError, TimeoutError):
        return None


CONFIG_KEY = {"gemini": "api_key", "openai": "openai_key", "claude": "claude_key", "deepl": "deepl_key"}


def store_key(name: str, key: str) -> None:
    """Windows: the user's environment variable (never a file). Other systems: data/config.toml."""
    env = c.KEY_ENV[name]
    if sys.platform == "win32":
        import ctypes
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, env, 0, winreg.REG_SZ, key)
        # tell Windows the environment changed, so new windows see the key
        ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x001A, 0, "Environment", 0x0002, 2000, None)
        os.environ[env] = key
        ok(t("Klucz zapisany w zmiennej środowiskowej {0} Twojego konta Windows (nie w żadnym pliku).",
             "Key saved in your Windows user's {0} environment variable (not in any file).",
             env))
    else:
        values = current_values()
        values[CONFIG_KEY[name]] = key
        save_config(values)
        ok(t("Klucz zapisany w data/config.toml.", "Key saved in data/config.toml."))


def store_gemini_key(key: str) -> None:
    store_key("gemini", key)


def save_service(name: str, **fields) -> None:
    values = current_values()
    values["provider"] = name
    values.update(fields)
    save_config(values)


def ask_key(name: str, check) -> str:
    """Hidden prompt for a key; checks it with check(key) -> True / False / None and saves it."""
    while True:
        try:
            key = getpass.getpass(t("Wklej klucz i naciśnij Enter (klucz nie będzie widoczny): ",
                                    "Paste the key and press Enter (it will not be shown): ")).strip().strip('"')
        except EOFError:
            raise Abort from None
        if len(key) < 20:
            warn(t("To nie wygląda na klucz. Spróbuj jeszcze raz (Ctrl+V albo prawy przycisk myszy).",
                   "That does not look like a key. Try again (Ctrl+V or right mouse button)."))
            continue
        result = check(key)
        if result is False:
            warn(t("Usługa odrzuciła ten klucz. Skopiuj go jeszcze raz.", "The service rejected this key. Copy it again."))
            continue
        if result is None:
            warn(t("Nie udało się sprawdzić klucza (brak internetu?). Zapisuję go mimo to.",
                   "Could not check the key (no internet?). Saving it anyway."))
        store_key(name, key)
        return key


def pick_model(models: list[str], current: str = "") -> str:
    """Numbered list of models; Enter keeps the current one."""
    if not models:
        return ask(t("Wpisz nazwę modelu", "Type the model name"), current)
    shown = models[:30]
    for i, m in enumerate(shown, 1):
        print(f"   {i:>2}. {m}")
    while True:
        choice = ask(t("Numer albo nazwa modelu", "Model number or name"), current)
        if choice.isdigit() and 1 <= int(choice) <= len(shown):
            return shown[int(choice) - 1]
        if choice:
            return choice


def service_ready(cfg: dict) -> bool:
    """True when translating with the chosen service needs nothing more from the user."""
    import providers
    name = providers.provider(cfg)
    if name == "gemini":
        key = c.gemini_key(cfg)
        return bool(key) and check_gemini_key(key) is not False
    if name == "local":
        return bool(cfg.get("local", {}).get("model"))
    key = c.api_key(cfg, name)
    if not key or (name == "openai" and not cfg.get("openai", {}).get("model")):
        return False
    return providers.check_key(cfg, name, key) is not False


def translation_configured(cfg: dict) -> bool:
    """A key (or a local model) is set, without asking any server."""
    import providers
    name = providers.provider(cfg)
    if name == "local":
        return bool(cfg.get("local", {}).get("model"))
    return bool(c.api_key(cfg, name))


def setup_gemini() -> bool:
    open_page("https://aistudio.google.com/apikey")
    bullet(t(["Zaloguj się tym samym kontem Google.",
              "Kliknij Utwórz klucz interfejsu API (Create API key). Jeśli pojawi się wybór projektu, wskaż Channel Translator.",
              "Skopiuj klucz."],
             ["Sign in with the same Google account.",
              "Click Create API key. If asked for a project, choose Channel Translator.",
              "Copy the key."]))
    ask_key("gemini", check_gemini_key)
    save_service("gemini")
    return True


def setup_openai() -> bool:
    import providers
    open_page("https://platform.openai.com/api-keys")
    bullet(t(["Zaloguj się na platform.openai.com (to inne konto rozliczeń niż ChatGPT Plus: API jest płatne osobno, w Billing doładuj środki).",
              "Kliknij Create new secret key, nazwij go Channel Translator i skopiuj."],
             ["Sign in at platform.openai.com (billed separately from ChatGPT Plus: the API is paid, add credits under Billing).",
              "Click Create new secret key, name it Channel Translator and copy it."]))
    cfg = {"openai": {}}
    key = ask_key("openai", lambda k: providers.check_key(cfg, "openai", k))
    try:
        models = providers.list_models(cfg, "openai", key)
    except Exception:
        models = []
    print(t("Wybierz model. Tańsze modele (mini, nano) zwykle wystarczają do tytułów i opisów.",
            "Pick a model. Cheaper models (mini, nano) are usually enough for titles and descriptions."))
    save_service("openai", openai_model=pick_model(models, current_values()["openai_model"]))
    return True


def setup_claude() -> bool:
    import providers
    open_page("https://console.anthropic.com/settings/keys")
    bullet(t(["Zaloguj się do konsoli Anthropic (to inne konto rozliczeń niż Claude.ai: API jest płatne osobno, w Billing doładuj środki).",
              "Kliknij Create Key, nazwij go Channel Translator i skopiuj."],
             ["Sign in to the Anthropic Console (billed separately from Claude.ai: the API is paid, add credits under Billing).",
              "Click Create Key, name it Channel Translator and copy it."]))
    ask_key("claude", lambda k: providers.check_key({}, "claude", k))
    print(t("Model: {0} (najlepsza jakość). Tańszy model wpiszesz w data/config.toml: [claude] model.",
            "Model: {0} (best quality). A cheaper model can be set in data/config.toml: [claude] model.",
            providers.CLAUDE_DEFAULT_MODEL))
    save_service("claude")
    return True


def setup_deepl() -> bool:
    import providers
    open_page("https://www.deepl.com/your-account/keys")
    bullet(t(["Załóż konto DeepL API Free (to nie to samo co subskrypcja tłumacza DeepL Pro).",
              "W zakładce API Keys skopiuj klucz (darmowy kończy się na :fx)."],
             ["Create a DeepL API Free account (not the same as a DeepL Pro translator subscription).",
              "Under API Keys, copy the key (a free one ends with :fx)."]))
    print(t("DeepL tłumaczy dosłowniej: nie korzysta z opisu kanału ani słownika, a hashtagi zostawia bez zmian.",
            "DeepL translates more literally: it does not use the channel description or glossary, and keeps hashtags unchanged."))
    ask_key("deepl", lambda k: providers.check_key({}, "deepl", k))
    save_service("deepl")
    return True


def setup_local() -> bool:
    import providers
    print(t("Model lokalny działa na Twoim komputerze, za darmo, ale potrzebuje mocnej karty graficznej.\n"
            "Zainstaluj Ollamę (https://ollama.com) albo LM Studio, pobierz model (np. w Ollamie: ollama pull <nazwa>) i zostaw program włączony.",
            "A local model runs on your computer for free, but needs a strong graphics card.\n"
            "Install Ollama (https://ollama.com) or LM Studio, download a model (in Ollama: ollama pull <name>) and leave it running."))
    url = ask(t("Adres serwera (Enter = Ollama; LM Studio: http://localhost:1234/v1)",
                "Server address (Enter = Ollama; LM Studio: http://localhost:1234/v1)"), current_values()["local_base_url"])
    cfg = {"local": {"base_url": url}}
    try:
        models = providers.list_models(cfg, "local")
    except Exception:
        models = []
        warn(t("Serwer nie odpowiada. Wpisz nazwę modelu ręcznie i uruchom serwer przed tłumaczeniem.",
               "The server does not respond. Type the model name by hand and start the server before translating."))
    save_service("local", local_base_url=url, local_model=pick_model(models, current_values()["local_model"]))
    return True


def step_gemini() -> None:
    """Step 2: which AI service translates, and its key."""
    import providers
    step(2, "Tłumaczenie: usługa AI i klucz", "Translation: AI service and key")
    cfg = c.load_config() if c.CONFIG_FILE.exists() else {}
    name = providers.provider(cfg) if cfg else "gemini"
    if cfg and service_ready(cfg):
        ok(t("Gotowe wcześniej: tłumaczy {0}.",
             "Done before: {0} translates.",
             providers.label(name)))
        if not yes(t("Zmienić usługę albo klucz?", "Change the service or key?"), default=False):
            return
    elif name == "gemini" and c.gemini_key(cfg):
        warn(t("Zapisany klucz Gemini nie działa (usunięty albo błędny). Utwórz nowy.",
               "The saved Gemini key does not work (deleted or wrong). Create a new one."))
    print(t("Jak tłumaczyć tytuły i opisy?\n"
            "   Enter = Gemini: darmowe, polecane\n"
            "   o = OpenAI (płatne)        c = Claude (płatne)\n"
            "   d = DeepL (darmowy miesięczny limit znaków)\n"
            "   l = model lokalny na tym komputerze (Ollama, LM Studio; mocna karta graficzna)\n"
            "   b = bez klucza: tłumaczysz z asystentem AI (Claude Code, Cursor, Codex…), narzędzie wysyła",
            "How should titles and descriptions be translated?\n"
            "   Enter = Gemini: free, recommended\n"
            "   o = OpenAI (paid)          c = Claude (paid)\n"
            "   d = DeepL (free monthly character limit)\n"
            "   l = local model on this computer (Ollama, LM Studio; strong graphics card)\n"
            "   b = no key: you translate with an AI assistant (Claude Code, Cursor, Codex…), the tool sends"))
    choice = ask(t("Wybór", "Choice")).lower()[:1]
    if choice in ("b", "n"):
        warn(t("Bez klucza. Tłumaczenia: AGENTS.md, punkt 4. Usługę dodasz później, uruchamiając ten kreator ponownie.",
               "No key. Translations: AGENTS.md, section 4. You can add a service later by running this wizard again."))
        return
    {"o": setup_openai, "c": setup_claude, "d": setup_deepl, "l": setup_local}.get(choice, setup_gemini)()


# ---------------------------------------------------------------- step 3: channel settings

def describe(v: dict) -> None:
    print(t("   Język oryginału: ", "   Source language: ") + v["source_language"])
    print(t("   Języki docelowe: ", "   Target languages: ") + ", ".join(v["target_languages"]))
    print(t("   Nie tłumaczyć:   ", "   Never translate:  ") + (", ".join(v["do_not_translate"]) or "-"))
    print(t("   Opis kanału:     ", "   Channel context:  ") + v["channel_context"].split("\n")[0][:90])


def step_channel(force: bool = False) -> None:
    step(3, "Ustawienia kanału", "Channel settings")
    v = current_values()
    if v["channel_context"] and not force:
        describe(v)
        if not yes(t("Zmienić te ustawienia?", "Change these settings?"), default=False):
            ok(t("Ustawienia bez zmian.", "Settings unchanged."))
            return

    v["source_language"] = ask(t("W jakim języku piszesz tytuły i opisy? (kod, np. pl, en, de)",
                                 "Which language do you write titles and descriptions in? (code, e.g. en, pl, de)"),
                               v["source_language"]).lower()
    default_targets = [l for l in (v["target_languages"] or DEFAULT_TARGETS) if l != v["source_language"]]
    answer = ask(t("Na jakie języki tłumaczyć? (Enter = ta lista, albo wpisz kody po przecinku)",
                   "Which languages to translate into? (Enter = this list, or type codes separated by commas)"),
                 ", ".join(default_targets))
    v["target_languages"] = [l.strip() for l in answer.replace(";", ",").split(",")
                             if l.strip() and l.strip() != v["source_language"]]
    topic = ""
    while not topic:
        topic = ask(t("O czym jest kanał i kto go ogląda? (1-2 zdania, możesz po polsku)",
                      "What is the channel about and who watches it? (1-2 sentences)"))
    formal = ask(t("Jak zwracasz się do widza? 1 = na „ty”, 2 = na „Pan/Pani” / formalnie",
                   "How do you address viewers? 1 = informally (you/du/tú), 2 = formally"), "1") == "2"
    voice = ask(t("Opisz swój styl kilkoma słowami", "Describe your style in a few words"),
                t("bezpośredni, konkretny, spokojny", "direct, concrete, calm"))
    names = ask(t("Nazwy, których nie tłumaczyć: imię i nazwisko, marka, nazwy serii (po przecinku, Enter = brak)",
                  "Names never to translate: your name, brand, series names (comma separated, Enter = none)"),
                ", ".join(v["do_not_translate"]))
    v["do_not_translate"] = [n.strip() for n in names.split(",") if n.strip()]
    address = ('formally, exactly like the original (de "Sie", es "usted", fr "vous", it "Lei", pt "o senhor/a senhora", ru "вы")'
               if formal else
               'informally, one-to-one, exactly like the original (en "you", de "du", es "tú", fr "tu", it "tu", pt "você", ru "ты")')
    v["channel_context"] = (f"Channel: {topic}\n"
                            f"Address the viewer {address}. Never switch the form of address.\n"
                            f"Voice: {voice}. No hype words and no clickbait the original does not have.\n"
                            "Titles must pull as hard as the original, but never promise more than the original does.")
    save_config(v)
    ok(t("Zapisano ustawienia w data/config.toml.", "Settings saved in data/config.toml."))


# ---------------------------------------------------------------- step 4: sign in

def step_sign_in() -> object:
    import translate as tr
    step(4, "Logowanie do YouTube", "Sign in to YouTube")
    while True:
        if not c.TOKEN_FILE.exists():
            print(t("Za chwilę otworzy się przeglądarka. Co zobaczysz:",
                    "A browser window opens in a moment. What you will see:"))
            bullet(t(["Wybierz konto Google z kanałem. Jeśli Google zapyta o kanał, wybierz ten, który ma dostać tłumaczenia.",
                    "Ekran „Google nie zweryfikował tej aplikacji” jest normalny: to Twoja własna aplikacja z kroku 1. "
                    "Kliknij Zaawansowane (Advanced) → Otwórz Channel Translator (niebezpieczne) (Go to Channel Translator (unsafe)).",
                    "Zaznacz uprawnienie do zarządzania filmami YouTube → Kontynuuj (Continue).",
                    "Gdy zobaczysz „Zalogowano”, zamknij kartę i wróć tutaj."],
                   ["Pick the Google account with the channel. If Google asks for a channel, pick the one that should get translations.",
                    "The 'Google hasn't verified this app' screen is normal: it is your own app from step 1. "
                    "Click Advanced → Go to Channel Translator (unsafe).",
                    "Tick the permission to manage your YouTube videos → Continue.",
                    "When you see 'Signed in', close the tab and come back here."]))
            ask(t("Enter = otwórz przeglądarkę", "Enter = open the browser"))
        try:
            yt = tr.youtube_client()
            channel = tr.channel_info(yt)
        except Exception as e:
            hint = tr.explain_api_error(e)
            warn(t("Logowanie nieudane: {0}",
                   "Sign-in failed: {0}",
                   hint or e))
            bullet(t(["Konto musi być na liście użytkowników testowych (krok 1.4).",
                    "Nowy klient OAuth bywa aktywny dopiero po kilku minutach: odczekaj i spróbuj ponownie.",
                    "YouTube Data API musi być włączone (krok 1.2)."],
                   ["The account must be on the test users list (step 1.4).",
                    "A new OAuth client can take a few minutes to become active: wait and retry.",
                    "The YouTube Data API must be enabled (step 1.2)."]))
            c.TOKEN_FILE.unlink(missing_ok=True)
            if not yes(t("Spróbować ponownie?", "Try again?")):
                raise Abort from None
            continue
        if not channel:
            warn(t("To konto Google nie ma kanału. Zaloguj się ponownie i wybierz konto (albo kanał) z filmami.",
                   "This Google account has no channel. Sign in again and pick the account (or channel) with your videos."))
            c.TOKEN_FILE.unlink(missing_ok=True)
            continue
        name = channel["snippet"]["title"]
        if yes(t("Zalogowano do kanału „{0}”. To właściwy kanał?",
                 "Signed in to the channel '{0}'. Is this the right one?",
                 name)):
            ok(t("Logowanie gotowe. W trybie testowym Google prosi o ponowne logowanie co 7 dni: przeglądarka otworzy się wtedy sama.",
                 "Sign-in done. In testing mode Google asks you to sign in again every 7 days: the browser will open by itself."))
            return yt
        c.TOKEN_FILE.unlink(missing_ok=True)


# ---------------------------------------------------------------- optional: languages from viewer countries

def suggest_languages() -> bool:
    """Shows which languages the viewers' countries point to and adds the ones the user accepts."""
    import languages as lg
    import translate as tr
    print(t("Sprawdzę w YouTube Analytics, z jakich krajów oglądają Cię widzowie, i podpowiem języki.\n"
            "To osobne logowanie tylko do odczytu: nic nie zmienia na kanale i nie zapisuje się na dysku.",
            "I will check in YouTube Analytics which countries your viewers watch from and suggest languages.\n"
            "This is a separate read-only sign-in: it changes nothing on the channel and is not saved to disk."))
    if not c.CLIENT_SECRET.exists():
        warn(t("Najpierw przejdź konfigurację: „1 - Setup.bat”.", "Run the setup first: '1 - Setup.bat'."))
        return False
    ask(t("Enter = otwórz przeglądarkę (wybierz to samo konto i kanał)",
          "Enter = open the browser (pick the same account and channel)"))
    try:
        yt, analytics = lg.services(lg.sign_in())
        channel = tr.channel_info(yt)
        if not channel or not yes(t("Kanał „{0}”. To właściwy kanał?",
                                    "Channel '{0}'. Is this the right one?",
                                    channel['snippet']['title'])):
            warn(t("Pomijam podpowiedź: to nie ten kanał.", "Skipping the suggestion: not the right channel."))
            return False
        while True:
            try:
                countries = lg.fetch_countries(analytics)
                break
            except lg.AnalyticsDisabled:
                warn(t("Trzeba raz włączyć YouTube Analytics API w Twoim projekcie Google Cloud.",
                       "The YouTube Analytics API has to be enabled once in your Google Cloud project."))
                open_page(lg.ENABLE_URL)
                bullet(t(["Sprawdź na górnym pasku, że wybrany jest projekt Channel Translator.", "Kliknij Włącz (Enable) i odczekaj minutę."],
                         ["Check that the top bar shows the Channel Translator project.", "Click Enable and wait a minute."]))
                if ask(t("Enter = spróbuj ponownie, s = pomiń", "Enter = try again, s = skip")).lower().startswith("s"):
                    return False
        supported = {i["snippet"]["hl"] for i in yt.i18nLanguages().list(part="snippet").execute().get("items", [])}
    except Abort:
        raise
    except Exception as e:   # optional step: a failure here never blocks the setup
        warn(t("Nie udało się pobrać statystyk: {0}. Języki możesz dalej wpisać ręcznie.",
               "Could not read the statistics: {0}. You can still type the languages by hand.",
               e))
        return False

    v = current_values()
    r = lg.suggest(countries, v["source_language"], v["target_languages"], supported)
    if r["views"] < lg.MIN_VIEWS or not r["languages"]:
        print(t("Za mało wyświetleń z innych języków w ostatnim roku (ok. {0}), żeby coś podpowiedzieć. Języki"
                " bez zmian.",
                "Too few views from other languages in the last year (about {0}) to suggest anything. Languages"
                " unchanged.",
                r['views']))
        return False
    print(t("\nWidzowie z ostatniego roku według języka kraju (szacunek, bez Twojego języka):",
            "\nLast year's viewers by the language of their country (estimate, without your own language):"))
    for x in r["languages"][:15]:
        mark = t("już tłumaczysz", "already translated") if x["have"] else f"{G}{t('nowy', 'new')}{X}"
        print(f"   {x['lang']:<6} {x['share'] * 100:>4.0f}%   {mark}")
    print(f"{D}" + t("YouTube podaje kraj, a nie język: część widzów za granicą może mówić w Twoim języku.",
                     "YouTube reports the country, not the language: some viewers abroad may speak your language.") + X)
    new = [x["lang"] for x in r["languages"][:15] if not x["have"]]
    if not new:
        ok(t("Masz już wszystkie języki, na które wskazują kraje widzów.", "You already have every language your viewers' countries point to."))
        return False
    answer = ask(t("Dodać? Enter = wszystkie nowe ({0}), albo wpisz kody po przecinku, n = nic",
                   "Add them? Enter = all new ones ({0}), or type codes separated by commas, n = none",
                   ', '.join(new)))
    add, unknown = lg.parse_choice(answer, new, supported)
    if unknown:
        warn(t("YouTube nie zna kodów: {0} (pomijam).",
               "YouTube does not know these codes: {0} (skipped).",
               ', '.join(unknown)))
    add = [l for l in add if l not in v["target_languages"] and l != v["source_language"]]
    if not add:
        ok(t("Języki bez zmian.", "Languages unchanged."))
        return False
    v["target_languages"] = v["target_languages"] + add
    save_config(v)
    ok(t("Dodano: {0}. Następne uruchomienie „2 - Translate.bat” dopisze je w całym kanale.",
         "Added: {0}. The next run of '2 - Translate.bat' adds them across the channel.",
         ', '.join(add)))
    return True


def offer_language_suggestions() -> None:
    if yes(t("\nPodpowiedzieć języki na podstawie krajów widzów? (opcjonalne, ok. 2 min)",
             "\nSuggest languages based on your viewers' countries? (optional, about 2 min)"), default=False):
        suggest_languages()


# ---------------------------------------------------------------- step 5: preview and first run

def show_preview() -> bool:
    files = sorted(c.PREVIEW_DIR.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not files:
        return False
    data = json.loads(files[0].read_text(encoding="utf-8"))
    print(f"\n   {B}{t('Oryginał', 'Original')}:{X} {data['source']['title']}")
    for lang, loc in data.items():
        if lang != "source":
            print(f"   {lang:<6} {loc['title']}")
    print(f"   {D}{t('Pełne tłumaczenia z opisami:', 'Full translations with descriptions:')} {files[0]}{X}")
    return True


def step_preview() -> None:
    import translate as tr
    step(5, "Podgląd i pierwsze tłumaczenie", "Preview and first translation")
    c.setup_logging()
    if not translation_configured(c.load_config()):
        ok(t("Bez usługi AI pomijam podgląd. Konfiguracja jest gotowa: tłumacz z asystentem AI według AGENTS.md, punkt 4.",
             "No AI service, so no preview. Setup is done: translate with an AI assistant following AGENTS.md, section 4."))
        return
    already = any(v.get("auto") for v in c.load_state().get("videos", {}).values())
    if already and not yes(t("Tłumaczenia już działają na kanale. Zrobić jeszcze raz podgląd?",
                             "Translations already work on the channel. Run a preview again?"), default=False):
        return
    run_args = argparse.Namespace(dry_run=True, limit=1, video=None, force=False, auth_only=False, verbose=False)
    while True:
        print(t("Tłumaczę najnowszy film, któremu brakuje tłumaczeń. To tylko podgląd: nic nie trafia na YouTube.",
                "Translating the newest video that is missing translations. Preview only: nothing goes to YouTube."))
        for old in c.PREVIEW_DIR.glob("*.json"):
            old.unlink()
        tr.run(run_args)
        if not show_preview():
            ok(t("Żaden film nie potrzebuje teraz tłumaczeń (albo dzienny limit się skończył).",
                 "No video needs translations right now (or the daily limit ran out)."))
            return
        if yes(t("Tłumaczenia wyglądają dobrze?", "Do the translations look good?")):
            break
        print(t("Popraw opis kanału, styl i nazwy, a potem zrobię podgląd jeszcze raz.",
                "Adjust the channel description, style and names, then I will preview again."))
        # forget the cached preview, so the new settings are used
        state = c.load_state()
        for v in state.get("videos", {}).values():
            v.pop("pending", None)
        c.save_state(state)
        step_channel(force=True)

    if yes(t("Zapisać teraz tłumaczenia na YouTube dla wszystkich filmów, playlist i kanału, którym ich brakuje?",
             "Save translations to YouTube now for every video, playlist and the channel where they are missing?")):
        tr.run(argparse.Namespace(dry_run=False, limit=0, video=None, force=False, auth_only=False, verbose=False))


# ---------------------------------------------------------------- main

def main() -> int:
    c.setup_console()
    try:
        if "--suggest-languages" in sys.argv[1:]:   # advanced/Suggest languages.bat
            banner.logo()
            print()
            suggest_languages()
            return 0
        choose_language()
        step_google_cloud()
        step_gemini()
        step_channel()
        step_sign_in()
        offer_language_suggestions()
        step_preview()
    except (KeyboardInterrupt, Abort):
        print(t("\n\nKonfiguracja przerwana. Uruchom „1 - Setup.bat” ponownie, aby kontynuować od miejsca, w którym skończyłeś.",
                "\n\nSetup stopped. Run '1 - Setup.bat' again to continue where you left off."))
        return 1
    except SystemExit as e:
        print(f"\n{R}{e}{X}")
        return 1
    print(f"\n{G}{B}" + t("Gotowe! Channel Translator jest skonfigurowany.", "All set! Channel Translator is configured.") + X)
    if translation_configured(c.load_config()):
        print(t("Na co dzień: wrzuć film na YouTube (najlepiej jako zaplanowany albo niepubliczny), potem kliknij dwa razy „2 - Translate.bat”.",
                "Every day: upload a video to YouTube (ideally scheduled or unlisted), then double-click '2 - Translate.bat'."))
    else:
        print(t("Na co dzień: wrzuć film, otwórz ten folder w asystencie AI, wklej link do filmu i napisz „Przetłumacz ten film według AGENTS.md”.",
                "Every day: upload a video, open this folder in your AI assistant, paste the video link and say 'Translate this video following AGENTS.md'."))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
