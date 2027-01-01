"""HTML report: statuses per language, captions and dubbing from the state, safe HTML."""
import argparse
import codecs
import csv
import os
import sys

import pytest
from conftest import DATA, FakeYouTube, HttpError, channel, playlist, video


def full_run(tr, monkeypatch, yt):
    monkeypatch.setattr(tr, "youtube_client", lambda: yt)
    import googleapiclient.errors as ge
    monkeypatch.setattr(ge, "HttpError", HttpError)
    tr.run(argparse.Namespace(dry_run=False, limit=0, video=None, force=False, auth_only=False,
                              verbose=False, translations=None))


def test_statuses_and_render(env, monkeypatch):
    tr, cfg = env
    import report
    monkeypatch.setattr(report, "load_config", lambda: cfg)
    yt = FakeYouTube(
        videos=[video("v1", title="Pierwszy <script>alert(1)</script>"),
                video("v2", locs={"de": {"title": "Von Hand", "description": "x"}}),
                video("v3", title="Stary"),
                video("v4", default="en")],
        playlists=[playlist("PL1")], channel=channel())
    full_run(tr, monkeypatch, yt)
    yt.video_items["v3"]["snippet"]["title"] = "Nowy"            # original changed after translation

    state = tr.load_state()
    state.setdefault("captions", {})["v1"] = {"en": "hash"}
    state["dubbing_uploaded"] = {"v1": ["de"]}
    (DATA / "captions" / "v2").mkdir(parents=True)
    (DATA / "captions" / "v2" / "en.srt").write_text("1\n00:00:00,000 --> 00:00:01,000\nHi\n", encoding="utf-8")
    quota = tr.Quota(state, 10000)

    d = report.collect(yt, cfg, state, quota)
    cells = {r["id"]: r["cells"] for r in d["videos"]}
    assert cells["v1"]["en"]["title"] == report.AUTO
    assert cells["v2"]["de"]["title"] == report.MANUAL
    assert cells["v3"]["en"]["title"] == report.STALE
    assert cells["v4"]["en"]["title"] == report.OTHER
    assert cells["v1"]["en"]["captions"] == "sent" and cells["v1"]["de"]["dub"] is True
    assert cells["v2"]["en"]["captions"] == "waiting"
    assert d["playlists"][0]["cells"]["en"]["title"] == report.AUTO
    assert d["channel_rows"][0]["cells"]["de"]["title"] == report.AUTO
    assert yt.updates and all(u for u in yt.updates)               # collect() itself never writes
    n = len(yt.updates)
    report.collect(yt, cfg, state, quota)
    assert len(yt.updates) == n

    page = report.render(d)
    assert "<script>alert(1)</script>" not in page and "&lt;script&gt;" in page
    assert "studio.youtube.com/video/v1/translations" in page
    assert page.count("<tr data-t=") == 4 + 1 + 1                 # videos + playlist + channel


def run_main(report, cfg, monkeypatch, *args):
    monkeypatch.setattr(report, "load_config", lambda: cfg)
    monkeypatch.setattr(report, "setup_console", lambda: None)
    monkeypatch.setattr(report, "setup_logging", lambda verbose: None)
    monkeypatch.setattr(sys, "argv", ["report.py", *args])
    return report.main()


@pytest.mark.parametrize("delimiter", [",", ";"])
def test_report_writes_csv_next_to_html(env, monkeypatch, delimiter):
    tr, cfg = env
    import report

    monkeypatch.setattr(report, "csv_delimiter", lambda: delimiter)
    cfg["target_languages"] = ["de", "pl", "en"]
    title = 'Żółć, "Łódź"'
    yt = FakeYouTube(
        videos=[video("v1", title=title, locs={"en": {"title": "English"}}),
                video("-v2", title="=1+2", default="de")],
        playlists=[playlist("PL1")], channel=channel())
    full_run(tr, monkeypatch, yt)
    yt.video_items["v1"]["snippet"]["title"] += "!"
    del yt.playlist_items["PL1"]["localizations"]["de"]

    before = len(yt.updates)
    assert run_main(report, cfg, monkeypatch, "--no-open") == 0
    assert len(yt.updates) == before
    assert (DATA / "report.html").is_file()
    path = DATA / "report.csv"
    assert path.read_bytes().startswith(codecs.BOM_UTF8)
    with path.open(encoding="utf-8-sig", newline="") as f:
        assert list(csv.reader(f, delimiter=delimiter)) == [
            ["kind", "id", "title", "de", "en"],
            ["video", "v1", title + "!", "stale", "manual"],
            ["video", "'-v2", "'=1+2", "other", "other"],
            ["playlist", "PL1", "Playlista", "missing", "auto"],
            ["channel", "UC1", "Mój Kanał", "auto", "auto"],
        ]


def test_csv_open_in_excel_does_not_stop_the_report(env, monkeypatch):
    tr, cfg = env
    import report

    full_run(tr, monkeypatch, FakeYouTube(videos=[video("v1")], channel=channel()))
    opened, warnings = [], []

    def locked(d):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(report, "write_csv", locked)
    monkeypatch.setattr(report.webbrowser, "open", opened.append)
    monkeypatch.setattr(report.log, "warning", lambda msg, *args: warnings.append(msg % args))
    assert run_main(report, cfg, monkeypatch) == 0
    assert len(opened) == 1 and opened[0].endswith("report.html")
    assert len(warnings) == 1 and "report.csv" in warnings[0]


@pytest.mark.skipif(os.name != "nt", reason="Windows regional settings")
@pytest.mark.parametrize("setting, expected", [(";", ";"), (",", ","), ("\t", "\t"), ("", ","), ("; ", ",")])
def test_csv_delimiter_follows_windows(monkeypatch, setting, expected):
    import winreg

    import report

    monkeypatch.setattr(winreg, "QueryValueEx", lambda key, name: (setting, winreg.REG_SZ))
    assert report.csv_delimiter() == expected


def test_channel_without_language_note(env, monkeypatch):
    tr, cfg = env
    import report
    yt = FakeYouTube(videos=[video("v1")], channel=channel(default=None))
    d = report.collect(yt, cfg, tr.load_state(), tr.Quota(tr.load_state(), 10000))
    assert d["channel_has_lang"] is False
    assert "Customization" in report.render(d)
