"""Setup wizard step 2: choosing the AI service. Keys go to data/config.toml here (non-Windows path),
so the tests never touch the real Windows environment variables."""
import builtins
import sys

import pytest

import common


@pytest.fixture
def wiz(env, monkeypatch):
    import providers
    import setup_wizard as sw
    monkeypatch.setattr(sys, "platform", "linux")            # store keys in config.toml, not in the registry
    monkeypatch.setattr(sw.webbrowser, "open", lambda *a, **k: True)
    monkeypatch.setattr(sw.getpass, "getpass", lambda prompt="": "k" * 30)
    monkeypatch.setattr(providers, "check_key", lambda cfg, name, key: True)
    monkeypatch.setattr(sw, "check_gemini_key", lambda key: True)
    common.set_ui_lang("en")
    sw.save_config(sw.current_values())

    def answers(*items):
        it = iter(items)
        monkeypatch.setattr(builtins, "input", lambda prompt="": next(it))
    return sw, providers, answers


def saved():
    return common.load_config()


def test_claude(wiz):
    sw, _, answers = wiz
    answers("c")
    sw.step_gemini()
    cfg = saved()
    assert cfg["ai"]["provider"] == "claude" and cfg["claude"]["api_key"] == "k" * 30
    assert cfg["claude"]["model"] == "claude-opus-5-5"


def test_openai_picks_a_model_from_the_list(wiz, monkeypatch):
    sw, pv, answers = wiz
    monkeypatch.setattr(pv, "list_models", lambda cfg, name, key="": ["gpt-a", "gpt-b-mini"])
    answers("o", "2")
    sw.step_gemini()
    cfg = saved()
    assert cfg["ai"]["provider"] == "openai" and cfg["openai"]["model"] == "gpt-b-mini"


def test_local_server_down_model_typed_by_hand(wiz, monkeypatch):
    sw, pv, answers = wiz
    def down(*a, **k):
        raise OSError("refused")
    monkeypatch.setattr(pv, "list_models", down)
    answers("l", "http://localhost:1234/v1", "qwen3")
    sw.step_gemini()
    cfg = saved()
    assert cfg["ai"]["provider"] == "local"
    assert cfg["local"] == {"base_url": "http://localhost:1234/v1", "model": "qwen3"}


def test_deepl_and_gemini(wiz):
    sw, _, answers = wiz
    answers("d")
    sw.step_gemini()
    assert saved()["ai"]["provider"] == "deepl" and saved()["deepl"]["api_key"] == "k" * 30
    answers("y", "")                                        # ready -> change? yes -> Enter = Gemini
    sw.step_gemini()
    assert saved()["ai"]["provider"] == "gemini" and saved()["gemini"]["api_key"] == "k" * 30


def test_ready_service_is_kept(wiz):
    sw, _, answers = wiz
    answers("c")
    sw.step_gemini()
    answers("")                                             # "Change the service or key?" -> Enter = no
    sw.step_gemini()
    assert saved()["ai"]["provider"] == "claude"


def test_no_key_option(wiz):
    sw, _, answers = wiz
    answers("b")
    sw.step_gemini()
    assert saved()["ai"]["provider"] == "gemini" and not sw.translation_configured(saved())
