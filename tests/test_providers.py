"""AI services besides Gemini: OpenAI, a local server, Claude and DeepL, against fake servers (no network, no keys)."""
import email.message
import io
import json
import urllib.error

import pytest

import providers as pv
from common import QuotaExhausted

CFG = {"source_language": "pl", "translation": {"do_not_translate": ["Wiktor Matyaszek"], "glossary": {}, "channel_context": ""},
       "ai": {"provider": "openai"}, "openai": {"api_key": "sk-test", "model": "gpt-test"},
       "claude": {"api_key": "ant-test", "model": "claude-opus-5-5"}, "deepl": {"api_key": "dl-test:fx"},
       "local": {"base_url": "http://localhost:1234/v1", "model": "qwen-test"}}


class FakeHTTP:
    """Replaces urllib.request.urlopen: replies come from a list, requests are recorded."""

    def __init__(self, replies):
        self.replies, self.requests = list(replies), []

    def __call__(self, req, timeout=None):
        body = json.loads(req.data) if req.data else None
        self.requests.append((req.full_url, dict(req.header_items()), body))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return io.BytesIO(json.dumps(reply).encode("utf-8"))


def http_error(code, body="", headers=None):
    h = email.message.Message()
    for k, v in (headers or {}).items():
        h[k] = v
    return urllib.error.HTTPError("http://x", code, "err", h, io.BytesIO(body.encode("utf-8")))


@pytest.fixture
def http(monkeypatch):
    monkeypatch.setattr(pv.time, "sleep", lambda s: None)
    monkeypatch.setattr(pv, "api_key", lambda cfg, name: (cfg.get(name, {}) or {}).get("api_key", ""))
    def use(replies):
        fake = FakeHTTP(replies)
        monkeypatch.setattr(pv.urllib.request, "urlopen", fake)
        return fake
    return use


def chat_reply(obj):
    return {"choices": [{"message": {"content": json.dumps(obj)}}]}


# ---------------------------------------------------------------- OpenAI / local

def test_openai_request_and_answer(http):
    fake = http([chat_reply({"en": {"title": "Hi", "description": "D"}})])
    out = pv.openai_json(CFG, "openai", "PROMPT")
    assert out == {"en": {"title": "Hi", "description": "D"}}
    url, headers, body = fake.requests[0]
    assert url == "https://api.openai.com/v1/chat/completions"
    assert headers["Authorization"] == "Bearer sk-test"
    assert body["model"] == "gpt-test" and body["response_format"] == {"type": "json_object"}
    assert body["messages"][0]["content"] == "PROMPT"


def test_openai_errors(http):
    http([http_error(429, '{"error":{"code":"insufficient_quota"}}')])
    with pytest.raises(QuotaExhausted):
        pv.openai_json(CFG, "openai", "P")
    http([http_error(401)])
    with pytest.raises(SystemExit):
        pv.openai_json(CFG, "openai", "P")
    fake = http([http_error(429, "slow down", {"retry-after": "1"}), chat_reply({"de": {"title": "T", "description": ""}})])
    assert "de" in pv.openai_json(CFG, "openai", "P") and len(fake.requests) == 2


def test_openai_needs_key_and_model(http):
    with pytest.raises(SystemExit):
        pv.openai_json({**CFG, "openai": {"model": "m"}}, "openai", "P")
    with pytest.raises(SystemExit):
        pv.openai_json({**CFG, "openai": {"api_key": "k"}}, "openai", "P")


def test_local_server_without_key_and_without_json_mode(http):
    cfg = {**CFG, "local": {"base_url": "http://localhost:1234/v1/", "model": "qwen-test"}}
    fake = http([http_error(400, "unknown field response_format"),
                 {"choices": [{"message": {"content": 'Sure!\n```json\n{"en": {"title": "A", "description": "B"}}\n```'}}]}])
    assert pv.openai_json(cfg, "local", "P") == {"en": {"title": "A", "description": "B"}}
    (url, headers, first), (_, _, second) = fake.requests
    assert url == "http://localhost:1234/v1/chat/completions"
    assert "Authorization" not in headers
    assert "response_format" in first and "response_format" not in second


def test_local_server_not_running(http):
    http([urllib.error.URLError("refused")])
    with pytest.raises(SystemExit, match="Ollama|LM Studio"):
        pv.openai_json(CFG, "local", "P")


def test_list_models_filters_chat_models(http):
    http([{"data": [{"id": "gpt-test"}, {"id": "whisper-1"}, {"id": "gpt-test-audio"}, {"id": "text-embedding-3"}]}])
    assert pv.list_models(CFG, "openai", "sk") == ["gpt-test"]


# ---------------------------------------------------------------- Claude

class FakeStream:
    def __init__(self, msg):
        self.msg = msg

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def get_final_message(self):
        return self.msg


class Block:
    def __init__(self, text):
        self.type, self.text = "text", text


class Msg:
    def __init__(self, text, stop="end_turn"):
        self.content, self.stop_reason = [Block(text)], stop


@pytest.fixture
def claude(monkeypatch):
    import anthropic
    calls = []

    def make(reply):
        class Messages:
            def __init__(self, beta):
                self.beta = beta

            def stream(self, **kw):
                calls.append((self.beta, kw))
                return FakeStream(reply)

        class Client:
            def __init__(self, api_key=None):
                self.api_key = api_key
                self.messages = Messages(False)
                self.beta = type("B", (), {"messages": Messages(True)})()
        monkeypatch.setattr(anthropic, "Anthropic", Client)
        return calls
    monkeypatch.setattr(pv, "api_key", lambda cfg, name: (cfg.get(name, {}) or {}).get("api_key", ""))
    return make


def test_claude_schema_and_fallback(claude):
    calls = claude(Msg(json.dumps({"en": {"title": "Hello", "description": "x"}, "de": {"title": "Hallo", "description": "y"}})))
    out = pv.claude_json(CFG, "PROMPT", ["en", "de"])
    assert out["de"]["title"] == "Hallo"
    beta, kw = calls[0]
    assert beta and kw["model"] == "claude-opus-5-5" and kw["fallbacks"] == "default"
    assert kw["betas"] == ["server-side-fallback-2026-07-01"]
    schema = kw["output_config"]["format"]["schema"]
    assert schema["required"] == ["en", "de"] and schema["additionalProperties"] is False


def test_claude_other_model_has_no_fallback(claude):
    calls = claude(Msg(json.dumps({"en": {"title": "Hi", "description": ""}})))
    pv.claude_json({**CFG, "claude": {"api_key": "k", "model": "claude-haiku-5-5"}}, "P", ["en"])
    beta, kw = calls[0]
    assert not beta and "fallbacks" not in kw and "betas" not in kw


def test_claude_refusal_is_model_unavailable(claude):
    claude(Msg("", stop="refusal"))
    with pytest.raises(pv.ModelUnavailable):
        pv.claude_json(CFG, "P", ["en"])


# ---------------------------------------------------------------- DeepL

def test_deepl_protects_links_names_hashtags_and_timestamps():
    text = "Wiktor Matyaszek & przyjaciele <3\n00:00 Start\nhttps://x.pl/a?b=1&c=2 @kanal #youtube"
    p = pv.protect(text, ["Wiktor Matyaszek"])
    for kept in ("<x>Wiktor Matyaszek</x>", "<x>00:00</x>", "<x>https://x.pl/a?b=1&amp;c=2</x>", "<x>@kanal</x>", "<x>#youtube</x>"):
        assert kept in p
    assert "&lt;3" in p and pv.unprotect(p) == text


def test_deepl_codes():
    assert pv.deepl_code("en") == "EN-US" and pv.deepl_code("pt") == "PT-BR" and pv.deepl_code("pt-PT") == "PT-PT"
    assert pv.deepl_code("zh-Hans") == "ZH-HANS" and pv.deepl_code("de") == "DE"


def test_deepl_translate(http, monkeypatch):
    monkeypatch.setattr(pv, "_deepl_targets", None)
    fake = http([[{"language": "EN-US"}, {"language": "DE"}],
                 {"translations": [{"text": "Hello <x>Wiktor Matyaszek</x>"}, {"text": "More at <x>https://x.pl</x>"}]}])
    out = pv.deepl_translate(CFG, "Cześć Wiktor Matyaszek", "Więcej na https://x.pl", ["en", "hi"])
    assert out == {"en": {"title": "Hello Wiktor Matyaszek", "description": "More at https://x.pl"}}   # hi: not supported
    url, headers, body = fake.requests[1]
    assert url == "https://api-free.deepl.com/v2/translate"                 # ":fx" key = free API
    assert headers["Authorization"] == "DeepL-Auth-Key dl-test:fx"
    assert body["target_lang"] == "EN-US" and body["source_lang"] == "PL" and body["ignore_tags"] == ["x"]


def test_deepl_limit(http, monkeypatch):
    monkeypatch.setattr(pv, "_deepl_targets", {"DE"})
    http([http_error(456)])
    with pytest.raises(QuotaExhausted):
        pv.deepl_translate(CFG, "T", "", ["de"])


# ---------------------------------------------------------------- choosing the service

def test_dispatch(env, monkeypatch):
    tr, cfg = env
    seen = []
    monkeypatch.setattr(pv, "openai_json", lambda c, name, prompt: seen.append(name) or {"en": {"title": "a", "description": ""}})
    monkeypatch.setattr(pv, "claude_json", lambda c, prompt, langs: seen.append("claude") or {})
    monkeypatch.setattr(pv, "deepl_translate", lambda c, ti, de, langs: seen.append("deepl") or {})
    for name in ("openai", "local", "claude", "deepl"):
        cfg["ai"] = {"provider": name}
        tr.translate_ai(cfg, "T", "D", ["en"])
    assert seen == ["openai", "local", "claude", "deepl"]
    cfg["ai"] = {"provider": "nope"}
    with pytest.raises(SystemExit):
        tr.translate_ai(cfg, "T", "D", ["en"])
