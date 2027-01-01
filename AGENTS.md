# AGENTS.md: instructions for AI coding assistants

This file is for AI assistants (Claude Code, Cursor, Codex, GitHub Copilot, Gemini CLI…) helping a user set up, run or change Channel Translator. Humans: see [README.md](README.md) / [README.pl.md](README.pl.md).

Reply in the language the user writes in. Many users write Polish. Most users are **not technical**: give one step at a time, say exactly what to click, and avoid jargon.

## 1. Hard rules

1. **Never read, print, paste, upload or commit** anything in `data/` that holds access: `data/client_secret.json`, `data/token.json`, any `api_key` field of `data/config.toml`, or the value of `GEMINI_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `DEEPL_API_KEY`. To check that they exist, test for presence only:
   ```powershell
   Test-Path data\client_secret.json; Test-Path data\token.json
   [bool]([Environment]::GetEnvironmentVariable("GEMINI_API_KEY","User"))
   ```
2. **Never ask the user to paste a key into the chat.** The wizard (`1 - Setup.bat`, step 2) asks for it in its own hidden prompt. If the user pastes a key anyway, tell them to delete it at https://aistudio.google.com/apikey and create a new one.
3. **You do not sign in for the user** and do not click through Google Cloud Console, the consent screen or YouTube Studio for them. The user clicks; you explain and verify afterwards.
4. **Preview first.** Use `--dry-run` before any real run you start. Never use `--force` without `--video ID`. Run `Undo translations` only when the user asks for it, with `--dry-run` first; it asks the user to confirm, do not answer for them. Never delete or hand-edit `data/state.json`: it is how the script tells its own translations from manual ones. To send translations you wrote, use `--translations` (section 4), never the YouTube API directly.
5. **Never `git add -f`** anything ignored. Before a commit, run `git status` and make sure nothing from `data/`, no `*.wav`/`*.mp3` and no `client_secret*.json`/`token.json` is staged.
6. **Do not publish the OAuth app** or move it out of Testing mode, and do not suggest a shared OAuth client: each user needs their own Google project (own quota, nobody else gets channel access).
7. Dubbing clones a voice: only the user's own voice or one whose owner agreed. Do not automate clicks in YouTube Studio.

## 2. Guided setup

The normal path is the wizard: ask the user to **double-click `1 - Setup.bat`** and tell you where they are. It is interactive (it reads from the console), so do not try to run it yourself in a non-interactive shell. It installs Python if needed, then: language → Google Cloud → AI service and key (Gemini by default; OpenAI, Claude, DeepL or a local model; `b` skips it, see section 4) → channel settings → sign-in → optional language suggestions from viewer countries (default: no) → preview. It skips finished steps when run again.

Checks you can run yourself at any time (none of them prints a secret):

| What | Command | Expected |
|---|---|---|
| environment installed | `Test-Path app\.venv\Scripts\python.exe` | `True` |
| settings | `app\.venv\Scripts\python.exe -c "import tomllib;c=tomllib.load(open('data/config.toml','rb'));print(c['ui_language'],c['source_language'],c['target_languages'])"` | languages listed |
| Desktop OAuth client present | `app\.venv\Scripts\python.exe -c "import json;print('installed' in json.load(open('data/client_secret.json')))"` | `True` (`False` = wrong client type, needs "Desktop app") |
| AI service and key present | `app\.venv\Scripts\python.exe -c "import sys;sys.path.insert(0,'app');import common as c;cfg=c.load_config();p=cfg.get('ai',{}).get('provider','gemini');print(p, bool(c.api_key(cfg,p)))"` | provider and `True` (`False` is fine if the user chose to translate with you, section 4; `local` needs no key) |
| signed in | `Test-Path data\token.json` | `True` |
| preview works | `& ".\2 - Translate.bat" --dry-run --limit 1` | a file in `data\preview\` |
| translation overview | `& ".\3 - Report.bat" --no-open`, then open `data\report.html` | the report (holds titles: do not paste it anywhere) |
| last errors | `Get-Content data\logs\channel-translator.log -Tail 40` | read it, it holds no secrets; titles may be private |

Common failures:

| Symptom | Cause / fix |
|---|---|
| `Error 403: access_denied` | the account is not a test user (Google Auth Platform → Audience → Test users) |
| `redirect_uri_mismatch` / `invalid_client` | the client is "Web application"; create a "Desktop app" client, delete `data\client_secret.json`, rerun the wizard |
| "This Google account has no channel" | signed in to a personal account instead of the Brand Account; the wizard's step 4 lets them sign in again |
| "YouTube Data API v3 is not enabled" | APIs & Services → Library → YouTube Data API v3 → Enable, in the same project as the client |
| sign-in fails right after creating the client | a new client can take minutes to activate; wait and retry |
| `quotaExceeded` | daily YouTube quota; it resets at midnight Pacific Time |
| PowerShell or SmartScreen blocks the `.bat` | ZIP not unblocked: Properties → Unblock, or SmartScreen → More info → Run anyway |

Help with the channel settings (wizard step 3, or `data/config.toml` → `[translation] channel_context`): ask what the channel is about, who watches it and whether the user addresses viewers informally or formally. Keep it to 2-4 sentences. Put the user's name, brand and series names in `do_not_translate`. Keep `languages_per_request = 0` on the free Gemini tier.

## 3. Translating captions / Tłumaczenie napisów

A common request: "translate the captions of video X into en, de, es". Input: `data/captions/<VIDEO_ID>/<source_language>.srt`. Output: one file per language, `data/captions/<VIDEO_ID>/<lang>.srt`.

Rules (dubbing pairs source and translation cue by cue, so they are strict):

- **Same number of cues, same numbering, same timestamps**, character for character. Only the text lines change.
- A sentence may shift words between neighbouring cues of the same sentence, but every cue stays non-empty, and a sentence that ends in cue N still ends in cue N.
- At most 2 lines per cue, about 42 characters per line.
- Follow `do_not_translate`, `[translation.glossary]` and the tone and form of address in `channel_context` (all in `data/config.toml`).
- Numbers stay as digits (dubbing spells them out itself).
- UTF-8, blank line between cues, newline at the end.

Verify (replace `VIDEO_ID` and the source language):

```powershell
app\.venv\Scripts\python.exe -c "import sys;sys.path.insert(0,'app');import captions as cp;from pathlib import Path;d=Path('data/captions')/sys.argv[1];s=cp.read_srt(d/(sys.argv[2]+'.srt'));[print(f.name,len(x:=cp.read_srt(f)),'OK' if [(c['start'],c['end']) for c in x]==[(c['start'],c['end']) for c in s] else 'TIMING MISMATCH') for f in sorted(d.glob('*.srt'))]" VIDEO_ID pl
```

Every line must say `OK` with the same count as the source.

## 4. Translating titles and descriptions yourself (no Gemini) / Tłumaczenie tytułów i opisów bez Gemini

When the user has no Gemini key, or asks you to translate a video's title and description in the chat, you write the translations and the tool sends them. Do not call the YouTube API yourself and do not edit `data/state.json`: the tool keeps manual translations safe and records which ones are its own.

Ask the user for the video link (the ID is the 11 characters after `v=` or `/shorts/`). Then, with `VIDEO_ID` replaced:

1. Create the template (reads the current title and description from YouTube, sends nothing):
   ```powershell
   & ".\2 - Translate.bat" --video VIDEO_ID --translations data\translations\VIDEO_ID.json
   ```
   The file holds `source` (the original) and an empty `title`/`description` for every language that needs a translation. Languages with manual translations are not listed. For an ID starting with `-`, write `--video=-abc123`.
2. Fill in every language in that file. Rules:
   - Do not change `source`. If the original changed on YouTube meanwhile, the tool refuses the file: delete it and start again.
   - Title at most 100 characters. Description: translate all of it, keep links, @mentions, chapter timestamps (`00:00` lines) and line breaks exactly; translate topic hashtags into the hashtag people use in that language, keep brand and name hashtags.
   - Follow `do_not_translate`, `[translation.glossary]` and the tone and form of address from `channel_context` in `data/config.toml`.
   - Leave a language empty to skip it. You may add any YouTube language code that is not in the template, unless that language has a manual translation.
3. Show the user the translated titles, then send:
   ```powershell
   & ".\2 - Translate.bat" --video VIDEO_ID --translations data\translations\VIDEO_ID.json
   ```
   Add `--dry-run` first if the user wants a preview in `data\preview\`. Each send costs 50 of the 10,000 daily YouTube units. `--force` also overwrites manual translations: only when the user asks for it.

After a send, the translations count as the tool's own: when the user changes the original title, the next run (with Gemini or with a new template) refreshes them, unless someone edited them in Studio.

## 5. Project map

```
1 - Setup.bat, 2 - Translate.bat,
3 - Report.bat                     → app/run.ps1 <task>  (finds/installs Python, venv, runs the task)
mac-linux/*.command                → app/run.sh <task>   (macOS / Linux: the same tasks without dubbing and schedule)
advanced/*.bat                     → app/run.ps1 <task>  (language suggestions, undo, dubbing, schedule)
app/common.py        paths (everything under data/), settings, state, logging, messages t(pl, en, values) with app/locales/<language>.json
app/setup_wizard.py  the wizard; also renders data/config.toml (render_config) and app/config.example.toml
app/banner.py        the violet pixel-font banner (wizard; translate.py only in an interactive console), plain text if NO_COLOR or narrow
app/translate.py     titles + descriptions of videos, then playlists and the channel (full runs only): plan_video →
                     Gemini (1 request/item) or --translations file (videos) → localize() → videos/playlists/channels.update
app/providers.py     AI services besides Gemini: openai / local (OpenAI-compatible, urllib), claude (official
                     anthropic SDK, JSON schema), deepl (protects links, @, #, timestamps, names)
app/languages.py     target languages suggested from viewer countries (YouTube Analytics API); the dialog is
                     suggest_languages() in setup_wizard.py
app/undo.py          removes only the tool's own translations (hash check), languages also leave target_languages;
                     removed texts stay in state.json as pending
app/report.py        read-only report data/report.html (+ data/report.csv for Excel): per item and language auto/manual/stale/missing,
                     captions and dubbing from state.json (never captions.list: 50 units per video)
app/captions.py      SRT from a transcript, data/captions/videos.json, caption upload (captions.insert)
app/dub.py           dubbing (separate venv app/.venv-dub, Python 3.12, CUDA): Chatterbox + Whisper check
app/spoken_numbers.py, app/dub_names.py, app/upload_dub.py
data/                user data, git-ignored: config.toml, client_secret.json, token.json, state.json,
                     logs/, preview/, captions/, dubbing/, voice_sample.wav
```

`CHANNEL_TRANSLATOR_DATA` (environment variable) points the scripts at another data folder; use it for tests so you never touch the user's real `data/`.

Invariants when changing code:

- A translation counts as the script's own only while its hash matches `state.json` → `videos.<id>.auto.<lang>`. Breaking this makes the script overwrite manual translations.
- `build_update` must send the full editable `snippet` (title, description, tags, categoryId, defaultAudioLanguage, defaultLanguage): the YouTube API clears omitted fields.
- `build_playlist_update` sends the whole editable playlist snippet; `build_channel_update` sends only `part=localizations` (never brandingSettings), and the channel is skipped while it has no default language.
- Quota costs: `videos.update`, `playlists.update`, `channels.update` 50, `captions.insert` 400, `captions.list`/`captions.delete` 50, list calls 1.
- An AI service returns `{lang: {title, description}}` and raises `QuotaExhausted` (stop the run), `ModelUnavailable` (skip this item) or `SystemExit(text)` (the user must fix something). Never hard-code an OpenAI model name: the wizard lists the models the key can use.
- `languages.py` signs in separately, with a read-only scope, and never saves or revokes that sign-in (revoking would also kill `data/token.json`). Do not add its scope to `translate.SCOPES`: every user would have to sign in again and enable the Analytics API.
- Tests: `pip install -r tests/requirements.txt`, `python -m pytest tests` (fake YouTube and Gemini, temporary data folder, no network). Add a test for every behaviour change.
- Every user-facing message goes through `t("Polish", "English")`, with values as `t("… {0}", "… {0}", value)`, never inside an f-string: the English text is the key in `app/locales/*.json` (German, Spanish). Changed an English text? Change its key there too; a new text may stay untranslated (it is shown in English). `python tests/check_locales.py de` lists what is missing. Code, comments and file names are English.
- Console colours: success lines use `log_ok` (green), problems `log.warning` (yellow) / `log.error` (red); a `SystemExit("message")` from `run()` is shown in red. Colours appear only in an interactive console without `NO_COLOR`; the log file stays plain.
- A new task or launcher goes into both `run.ps1` + `.bat` and `run.sh` + `.command` (bash 3.2, LF line endings, `git update-index --chmod=+x`). Messages name the `.bat` files; `t()` turns them into `.command` on other systems.
- PowerShell 5.1 treats typographic quotes („ ” “) as string delimiters: never use them inside strings in `.ps1` files. `run.ps1` has no `param()` block on purpose (it would swallow `-v` as `-Verbose`).

Offline self-test (no keys, no network):

```powershell
$env:CHANNEL_TRANSLATOR_DATA = "$env:TEMP\channel-translator-test"; app\.venv\Scripts\python.exe -c "import sys;sys.path.insert(0,'app');import translate as tr;v={'id':'x','snippet':{'title':'T','description':'D','defaultLanguage':'pl'},'localizations':{}};print(tr.plan_video(v,['en','de'],'pl',{},False))"
```

## 6. Other systems

On macOS and Linux use the files in `mac-linux/` (`1 - Setup.command`, `2 - Translate.command`, `3 - Report.command`, `Suggest languages.command`); they call `app/run.sh <task>`, the counterpart of `run.ps1`, and take the same options, e.g. `"./mac-linux/2 - Translate.command" --dry-run --limit 1`. macOS Gatekeeper blocks a downloaded file the first time: System Settings → Privacy & Security → Open Anyway (the user clicks), or `bash "mac-linux/1 - Setup.command"` in Terminal. Keys are stored in `data/config.toml` (files are created readable only by the user). No automatic Python install, no dubbing, no schedule (cron can call `app/run.sh translate`). In the checks above replace `app\.venv\Scripts\python.exe` with `app/.venv/bin/python`.
