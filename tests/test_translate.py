"""Titles and descriptions of videos, playlists and the channel, against a fake YouTube (no network, no keys)."""
import argparse
import json

import pytest

from conftest import FakeYouTube, HttpError, channel, playlist, video


def args(**kw):
    base = dict(dry_run=False, limit=0, video=None, force=False, auth_only=False, verbose=False, translations=None)
    base.update(kw)
    return argparse.Namespace(**base)


def run(tr, monkeypatch, yt, **kw):
    monkeypatch.setattr(tr, "youtube_client", lambda: yt)
    import googleapiclient.errors as ge
    monkeypatch.setattr(ge, "HttpError", HttpError)
    return tr.run(args(**kw))


# ---------------------------------------------------------------- pure functions

def test_plan_video_skips_manual_and_source(env):
    tr, _ = env
    v = video("v1", locs={"de": {"title": "Handarbeit", "description": "x"}})
    todo, reason = tr.plan_video(v, ["pl", "en", "de"], "pl", {}, False)
    assert todo == ["en"] and reason == ""


def test_plan_video_other_default_language(env):
    tr, _ = env
    todo, reason = tr.plan_video(video("v1", default="en"), ["de"], "pl", {}, False)
    assert todo == [] and "en" in reason


def test_fit_description_char_limit_cuts_at_line(env):
    tr, _ = env
    text = "a" * 700 + "\n" + "b" * 600
    out = tr.fit_description(text, 1000)
    assert out == "a" * 700
    assert tr.fit_description("short", 1000) == "short"


def test_prompt_mentions_kind(env):
    tr, cfg = env
    assert "playlist TITLE" in tr.build_prompt(cfg | {"source_language": "pl"}, "T", "D", ["en"], "playlist")
    assert "brand name" in tr.build_prompt(cfg, "T", "D", ["en"], "channel")


# ---------------------------------------------------------------- full runs

def test_videos_playlists_and_channel(env, monkeypatch):
    tr, _ = env
    yt = FakeYouTube(
        videos=[video("v1"), video("v2", locs={"de": {"title": "Von Hand", "description": "x"}})],
        playlists=[playlist("PL1"), playlist("PL2", default="en")],   # PL2: other language, skipped
        channel=channel(),
    )
    assert run(tr, monkeypatch, yt) == 0
    by = {(r, b["id"]): (p, b) for r, p, b in yt.updates}
    assert set(by) == {("videos", "v1"), ("videos", "v2"), ("playlists", "PL1"), ("channels", "UC1")}

    # manual German translation of v2 is kept, English added
    _, b = by[("videos", "v2")]
    assert b["localizations"]["de"]["title"] == "Von Hand"
    assert b["localizations"]["en"]["title"] == "[en] Tytuł"
    assert b["snippet"]["tags"] == ["a"]                       # full snippet sent back

    part, b = by[("playlists", "PL1")]
    assert part == "snippet,localizations"
    assert b["snippet"] == {"title": "Playlista", "description": "Opis playlisty", "defaultLanguage": "pl"}
    assert b["localizations"]["de"]["title"] == "[de] Playlista"

    part, b = by[("channels", "UC1")]
    assert part == "localizations" and "snippet" not in b      # nothing but the translations
    assert set(b["localizations"]) == {"en", "de"}

    state = json.loads((tr.load_state.__globals__["STATE_FILE"]).read_text(encoding="utf-8"))
    assert set(state["playlists"]["PL1"]["auto"]) == {"en", "de"}
    assert set(state["channels"]["UC1"]["auto"]) == {"en", "de"}

    # second run: everything is up to date, nothing is sent
    yt.updates.clear()
    assert run(tr, monkeypatch, yt) == 0
    assert yt.updates == []


def test_changed_original_refreshes_own_but_not_edited(env, monkeypatch):
    tr, _ = env
    yt = FakeYouTube(playlists=[playlist("PL1")], channel=channel())
    run(tr, monkeypatch, yt)
    # someone edits the German playlist title in Studio, then the original changes
    yt.playlist_items["PL1"]["localizations"]["de"]["title"] = "Bearbeitet"
    yt.playlist_items["PL1"]["snippet"]["title"] = "Nowa nazwa"
    yt.updates.clear()
    run(tr, monkeypatch, yt)
    (_, _, b), = [u for u in yt.updates if u[0] == "playlists"]
    assert b["localizations"]["en"]["title"] == "[en] Nowa nazwa"   # ours: refreshed
    assert b["localizations"]["de"]["title"] == "Bearbeitet"        # edited by hand: kept


def test_channel_without_language_is_skipped(env, monkeypatch):
    tr, _ = env
    yt = FakeYouTube(channel=channel(default=None))
    assert run(tr, monkeypatch, yt) == 0
    assert [u for u in yt.updates if u[0] == "channels"] == []


@pytest.mark.parametrize("kw", [dict(video=["v1"]), dict(limit=1)])
def test_video_or_limit_runs_leave_playlists_alone(env, monkeypatch, kw):
    tr, _ = env
    yt = FakeYouTube(videos=[video("v1")], playlists=[playlist("PL1")], channel=channel())
    run(tr, monkeypatch, yt, **kw)
    assert {u[0] for u in yt.updates} == {"videos"}


def test_options_off(env, monkeypatch):
    tr, cfg = env
    cfg["translation"].update(playlists=False, channel=False)
    yt = FakeYouTube(videos=[video("v1")], playlists=[playlist("PL1")], channel=channel())
    run(tr, monkeypatch, yt)
    assert {u[0] for u in yt.updates} == {"videos"}


def test_dry_run_writes_previews_only(env, monkeypatch):
    tr, _ = env
    yt = FakeYouTube(videos=[video("v1")], playlists=[playlist("PL1")], channel=channel())
    run(tr, monkeypatch, yt, dry_run=True)
    assert yt.updates == []
    names = sorted(p.name for p in tr.PREVIEW_DIR.glob("*.json"))
    assert names == ["channel.json", "playlist-PL1.json", "v1.json"]


# ---------------------------------------------------------------- --translations (no Gemini)

def test_translations_file_flow(env, monkeypatch, tmp_path):
    tr, _ = env
    monkeypatch.setattr(tr.Translator, "translate", lambda *a, **k: pytest.fail("Gemini must not be called"))
    yt = FakeYouTube(videos=[video("v1", locs={"de": {"title": "Von Hand", "description": "x"}})],
                     playlists=[playlist("PL1")], channel=channel())
    f = tmp_path / "v1.json"
    assert run(tr, monkeypatch, yt, video=["v1"], translations=str(f)) == 0
    tpl = json.loads(f.read_text(encoding="utf-8"))
    assert set(tpl) == {"source", "en"} and yt.updates == []          # de is manual: not offered

    tpl["en"] = {"title": "How to <record>", "description": "Description"}
    tpl["fr"] = {"title": "Comment", "description": "Desc FR"}
    f.write_text(json.dumps(tpl, ensure_ascii=False), encoding="utf-8")
    assert run(tr, monkeypatch, yt, video=["v1"], translations=str(f)) == 0
    (name, _, b), = yt.updates                                       # only the video, never playlists
    assert name == "videos"
    assert b["localizations"]["en"]["title"] == "How to ‹record›"
    assert b["localizations"]["fr"]["title"] == "Comment"
    assert b["localizations"]["de"]["title"] == "Von Hand"

    yt.video_items["v1"]["snippet"]["title"] = "Nowy"                # original changed: file refused
    with pytest.raises(SystemExit):
        run(tr, monkeypatch, yt, video=["v1"], translations=str(f))
