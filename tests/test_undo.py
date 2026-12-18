"""Undo: removes the tool's own translations and nothing else."""
import argparse
import builtins

import pytest

import common
from conftest import DATA, FakeYouTube, HttpError, channel, playlist, video
from test_translate import run as translate


@pytest.fixture
def undo(env, monkeypatch):
    import setup_wizard as sw
    import undo as un
    tr, cfg = env
    common.set_ui_lang("en")
    values = sw.current_values()
    values.update(source_language="pl", target_languages=["en", "de"])
    sw.save_config(values)
    monkeypatch.setattr(un, "load_config", lambda: cfg)
    yt = FakeYouTube(videos=[video("v1"), video("v2", locs={"de": {"title": "Von Hand", "description": "x"}})],
                     playlists=[playlist("PL1")], channel=channel())
    translate(tr, monkeypatch, yt)
    yt.updates.clear()

    def start(*answers, lang="", dry_run=False):
        it = iter(answers)
        monkeypatch.setattr(builtins, "input", lambda p="": next(it))
        return un.run(argparse.Namespace(lang=lang, dry_run=dry_run))
    return un, yt, start, tr


def locs(yt):
    return {"v1": set(yt.video_items["v1"]["localizations"]), "v2": set(yt.video_items["v2"]["localizations"]),
            "PL1": set(yt.playlist_items["PL1"]["localizations"]), "UC1": set(yt.channel["localizations"])}


def test_removes_one_language_and_keeps_manual(undo):
    _, yt, start, _ = undo
    assert start("de", "yes") == 0
    assert locs(yt) == {"v1": {"en"}, "v2": {"en", "de"}, "PL1": {"en"}, "UC1": {"en"}}
    assert yt.video_items["v2"]["localizations"]["de"]["title"] == "Von Hand"
    assert {(r, b["id"]) for r, _, b in yt.updates} == {("videos", "v1"), ("playlists", "PL1"), ("channels", "UC1")}
    body = next(b for r, _, b in yt.updates if r == "videos")
    assert body["snippet"]["title"] == "Tytuł" and body["snippet"]["tags"] == ["a"]     # nothing else is cleared
    assert next(p for r, p, _ in yt.updates if r == "channels") == "localizations"
    assert common.load_config()["target_languages"] == ["en"]                           # not added back next time


def test_edited_translation_stays(undo):
    _, yt, start, _ = undo
    yt.video_items["v1"]["localizations"]["de"]["title"] = "Im Studio bearbeitet"
    start("all", "yes")
    assert locs(yt) == {"v1": {"de"}, "v2": {"de"}, "PL1": set(), "UC1": set()}


@pytest.mark.parametrize("answers", [("",), ("de", ""), ("de", "n"), ("de", "y"), ("fr",)])
def test_nothing_without_a_full_yes(undo, answers):
    _, yt, start, _ = undo
    start(*answers)
    assert yt.updates == [] and common.load_config()["target_languages"] == ["en", "de"]


def test_dry_run(undo):
    _, yt, start, _ = undo
    assert start(dry_run=True) == 0 and start(lang="de", dry_run=True) == 0
    assert yt.updates == []


def test_adding_the_language_back_needs_no_ai(undo, monkeypatch):
    _, yt, start, tr = undo
    start("de", "yes")
    monkeypatch.setattr(tr.Translator, "translate", lambda *a, **k: pytest.fail("the removed text should be reused"))
    translate(tr, monkeypatch, yt)
    assert yt.video_items["v1"]["localizations"]["de"]["title"] == "[de] Tytuł"


def test_stops_at_the_daily_limit_and_continues_later(undo):
    un, yt, start, tr = undo
    state = common.load_state()
    state["quota"]["used"] = 10000 - 70          # room for the reads and one removal
    common.save_state(state)
    start("de", "yes")
    assert len(yt.updates) == 1
    state = common.load_state()
    state["quota"]["used"] = 0
    common.save_state(state)
    start("de", "yes")
    assert locs(yt) == {"v1": {"en"}, "v2": {"en", "de"}, "PL1": {"en"}, "UC1": {"en"}}


def test_one_failure_does_not_stop_the_rest(undo, monkeypatch):
    un, yt, start, _ = undo
    real = un.remove

    def flaky(yt_, kind, item, *a):
        if item["id"] == "v1":
            raise HttpError("boom")
        return real(yt_, kind, item, *a)
    monkeypatch.setattr(un, "remove", flaky)
    assert start("de", "yes") == 0
    assert locs(yt)["v1"] == {"en", "de"} and locs(yt)["PL1"] == {"en"}
    assert DATA.exists()
