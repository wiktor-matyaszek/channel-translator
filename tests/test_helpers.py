"""Captions files, the console banner and the settings file."""
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_srt_round_trip(tmp_path):
    import captions as cp
    cues = [{"start": 0.0, "end": 1.5, "text": "Cześć"}, {"start": 61.25, "end": 3725.0, "text": "Druga linia"}]
    f = tmp_path / "pl.srt"
    cp.write_srt(f, cues)
    back = cp.read_srt(f)
    assert [(c["start"], c["end"], c["text"]) for c in back] == [(0.0, 1.5, "Cześć"), (61.25, 3725.0, "Druga linia")]
    assert "01:02:05,000" in f.read_text(encoding="utf-8")


def test_parse_duration():
    import captions as cp
    assert cp.parse_duration("PT1M5S") == 65
    assert cp.parse_duration("PT1H") == 3600


def test_cues_from_words_cover_every_word():
    import captions as cp
    words = [{"text": w, "start": i * 0.4, "end": i * 0.4 + 0.35} for i, w in enumerate("To jest krótki test napisów z kropką.".split())]
    cues = cp.cues_from_words(words)
    assert cues and all(c["text"].strip() for c in cues)
    assert " ".join(c["text"].replace("\n", " ") for c in cues).split() == [w["text"] for w in words]


def test_banner_plain_text_when_not_a_console(capsys):
    import banner
    banner.show(["Channel Translator"], "by someone")
    out = capsys.readouterr().out
    assert "Channel Translator" in out and "\x1b[" not in out


def test_banner_letters_exist():
    import banner
    assert banner.width_of("Channel Translator") > banner.width_of("Channel") > 0
    assert all(ch.upper() in banner.GLYPHS for ch in "Channel Translator")


def test_settings_file_round_trip():
    import setup_wizard as sw
    rendered = tomllib.loads(sw.render_config(sw.DEFAULTS))
    example = tomllib.loads((ROOT / "app" / "config.example.toml").read_text(encoding="utf-8"))

    def keys(d, prefix=""):
        out = set()
        for k, v in d.items():
            out.add(prefix + k)
            if isinstance(v, dict) and k != "glossary" and k != "mirror":
                out |= keys(v, prefix + k + ".")
        return out
    assert keys(rendered) == keys(example)          # the template lists every setting the wizard writes
    assert rendered["translation"]["playlists"] is True and rendered["translation"]["channel"] is True


def test_messages_name_the_launcher_of_this_system(monkeypatch):
    import sys

    import common
    common.set_ui_lang("en")
    monkeypatch.setattr(sys, "platform", "win32")
    assert common.t("x", "Run '1 - Setup.bat'.") == "Run '1 - Setup.bat'."
    monkeypatch.setattr(sys, "platform", "darwin")
    assert common.t("x", "Run '1 - Setup.bat'.") == "Run '1 - Setup.command'."
    assert common.t(["x"], ["Run 3 - Report.bat", "ok"]) == ["Run 3 - Report.command", "ok"]
