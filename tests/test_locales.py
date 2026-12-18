"""Interface languages: app/locales/*.json against the texts in the code."""
import builtins
import sys

import pytest

import check_locales as cl
import common

LANGS = sorted(p.stem for p in (cl.APP / "locales").glob("*.json"))
TEXTS = cl.english_texts()      # also fails when a value is put into t() as an f-string


@pytest.fixture(autouse=True)
def english_again():
    yield
    common.set_ui_lang("en")


def test_there_are_languages():
    assert {"de", "es"} <= set(LANGS) and len(TEXTS) > 250


@pytest.mark.parametrize("lang", LANGS)
def test_translations_fit_the_code(lang):
    data = cl.load(lang)
    assert data.pop("_name")
    assert set(data) - set(TEXTS) == set(), "texts that no longer exist in the code: remove or update them"
    for en, text in data.items():
        if text:                # an empty one is shown in English
            assert cl.placeholders(en) == cl.placeholders(text), en
            assert (en[:1] == " ") == (text[:1] == " ") and (en[-1:] == " ") == (text[-1:] == " "), en
    missing = [x for x in TEXTS if not data.get(x)]
    assert len(missing) < len(TEXTS) / 5, f"run: python tests/check_locales.py {lang}"


def test_values_lists_and_fallback(monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setitem(common._locales, "xx", {"Hello {0}": "Hola {0}", "a": "A"})
    common.set_ui_lang("xx")
    assert common.t("Cześć {0}", "Hello {0}", "{x}") == "Hola {x}"
    assert common.t(["1"], ["a", "not translated"]) == ["A", "not translated"]
    common.set_ui_lang("pl")
    assert common.t("Cześć {0}", "Hello {0}", 5) == "Cześć 5"
    common.set_ui_lang("no-such-file")
    assert common.t("Cześć {0}", "Hello {0}", 5) == "Hello 5"


def test_wizard_offers_the_languages(env, monkeypatch, capsys):
    import setup_wizard as sw
    answers = iter(["9", "3"])
    monkeypatch.setattr(builtins, "input", lambda p="": next(answers))
    sw.choose_language()
    out = capsys.readouterr().out
    assert "1 = Polski   2 = English   3 = Deutsch   4 = Español" in out and "Einrichtung" in out
    cfg = common.load_config()
    assert cfg["ui_language"] == "de" and cfg["source_language"] == "de" and "de" not in cfg["target_languages"]


@pytest.mark.parametrize("lang, answer, expected", [("de", "j", True), ("es", "s", True), ("es", "Sí", True), ("de", "n", False),
                                                    ("pl", "t", True), ("en", "y", True), ("en", "s", False), ("pl", "s", False)])
def test_yes_in_every_language(monkeypatch, lang, answer, expected):
    import setup_wizard as sw
    common.set_ui_lang(lang)
    monkeypatch.setattr(builtins, "input", lambda p="": answer)
    assert sw.yes("?") is expected
