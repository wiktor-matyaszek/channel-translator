"""Shared paths, settings, state, logging and the UI language (Polish / English) for every script.

All user data (keys, sign-in token, settings, state, captions, dubbing) lives in ONE folder: data/.
It is git-ignored as a whole, so nothing personal can end up in the repository.
"""

import json
import logging
import os
import sys
import tomllib
from logging.handlers import RotatingFileHandler
from pathlib import Path

APP = Path(__file__).resolve().parent
ROOT = APP.parent
DATA = Path(os.environ.get("CHANNEL_TRANSLATOR_DATA") or ROOT / "data")

CONFIG_FILE = DATA / "config.toml"
CONFIG_TEMPLATE = APP / "config.example.toml"
CLIENT_SECRET = DATA / "client_secret.json"
TOKEN_FILE = DATA / "token.json"
STATE_FILE = DATA / "state.json"
LOG_DIR = DATA / "logs"
PREVIEW_DIR = DATA / "preview"
CAPTIONS_DIR = DATA / "captions"
VIDEO_LIST = CAPTIONS_DIR / "videos.json"      # dubbing: title, duration, optional project folder
CAPTION_ORDER = CAPTIONS_DIR / "order.json"    # optional: upload order of videos
DUB_DIR = DATA / "dubbing"
DUB_WORK = DUB_DIR / "_work"
VOICE_SAMPLE = DATA / "voice_sample.wav"

log = logging.getLogger("channel_translator")
_ui_lang: str | None = None
_locales: dict[str, dict] = {}


class QuotaExhausted(Exception):
    """Daily limit (YouTube or Gemini) used up: stop now, the rest goes on the next run."""


# ---------------------------------------------------------------- UI language

def ui_lang() -> str:
    global _ui_lang
    if _ui_lang is None:
        _ui_lang = "en"
        if CONFIG_FILE.exists():
            try:
                _ui_lang = load_config().get("ui_language", "en")
            except SystemExit:
                pass
    return _ui_lang


def set_ui_lang(lang: str) -> None:
    global _ui_lang
    _ui_lang = lang


def launcher_names(text: str) -> str:
    """Windows starts .bat files; the launchers in mac-linux/ have the same names ending with .command."""
    if sys.platform != "win32":
        for name in ("1 - Setup", "2 - Translate", "3 - Report"):
            text = text.replace(f"{name}.bat", f"{name}.command")
    return text


def locale(lang: str) -> dict:
    """app/locales/<lang>.json: {English text: translation}. Polish and English are written in the code."""
    if lang not in _locales:
        try:
            _locales[lang] = json.loads((APP / "locales" / f"{lang}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _locales[lang] = {}
    return _locales[lang]


def ui_languages() -> dict[str, str]:
    """{code: own name} of every language the program speaks."""
    files = sorted(p.stem for p in (APP / "locales").glob("*.json"))
    return {"pl": "Polski", "en": "English", **{code: locale(code).get("_name", code) for code in files}}


def t(pl, en, *values):
    """Message (or list of steps) in the language chosen in the setup (ui_language in config.toml).
    Values go into {0}, {1}…, never into an f-string: the English text is the key in app/locales/*.json.
    A text missing there is shown in English."""
    lang = ui_lang()

    def one(text: str) -> str:
        if lang not in ("pl", "en"):
            text = locale(lang).get(text) or text
        return launcher_names(text.format(*values) if values else text)
    chosen = pl if lang == "pl" else en
    return [one(x) for x in chosen] if isinstance(chosen, list) else one(chosen)


# ---------------------------------------------------------------- console and logs

def setup_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    if sys.platform == "win32":
        os.system("")  # turns on colours (ANSI) in the old Windows console


class ConsoleFormatter(logging.Formatter):
    """Console only: errors red, warnings yellow, successes (log_ok) green. The log file stays plain text."""
    COLOURS = {"error": "\033[31m", "warning": "\033[33m", "ok": "\033[32m"}

    def __init__(self, colour: bool):
        super().__init__("%(message)s")
        self.colour = colour

    def format(self, record: logging.LogRecord) -> str:
        msg = super().format(record)
        if not self.colour:
            return msg
        kind = ("error" if record.levelno >= logging.ERROR else "warning" if record.levelno >= logging.WARNING
                else "ok" if getattr(record, "ok", False) else None)
        return f"{self.COLOURS[kind]}{msg}\033[0m" if kind else msg


def log_ok(msg: str, *args) -> None:
    """A success message: green in the console."""
    log.info(msg, *args, extra={"ok": True})


def setup_logging(verbose: bool = False) -> None:
    """Console: short messages. File data/logs/channel-translator.log: everything, including error details."""
    if log.handlers:
        return
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)-7s %(message)s", "%Y-%m-%d %H:%M:%S")
    file_h = RotatingFileHandler(LOG_DIR / "channel-translator.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    file_h.setFormatter(fmt)
    file_h.setLevel(logging.DEBUG)
    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(ConsoleFormatter(sys.stdout.isatty() and not os.environ.get("NO_COLOR")))
    console.setLevel(logging.DEBUG if verbose else logging.INFO)
    log.addHandler(file_h)
    log.addHandler(console)
    log.setLevel(logging.DEBUG)


# ---------------------------------------------------------------- settings and state

def load_config() -> dict:
    if not CONFIG_FILE.exists():
        raise SystemExit(t("Brak ustawień (data/config.toml). Uruchom najpierw „1 - Setup.bat”.",
                           "No settings (data/config.toml). Run '1 - Setup.bat' first."))
    try:
        with CONFIG_FILE.open("rb") as f:
            return tomllib.load(f)
    except tomllib.TOMLDecodeError as e:
        raise SystemExit(t("Błąd w pliku data/config.toml: {0}. Popraw go albo uruchom ponownie „1 - Setup.bat”.",
                           "Error in data/config.toml: {0}. Fix it or run '1 - Setup.bat' again.",
                           e)) from None


def load_state() -> dict:
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return {"quota": {}, "videos": {}}


def save_state(state: dict) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    tmp = STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(STATE_FILE)


def user_env(name: str) -> str:
    """Environment variable, also one saved after this terminal was opened (Windows keeps it in the registry)."""
    value = os.environ.get(name, "")
    if not value and sys.platform == "win32":
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
                value = winreg.QueryValueEx(k, name)[0]
        except OSError:
            pass
    return value.strip().strip('"')


# Where each AI service's key is kept: a Windows user environment variable (set by the wizard), or
# api_key in that service's section of data/config.toml (macOS / Linux)
KEY_ENV = {"gemini": "GEMINI_API_KEY", "openai": "OPENAI_API_KEY", "claude": "ANTHROPIC_API_KEY",
           "deepl": "DEEPL_API_KEY", "local": "LOCAL_AI_API_KEY"}


def api_key(cfg: dict | None, name: str) -> str:
    return user_env(KEY_ENV[name]) or (((cfg or {}).get(name, {}) or {}).get("api_key", "") or "").strip()


def gemini_key(cfg: dict | None = None) -> str:
    return api_key(cfg, "gemini")
