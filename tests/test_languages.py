"""Language suggestions from viewer countries: the estimate, the Analytics request and the wizard dialog (no network)."""
import builtins
import datetime as dt
import sys

import pytest

import common
import languages as lg
from conftest import DATA, Call, FakeYouTube, channel

SUPPORTED = {"pl", "en", "de", "es", "pt", "hi", "iw", "zh-TW", "fr", "uk", "ru", "no"}


class FakeAnalytics:
    def __init__(self, rows=None, error=None):
        self.rows, self.error, self.query_args = rows, error, None

    def reports(self):
        return self

    def query(self, **kw):
        self.query_args = kw

        def run():
            if self.error:
                raise self.error
            return {"rows": self.rows} if self.rows is not None else {}
        return Call(run)


def http_error(reason):
    import httplib2
    from googleapiclient.errors import HttpError
    return HttpError(httplib2.Response({"status": "403"}), reason.encode())


# ---------------------------------------------------------------- the estimate

def test_country_table_is_sane():
    for country, langs in lg.COUNTRY_LANGS.items():
        assert len(country) == 2 and country.isupper()
        assert langs and all(v > 0 for v in langs.values()) and sum(langs.values()) <= 1.0001, country


def test_suggest_leaves_out_the_source_language_and_marks_existing():
    r = lg.suggest([("PL", 9000), ("DE", 600), ("MX", 250), ("ES", 150)], "pl", ["de"], SUPPORTED)
    assert [(x["lang"], round(x["share"], 2), x["have"]) for x in r["languages"]] == [("de", .6, True), ("es", .4, False)]
    assert r["views"] == 1000 and r["source_views"] == 9000


def test_suggest_splits_countries_with_several_languages():
    r = lg.suggest([("UA", 1000)], "pl", [], SUPPORTED)
    assert {x["lang"]: round(x["share"], 2) for x in r["languages"]} == {"uk": .75, "ru": .25}


def test_suggest_drops_tiny_shares_unknown_countries_and_unsupported_languages():
    r = lg.suggest([("DE", 1000), ("FR", 5), ("JP", 500), ("ZZ", 9999)], "pl", [], SUPPORTED)   # ja is not in SUPPORTED
    assert [x["lang"] for x in r["languages"]] == ["de"]
    assert lg.suggest([], "pl", [], SUPPORTED)["languages"] == []


def test_suggest_variants_and_aliases():
    r = lg.suggest([("PT", 500), ("IL", 500)], "pl", ["pt-PT"], (SUPPORTED - {"iw"}) | {"he"})
    assert {x["lang"]: x["have"] for x in r["languages"]} == {"pt": True, "he": False}


def test_parse_choice():
    new = ["es", "hi"]
    assert lg.parse_choice("", new, SUPPORTED) == (["es", "hi"], [])
    assert lg.parse_choice(" ES, zh-tw; xx es", new, SUPPORTED) == (["es", "zh-TW"], ["xx"])
    for none in ("n", "N", "nie", "no"):        # "no" alone means "none", not Norwegian
        assert lg.parse_choice(none, new, SUPPORTED) == ([], [])
    assert lg.parse_choice("no, es", new, SUPPORTED) == (["no", "es"], [])


def test_codes_with_two_names():
    known = {"iw", "zh-CN", "zh-TW", "pt-PT", "en", "no", "fil"}
    assert lg.resolve(["he", "zh-Hans", "zh-hant", "PT-pt", "en", "nb", "tl", "xx"], known) == (
        ["iw", "zh-CN", "zh-TW", "pt-PT", "en", "no", "fil"], ["xx"])
    assert lg.resolve(["iw", "zh-CN"], {"he", "zh-Hans"}) == (["he", "zh-Hans"], [])     # works the other way round too
    assert lg.resolve(["zh-Hans", "zh-CN"], {"zh-CN"}) == (["zh-CN"], [])                # never twice


def test_translation_uses_the_code_youtube_knows(env, monkeypatch):
    from test_translate import run
    from conftest import video
    import report
    tr, cfg = env
    cfg["target_languages"] = ["en", "zh-Hans"]
    monkeypatch.setattr(tr, "supported_languages", lambda yt, quota: {"pl", "en", "zh-CN"})
    yt = FakeYouTube(videos=[video("v1")], channel=channel(default=None))
    run(tr, monkeypatch, yt)
    assert set(yt.video_items["v1"]["localizations"]) == {"en", "zh-CN"}
    yt.updates.clear()
    run(tr, monkeypatch, yt)
    assert yt.updates == []                                            # nothing is translated twice
    cells = report.collect(yt, cfg, tr.load_state(), tr.Quota(tr.load_state(), 10000))["videos"][0]["cells"]
    assert cells["zh-Hans"]["title"] == report.AUTO


# ---------------------------------------------------------------- the Analytics request

def test_fetch_countries():
    a = FakeAnalytics([["PL", 10], ["DE", 3]])
    assert lg.fetch_countries(a, dt.date(2026, 12, 18)) == [("PL", 10), ("DE", 3)]
    q = a.query_args
    assert q["ids"] == "channel==MINE" and q["dimensions"] == "country" and q["metrics"] == "views"
    assert (q["startDate"], q["endDate"]) == ("2025-12-18", "2026-12-18")
    assert lg.fetch_countries(FakeAnalytics()) == []


def test_fetch_countries_api_not_enabled():
    with pytest.raises(lg.AnalyticsDisabled):
        lg.fetch_countries(FakeAnalytics(error=http_error('{"reason": "accessNotConfigured"}')))


def test_sign_in_is_read_only():
    assert lg.SCOPES and all(s.endswith(".readonly") for s in lg.SCOPES)


# ---------------------------------------------------------------- the dialog

@pytest.fixture
def dialog(env, monkeypatch):
    import setup_wizard as sw
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(sw.webbrowser, "open", lambda *a, **k: True)
    common.set_ui_lang("en")
    values = sw.current_values()
    values.update(source_language="pl", target_languages=["en", "de"])
    sw.save_config(values)
    common.CLIENT_SECRET.write_text("{}", encoding="utf-8")

    def start(analytics, *answers):
        prompts, it = [], iter(answers)
        monkeypatch.setattr(builtins, "input", lambda p="": prompts.append(p) or next(it))
        monkeypatch.setattr(lg, "sign_in", lambda: "creds")
        monkeypatch.setattr(lg, "services", lambda creds: (FakeYouTube(channel=channel()), analytics))
        return prompts
    return sw, start


def targets():
    return common.load_config()["target_languages"]


ROWS = [["PL", 9000], ["DE", 500], ["MX", 400], ["FR", 100]]


def test_enter_adds_all_new_languages(dialog):
    sw, start = dialog
    start(FakeAnalytics(ROWS), "", "y", "")
    assert sw.suggest_languages() is True
    assert targets() == ["en", "de", "es", "fr"]
    assert not list(DATA.glob("*token*"))           # the one-time sign-in is never saved


def test_nothing_is_added_without_consent(dialog):
    sw, start = dialog
    start(FakeAnalytics(ROWS), "", "y", "n")
    assert sw.suggest_languages() is False and targets() == ["en", "de"]


def test_wrong_channel_and_too_few_views(dialog):
    sw, start = dialog
    start(FakeAnalytics(ROWS), "", "n")
    assert sw.suggest_languages() is False
    start(FakeAnalytics([["PL", 9000], ["MX", 20]]), "", "y")
    assert sw.suggest_languages() is False
    assert targets() == ["en", "de"]


def test_api_disabled_then_enabled(dialog):
    sw, start = dialog
    a = FakeAnalytics(ROWS, error=http_error("SERVICE_DISABLED"))
    start(a, "", "y")
    answers = iter(["", "y", "", "es"])

    def answer(prompt=""):
        if "try again" in prompt:
            a.error = None                          # the user has just clicked Enable
        return next(answers)
    builtins.input, old = answer, builtins.input
    try:
        assert sw.suggest_languages() is True
    finally:
        builtins.input = old
    assert targets() == ["en", "de", "es"]


def test_failure_never_stops_the_setup(dialog):
    sw, start = dialog
    start(FakeAnalytics(error=RuntimeError("boom")), "", "y")
    assert sw.suggest_languages() is False and targets() == ["en", "de"]


def test_offer_defaults_to_no(dialog, monkeypatch):
    sw, start = dialog
    start(FakeAnalytics(ROWS), "")
    monkeypatch.setattr(sw, "suggest_languages", lambda: pytest.fail("must not start without a yes"))
    sw.offer_language_suggestions()
