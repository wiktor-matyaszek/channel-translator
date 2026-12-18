# Contributing to Channel Translator

Thanks for helping. Channel Translator is used by creators who are **not programmers**, so every change is judged by one question: does it stay simple and safe for them?

🇵🇱 [Po polsku niżej](#po-polsku)

## Ways to help

- **Report a bug** or **suggest an idea**: [open an issue](https://github.com/wiktor-matyaszek/channel-translator/issues/new/choose). Never paste keys, tokens or files from the `data` folder.
- **Pick a task**: issues labelled [good first issue](https://github.com/wiktor-matyaszek/channel-translator/labels/good%20first%20issue) are small and described step by step. Comment on the issue before you start, so two people do not do the same work.
- **Improve the docs**: unclear sentence in the README or the wizard? A pull request with a better one is welcome.

## Set up for development

You need Python 3.11+ and git. No Google keys are needed for the tests.

```powershell
git clone https://github.com/wiktor-matyaszek/channel-translator.git
cd channel-translator
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r app\requirements.txt pytest
.venv\Scripts\python.exe -m pytest tests
```

(macOS / Linux: `.venv/bin/python` instead of `.venv\Scripts\python.exe`.)

The tests replace YouTube and Gemini with fakes (`tests/conftest.py`) and use a temporary data folder, so they never touch a real channel. To try the real tool against your own channel without risking your setup, point it at a separate folder: `$env:CHANNEL_TRANSLATOR_DATA = "C:\temp\ct-dev"`.

## Rules for changes

The full list is in [AGENTS.md, "Invariants"](AGENTS.md#5-project-map). The most important ones:

1. **Never commit anything from `data/`**, keys, tokens, `*.wav` or `*.mp3`. CI checks this, but check `git status` yourself too.
2. **Manual translations are sacred.** A translation counts as the tool's own only while its hash matches `state.json`. If your change touches `plan_video`, `localize` or the state, add a test that proves manual translations stay untouched.
3. **YouTube clears omitted fields.** Updates send the whole editable snippet (videos, playlists) or only `localizations` (channel).
4. **Every user-facing message** goes through `t("Polish", "English")`, values as `{0}` (see [Interface languages](#interface-languages)). Code, comments and file names are in English.
5. **Every behaviour change gets a test** in `tests/`.
6. **Keep it simple.** No new required setup step, no new paid service, no shared OAuth client: every user runs their own Google project.

## Interface languages

The program speaks Polish and English (in the code) and the languages in `app/locales/`: German and Spanish. Those two were translated with AI and **not yet checked by native speakers**: corrections are very welcome and need no programming, just edit the text on the right in `app/locales/de.json` or `es.json`.

A new language, e.g. French:

1. `python tests/check_locales.py fr > app/locales/fr.json` writes every English text with an empty translation.
2. Put the language's own name in `_name` and fill in the rest. Keep `{0}`, `%s` in the same order, file names like `2 - Translate.bat` and the letters to type (`s = skip`). An empty text is shown in English, so you can do a part first.
3. `python -m pytest tests` checks the file. The wizard then offers the language by itself.

## Pull requests

- One topic per pull request, as small as possible.
- Describe what changes for the user and how you tested it (the template asks).
- CI runs the tests on Windows and Ubuntu (Python 3.11 and 3.13) and macOS (3.13), checks the launchers on all three and scans for secrets. All checks must be green; the separate macOS run sometimes waits long for a machine, so it may finish later.
- Using an AI assistant is fine: [AGENTS.md](AGENTS.md) tells it the project's rules.

## Security

Found a way to leak keys or access someone's channel? Do not open a public issue: see [SECURITY.md](SECURITY.md).

---

## Po polsku

Dziękuję za pomoc. Z Channel Translator korzystają twórcy, którzy **nie są programistami**, więc każda zmiana musi zostać prosta i bezpieczna dla nich.

- **Błąd albo pomysł**: [zgłoś go](https://github.com/wiktor-matyaszek/channel-translator/issues/new/choose). Nigdy nie wklejaj kluczy, tokenów ani plików z folderu `data`.
- **Zadanie na start**: zgłoszenia z etykietą [good first issue](https://github.com/wiktor-matyaszek/channel-translator/labels/good%20first%20issue) są małe i opisane krok po kroku. Napisz komentarz, zanim zaczniesz.
- **Środowisko**: Python 3.11+, potem polecenia z sekcji „Set up for development” wyżej. Testy nie potrzebują kluczy Google: YouTube i Gemini są w nich udawane, a dane trafiają do folderu tymczasowego.
- **Zasady**: nic z `data/` w commitach; ręczne tłumaczenia są nietykalne (test na każdą zmianę logiki); komunikaty przez `t("polski", "English")`, a wartości jako `{0}`; kolejne języki programu to pliki w `app/locales/` (opis wyżej w „Interface languages”); kod i komentarze po angielsku; każda zmiana zachowania ma test; żadnego wspólnego klienta OAuth.
- **Pull request**: jeden temat, opis zmiany i sposobu sprawdzenia; wszystkie testy na GitHubie muszą być zielone.
