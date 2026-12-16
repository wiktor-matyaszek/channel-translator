"""Test setup: a temporary data folder (never the real data/), the app folder on sys.path and a fake YouTube API.
No network, no keys: Gemini and YouTube are replaced by fakes."""
import copy
import os
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

DATA = Path(tempfile.mkdtemp(prefix="channel-translator-tests-"))
os.environ["CHANNEL_TRANSLATOR_DATA"] = str(DATA)
os.environ.pop("GEMINI_API_KEY", None)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

import common  # noqa: E402

common.user_env = lambda name: ""   # never read real Windows environment variables


class HttpError(Exception):
    """Stand-in for googleapiclient.errors.HttpError."""


class Call:
    def __init__(self, fn):
        self.fn = fn

    def execute(self):
        return self.fn()


class FakeYouTube:
    """Just enough of the YouTube Data API v3 for translate.py and report.py."""

    def __init__(self, videos=(), playlists=(), channel=None):
        self.video_items = {v["id"]: copy.deepcopy(v) for v in videos}
        self.playlist_items = {p["id"]: copy.deepcopy(p) for p in playlists}
        self.channel = copy.deepcopy(channel)
        self.updates = []           # (resource, part, body)

    # videos / playlists / channels share list + update
    def videos(self):
        return Resource(self, "videos", self.video_items)

    def playlists(self):
        return Resource(self, "playlists", self.playlist_items)

    def channels(self):
        return Resource(self, "channels", {self.channel["id"]: self.channel} if self.channel else {})

    def playlistItems(self):
        yt = self

        class Items:
            def list(self, **kw):
                return Call(lambda: {"items": [{"contentDetails": {"videoId": i}} for i in yt.video_items]})
        return Items()

    def i18nLanguages(self):
        class Langs:
            def list(self, **kw):
                return Call(lambda: {"items": [{"snippet": {"hl": h}} for h in
                                               ("pl", "en", "en-US", "de", "es", "fr", "pt", "it", "uk", "cs")]})
        return Langs()


class Resource:
    def __init__(self, yt, name, items):
        self.yt, self.name, self.items = yt, name, items

    def list(self, **kw):
        def run():
            if self.name == "channels":
                ch = self.yt.channel
                if not ch:
                    return {"items": []}
                out = copy.deepcopy(ch)
                out.setdefault("contentDetails", {"relatedPlaylists": {"uploads": "UU"}})
                return {"items": [out]}
            if "id" in kw:
                ids = kw["id"].split(",")
                return {"items": [copy.deepcopy(self.items[i]) for i in ids if i in self.items]}
            return {"items": [copy.deepcopy(x) for x in self.items.values()]}
        return Call(run)

    def update(self, part, body):
        def run():
            self.yt.updates.append((self.name, part, copy.deepcopy(body)))
            item = self.items[body["id"]]
            if "snippet" in body:
                item["snippet"].update(body["snippet"])
            if "localizations" in body:
                item["localizations"] = body["localizations"]
            return body
        return Call(run)


def fake_translate(self, title, desc, langs, kind="video"):
    return {l: {"title": f"[{l}] {title}", "description": f"[{l}] {desc}" if desc else ""} for l in langs}


CONFIG = {
    "ui_language": "en",
    "source_language": "pl",
    "target_languages": ["en", "de"],
    "youtube": {"daily_quota_budget": 10000, "skip_private": False},
    "translation": {"languages_per_request": 0, "channel_context": "", "do_not_translate": [],
                    "mirror": {"en-US": "en"}, "playlists": True, "channel": True, "glossary": {}},
    "captions": {}, "gemini": {"api_key": "", "models": ["fake"], "temperature": 0.4},
}


@pytest.fixture
def env(monkeypatch):
    """Clean data folder + patched translate module. Returns (translate module, config dict)."""
    shutil.rmtree(DATA, ignore_errors=True)
    DATA.mkdir(parents=True)
    import translate as tr
    cfg = copy.deepcopy(CONFIG)
    monkeypatch.setattr(tr, "load_config", lambda: cfg)
    monkeypatch.setattr(tr.Translator, "translate", fake_translate)
    monkeypatch.setattr(tr, "gemini_key", lambda cfg=None: "")
    return tr, cfg


def video(vid, title="Tytuł", desc="Opis", locs=None, default="pl"):
    sn = {"title": title, "description": desc, "tags": ["a"], "categoryId": "22"}
    if default:
        sn["defaultLanguage"] = default
    return {"id": vid, "snippet": sn, "status": {"privacyStatus": "public"}, "localizations": locs or {}}


def playlist(pid, title="Playlista", desc="Opis playlisty", locs=None, default=None):
    sn = {"title": title, "description": desc}
    if default:
        sn["defaultLanguage"] = default
    return {"id": pid, "snippet": sn, "localizations": locs or {}}


def channel(cid="UC1", title="Mój Kanał", desc="O kanale", locs=None, default="pl"):
    sn = {"title": title, "description": desc}
    if default:
        sn["defaultLanguage"] = default
    return {"id": cid, "snippet": sn, "localizations": locs or {}}
