"""AI services that translate titles and descriptions, besides Gemini (which lives in translate.py).

  openai  OpenAI API (paid), Chat Completions with JSON output
  local   any OpenAI-compatible server on your computer: Ollama, LM Studio, llama.cpp (free, your GPU)
  claude  Anthropic Claude through the official `anthropic` library, JSON guaranteed by a schema (paid)
  deepl   DeepL API (free tier with a monthly character limit); a translation engine, not a chat model:
          links, @handles, hashtags, timestamps and do_not_translate names are protected, the channel
          context and glossary are not used

Every function returns {lang: {"title": ..., "description": ...}} and raises:
  QuotaExhausted   limit or credits used up: stop, the rest on the next run
  ModelUnavailable overloaded, unreachable or an unusable answer: this item fails, the run goes on
  SystemExit(text) something the user must fix (missing or rejected key, unknown model)
"""
import html
import json
import re
import time
import urllib.error
import urllib.request

from common import QuotaExhausted, api_key, log, t

PROVIDERS = ("gemini", "openai", "claude", "deepl", "local")
NAMES = {"gemini": "Gemini", "openai": "OpenAI", "claude": "Claude", "deepl": "DeepL"}


def label(name: str) -> str:
    return NAMES.get(name) or t("model lokalny", "local model")
DEFAULT_LOCAL_URL = "http://localhost:11434/v1"        # Ollama; LM Studio: http://localhost:1234/v1
OPENAI_URL = "https://api.openai.com/v1"
CLAUDE_DEFAULT_MODEL = "claude-opus-5-5"
# models that accept the server-side refusal fallback (others get the plain request)
CLAUDE_FALLBACK_MODELS = {"claude-opus-5-5", "claude-opus-5", "claude-sonnet-5-5", "claude-fable-5-2", "claude-fable-5-1"}


class ModelUnavailable(Exception):
    """Model overloaded, removed, unreachable or keeps returning unusable answers."""


def provider(cfg: dict) -> str:
    name = (cfg.get("ai", {}).get("provider") or "gemini").strip().lower()
    if name not in PROVIDERS:
        raise SystemExit(t("Nieznana usługa AI „{0}” w data/config.toml ([ai] provider). Dozwolone: {1}.",
                           "Unknown AI service '{0}' in data/config.toml ([ai] provider). Allowed: {1}.",
                           name, ', '.join(PROVIDERS)))
    return name


def parse_json_reply(text: str) -> dict:
    """JSON object from a model answer, also when it is wrapped in ``` fences or has text around it."""
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start >= 0 and end > start:
            return json.loads(text[start:end + 1])
        raise


def need_key(cfg: dict, name: str) -> str:
    key = api_key(cfg, name)
    if not key:
        raise SystemExit(t("Brak klucza {0}. Dodaj go w „1 - Setup.bat” (krok 2) albo zmień usługę w data/config.toml ([ai]"
                           " provider).",
                           "No {0} key. Add it in '1 - Setup.bat' (step 2) or change the service in data/config.toml ([ai]"
                           " provider).",
                           label(name)))
    return key


# ---------------------------------------------------------------- OpenAI and local (OpenAI-compatible) servers

def base_url(cfg: dict, name: str) -> str:
    default = OPENAI_URL if name == "openai" else DEFAULT_LOCAL_URL
    return (cfg.get(name, {}).get("base_url") or default).rstrip("/")


def http_json(url: str, body: dict | None, headers: dict, timeout: int) -> dict:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", **headers})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.load(resp)


def openai_json(cfg: dict, name: str, prompt: str) -> dict:
    """One translation request to OpenAI or a local OpenAI-compatible server."""
    sec = cfg.get(name, {})
    key = need_key(cfg, name) if name == "openai" else api_key(cfg, name)
    model = (sec.get("model") or "").strip()
    if not model:
        raise SystemExit(t("Brak nazwy modelu dla {0}. Uruchom „1 - Setup.bat” (krok 2) albo wpisz model w data/config.toml"
                           " ([{1}] model).",
                           "No model name for {0}. Run '1 - Setup.bat' (step 2) or set it in data/config.toml ([{1}]"
                           " model).",
                           label(name), name))
    url = base_url(cfg, name) + "/chat/completions"
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    body = {"model": model, "messages": [{"role": "user", "content": prompt}], "response_format": {"type": "json_object"}}
    overloaded = 0
    for attempt in range(5):
        try:
            data = http_json(url, body, headers, timeout=900 if name == "local" else 300)
        except urllib.error.HTTPError as e:
            msg = e.read().decode("utf-8", errors="replace")
            if e.code in (401, 403):
                raise SystemExit(t("{0} odrzucił klucz. Uruchom ponownie „1 - Setup.bat” (krok 2).",
                                   "{0} rejected the key. Run '1 - Setup.bat' again (step 2).",
                                   label(name))) from None
            if e.code == 404 or "model_not_found" in msg:
                raise SystemExit(t("{0}: model „{1}” nie istnieje albo nie masz do niego dostępu. Zmień go w „1 - Setup.bat” (krok"
                                   " 2).",
                                   "{0}: model '{1}' does not exist or you have no access. Change it in '1 - Setup.bat' (step 2).",
                                   label(name), model)) from None
            if e.code == 429:
                if "insufficient_quota" in msg or "billing" in msg.lower():
                    raise QuotaExhausted(t("OpenAI: brak środków albo limit konta", "OpenAI: no credits or account limit")) from None
                wait = int(e.headers.get("retry-after", "0") or 0) or 20 * (attempt + 1)
                log.info(t("%s: limit zapytań, czekam %ss", "%s: rate limit, waiting %ss"), label(name), wait)
                time.sleep(wait)
                continue
            if e.code == 400 and "response_format" in msg and "response_format" in body:
                body.pop("response_format")   # some local servers do not know JSON mode: the prompt asks for JSON anyway
                continue
            if e.code >= 500:
                overloaded += 1
                if overloaded > 2:
                    raise ModelUnavailable(t("przeciążony (HTTP {0})",
                                             "overloaded (HTTP {0})",
                                             e.code)) from None
                time.sleep(15 * overloaded)
                continue
            raise RuntimeError(f"{label(name)} HTTP {e.code}: {msg[:400]}") from None
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if name == "local":
                raise SystemExit(t("Nie mogę połączyć się z modelem lokalnym pod {0}. Uruchom Ollamę albo LM Studio (serwer z"
                                   " włączonym modelem) i spróbuj ponownie.",
                                   "Cannot reach the local model at {0}. Start Ollama or LM Studio (server with the model loaded)"
                                   " and try again.",
                                   base_url(cfg, name))) from None
            log.warning(t("%s: błąd sieci (%s), ponawiam", "%s: network error (%s), retrying"), label(name), e)
            time.sleep(20 * (attempt + 1))
            continue
        try:
            return parse_json_reply(data["choices"][0]["message"]["content"] or "")
        except (KeyError, IndexError, TypeError, json.JSONDecodeError) as e:
            log.warning(t("%s: nieczytelna odpowiedź (%s), ponawiam", "%s: unreadable answer (%s), retrying"), label(name), e)
    raise ModelUnavailable(t("brak poprawnej odpowiedzi po 5 próbach", "no valid answer after 5 attempts"))


def list_models(cfg: dict, name: str, key: str = "") -> list[str]:
    """Model names available to this key / on this local server (for the setup wizard)."""
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    data = http_json(base_url(cfg, name) + "/models", None, headers, timeout=20)
    ids = sorted(m.get("id", "") for m in data.get("data", []) if m.get("id"))
    if name == "openai":   # chat models only
        ids = [i for i in ids if i.startswith(("gpt", "o")) and not re.search(
            r"audio|realtime|tts|transcribe|image|search|embedding|moderation|dall-e|whisper|codex|computer", i)]
    return ids


# ---------------------------------------------------------------- Claude (Anthropic)

def lang_schema(langs: list[str]) -> dict:
    entry = {"type": "object", "properties": {"title": {"type": "string"}, "description": {"type": "string"}},
             "required": ["title", "description"], "additionalProperties": False}
    return {"type": "object", "properties": {l: entry for l in langs}, "required": list(langs), "additionalProperties": False}


def claude_client(cfg: dict):
    import anthropic
    key = api_key(cfg, "claude")
    # without a saved key the library uses ANTHROPIC_API_KEY or an `ant auth login` sign-in
    return anthropic.Anthropic(api_key=key) if key else anthropic.Anthropic()


def claude_json(cfg: dict, prompt: str, langs: list[str]) -> dict:
    import anthropic
    model = (cfg.get("claude", {}).get("model") or CLAUDE_DEFAULT_MODEL).strip()
    request = dict(model=model, max_tokens=64000, messages=[{"role": "user", "content": prompt}],
                   output_config={"format": {"type": "json_schema", "schema": lang_schema(langs)}})
    try:
        client = claude_client(cfg)
        if model in CLAUDE_FALLBACK_MODELS:   # if the model declines, the API retries on a fallback model itself
            stream = client.beta.messages.stream(betas=["server-side-fallback-2026-07-01"], fallbacks="default", **request)
        else:
            stream = client.messages.stream(**request)
        with stream as s:
            msg = s.get_final_message()
    except (anthropic.AuthenticationError, anthropic.PermissionDeniedError):
        raise SystemExit(t("Claude odrzucił klucz. Uruchom ponownie „1 - Setup.bat” (krok 2).",
                           "Claude rejected the key. Run '1 - Setup.bat' again (step 2).")) from None
    except anthropic.NotFoundError:
        raise SystemExit(t("Claude: model „{0}” nie istnieje. Popraw [claude] model w data/config.toml.",
                           "Claude: model '{0}' does not exist. Fix [claude] model in data/config.toml.",
                           model)) from None
    except anthropic.RateLimitError:
        raise QuotaExhausted(t("Claude: limit zapytań", "Claude: rate limit")) from None
    except anthropic.BadRequestError as e:
        if "credit balance" in str(e).lower():
            raise QuotaExhausted(t("Claude: brak środków na koncie (Billing w konsoli Anthropic)",
                                   "Claude: no credits left (Billing in the Anthropic Console)")) from None
        raise RuntimeError(f"Claude: {e}") from None
    except (anthropic.APIStatusError, anthropic.APIConnectionError) as e:
        raise ModelUnavailable(f"Claude: {e.__class__.__name__}") from None
    except anthropic.AnthropicError as e:   # e.g. no key and no sign-in at all
        raise SystemExit(t("Claude: {0}. Dodaj klucz w „1 - Setup.bat” (krok 2).",
                           "Claude: {0}. Add a key in '1 - Setup.bat' (step 2).",
                           e)) from None
    if msg.stop_reason == "refusal":
        raise ModelUnavailable(t("Claude odmówił tłumaczenia", "Claude declined the translation"))
    if msg.stop_reason == "max_tokens":
        raise ModelUnavailable(t("odpowiedź za długa", "answer too long"))
    return parse_json_reply("".join(b.text for b in msg.content if b.type == "text"))


# ---------------------------------------------------------------- DeepL

DEEPL_TARGET = {"en": "EN-US", "en-us": "EN-US", "en-gb": "EN-GB", "pt": "PT-BR", "pt-br": "PT-BR", "pt-pt": "PT-PT",
                "zh": "ZH-HANS", "zh-hans": "ZH-HANS", "zh-hant": "ZH-HANT", "no": "NB", "nb": "NB"}
PROTECT = r"https?://\S+|www\.\S+|[\w.+-]+@[\w-]+\.[\w.]+|(?<!\w)@[\w.]+|(?<!\w)#\w+|\b\d{1,2}:\d{2}(?::\d{2})?\b"
_deepl_targets: set[str] | None = None


def deepl_code(lang: str) -> str:
    return DEEPL_TARGET.get(lang.lower()) or lang.split("-")[0].upper()


def deepl_url(key: str) -> str:
    return "https://api-free.deepl.com/v2" if key.endswith(":fx") else "https://api.deepl.com/v2"


def protect(text: str, names: list[str]) -> str:
    """Escapes the text for DeepL's XML mode and wraps what must stay unchanged in <x>…</x> (ignored by DeepL)."""
    esc = html.escape(text, quote=False)
    terms = sorted((html.escape(n, quote=False) for n in names if n.strip()), key=len, reverse=True)
    pattern = "|".join([re.escape(n) for n in terms] + [PROTECT])
    return re.sub(pattern, lambda m: f"<x>{m.group(0)}</x>", esc)


def unprotect(text: str) -> str:
    return html.unescape(text.replace("<x>", "").replace("</x>", ""))


def deepl_request(key: str, path: str, body: dict | None) -> dict:
    headers = {"Authorization": f"DeepL-Auth-Key {key}"}
    for attempt in range(5):
        try:
            return http_json(deepl_url(key) + path, body, headers, timeout=120)
        except urllib.error.HTTPError as e:
            if e.code == 403:
                raise SystemExit(t("DeepL odrzucił klucz. Uruchom ponownie „1 - Setup.bat” (krok 2).",
                                   "DeepL rejected the key. Run '1 - Setup.bat' again (step 2).")) from None
            if e.code == 456:
                raise QuotaExhausted(t("DeepL: miesięczny limit znaków wykorzystany", "DeepL: monthly character limit used up")) from None
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(10 * (attempt + 1))
                continue
            raise RuntimeError(f"DeepL HTTP {e.code}: {e.read().decode('utf-8', errors='replace')[:300]}") from None
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            log.warning(t("DeepL: błąd sieci (%s), ponawiam", "DeepL: network error (%s), retrying"), e)
            time.sleep(15 * (attempt + 1))
    raise ModelUnavailable(t("DeepL nie odpowiada", "DeepL does not respond"))


def deepl_translate(cfg: dict, title: str, desc: str, langs: list[str]) -> dict:
    global _deepl_targets
    key = need_key(cfg, "deepl")
    if _deepl_targets is None:
        _deepl_targets = {x["language"].upper() for x in deepl_request(key, "/languages?type=target", None)}
    names = cfg.get("translation", {}).get("do_not_translate", [])
    texts = [protect(title, names)] + ([protect(desc, names)] if desc.strip() else [])
    src = cfg["source_language"].split("-")[0].upper()
    out, unsupported = {}, []
    for lang in langs:
        code = deepl_code(lang)
        if code not in _deepl_targets:
            unsupported.append(lang)
            continue
        r = deepl_request(key, "/translate", {"text": texts, "source_lang": src, "target_lang": code,
                                              "tag_handling": "xml", "ignore_tags": ["x"], "preserve_formatting": True})
        tr = [unprotect(x["text"]) for x in r.get("translations", [])]
        out[lang] = {"title": tr[0] if tr else "", "description": tr[1] if len(tr) > 1 else ""}
    if unsupported:
        log.warning(t("DeepL nie obsługuje: %s (pomijam)", "DeepL does not support: %s (skipped)"), ", ".join(unsupported))
    return out


# ---------------------------------------------------------------- key checks for the setup wizard

def check_key(cfg: dict, name: str, key: str) -> bool | None:
    """True = works, False = rejected, None = could not check (no internet, server not running)."""
    try:
        if name == "claude":
            import anthropic
            try:
                anthropic.Anthropic(api_key=key).models.list(limit=1)
                return True
            except (anthropic.AuthenticationError, anthropic.PermissionDeniedError):
                return False
            except anthropic.AnthropicError:
                return None
        if name == "deepl":
            http_json(deepl_url(key) + "/usage", None, {"Authorization": f"DeepL-Auth-Key {key}"}, timeout=20)
            return True
        http_json(base_url(cfg, name) + "/models", None, {"Authorization": f"Bearer {key}"} if key else {}, timeout=20)
        return True
    except urllib.error.HTTPError as e:
        return False if e.code in (400, 401, 403) else None
    except (urllib.error.URLError, TimeoutError, ConnectionError):
        return None
