<div align="center">

<img src="docs/img/hero-en.svg" alt="Channel Translator: your channel in a dozen languages" width="100%">

[![Release](https://img.shields.io/github/v/release/wiktor-matyaszek/channel-translator?color=7c3aed&label=release)](https://github.com/wiktor-matyaszek/channel-translator/releases/latest)
[![Tests](https://github.com/wiktor-matyaszek/channel-translator/actions/workflows/tests.yml/badge.svg)](https://github.com/wiktor-matyaszek/channel-translator/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/github/license/wiktor-matyaszek/channel-translator?color=7c3aed)](LICENSE)
![Windows 10 | 11](https://img.shields.io/badge/Windows-10%20%7C%2011-7c3aed)
[![macOS | Linux](https://img.shields.io/badge/macOS%20%7C%20Linux-beta-7c3aed)](mac-linux/README.md)
![Cost: $0](https://img.shields.io/badge/cost-%240-7c3aed)

<a href="https://github.com/wiktor-matyaszek/channel-translator/archive/refs/heads/main.zip"><img src="docs/img/download-en.svg" alt="Download ZIP" height="56"></a>

🇵🇱 [Wersja polska](README.pl.md) · [Website](https://wiktor-matyaszek.github.io/channel-translator/)

</div>

A free tool that translates your YouTube channel into other languages: **titles and descriptions**, **captions** and (optionally) **dubbing in your own voice**. It runs on your own computer (Windows, or [macOS and Linux](#macos-and-linux)) with your own free Google keys.

Upload a video, double-click `2 - Translate.bat`, and a minute later the video has its title and description in a dozen languages. Change the title and the next run refreshes the translations.

![One video in Polish, translated into 12 languages: English, Spanish, Portuguese, French, German, Italian, Russian, Ukrainian, Indonesian, Czech, Slovak, Lithuanian](docs/img/languages.svg)

**Before: 1 language**

![YouTube Studio, Languages tab before Channel Translator: one language](docs/img/before.png)

**After: 13 languages**

![YouTube Studio, Languages tab after Channel Translator: titles and descriptions in 13 languages, captions and dubbing in most of them](docs/img/after.png)

<sub>YouTube Studio → Languages (empty space between the columns trimmed). Dubbing (the Audio column) comes from the optional advanced module.</sub>

**Cost: $0.** YouTube Data API (free 10,000 units per day) and the Gemini API (free tier). OpenAI, Claude, DeepL or a local model can translate instead ([AI services](#ai-services)).

## Quick start

1. **Download**: the **Download ZIP** button at the top of this page (or **Code → Download ZIP**).
2. **Unzip** it to a permanent place, e.g. `Documents\ChannelTranslator`. Before unzipping, right-click the ZIP → **Properties** → tick **Unblock** → OK, so Windows does not ask about every file.
3. **Double-click `1 - Setup.bat`.** The wizard asks for your language (English, Polish, German or Spanish), then walks you through:

<p align="center"><img src="docs/img/wizard-en.svg" alt="The setup wizard starting in a Windows console: violet banner, language choice, then step 1 of 5" width="100%"></p>

| Step | What happens | Time |
|---|---|---|
| 1. YouTube access | opens the right Google Cloud pages and tells you what to click; finds the downloaded client file in your Downloads folder by itself | ~10 min |
| 2. AI service | Gemini by default (free): opens AI Studio, you paste the key, the wizard checks it. Or OpenAI, Claude, DeepL, a local model; `b` skips it if you prefer to translate with an AI assistant | 1 min |
| 3. Channel settings | 5 questions: language, target languages, what the channel is about, tone, names to keep | 2 min |
| 4. Sign in | you sign in in the browser, the wizard shows the channel name to confirm | 1 min |
| 5. Preview | translates the newest video without saving to YouTube; if it looks right, saves the rest | 2 min |

No Python? The wizard installs it. You can stop at any point: run it again and it skips what is already done.

> [!TIP]
> Windows SmartScreen ("Windows protected your PC")? Click **More info → Run anyway**. It is a plain script from this repository; you can read its code in the `app` folder.

### macOS and Linux

Use the files from the **`mac-linux`** folder instead of the `.bat` files: **`1 - Setup.command`**, then every day **`2 - Translate.command`**. On a Mac, double-click them; on Linux, run them in a terminal. Everything else in this guide works the same.

- The first time, macOS blocks files from the internet. How to allow them: [mac-linux/README.md](mac-linux/README.md).
- You need Python 3.11 or newer. If it is missing, the file tells you where to get it.
- Dubbing and the 3-hour schedule are Windows-only. Keys are kept in `data/config.toml`, readable only by your user account.

> [!NOTE]
> This part is new (beta). The launchers are tested automatically on real macOS and Ubuntu machines, but without a YouTube sign-in. Used it on your own computer? [Tell us how it went](https://github.com/wiktor-matyaszek/channel-translator/issues/3).

## Every day

Upload a video (ideally scheduled or unlisted, so translations are ready before it goes live) and double-click **`2 - Translate.bat`**. It finds every video that is missing translations and adds them, does the same for your playlists and the channel name and description, then uploads any captions that are waiting.

> [!NOTE]
> Every 7 days Google asks you to sign in again: the browser opens by itself, you pick the account and click **Continue**.

## AI services

Gemini translates by default, for free. You can pick another service in the wizard (`1 - Setup.bat`, step 2) or in `data\config.toml` (`[ai] provider`):

| Service | Cost | Good to know |
|---|---|---|
| **Gemini** (default) | free tier | one request per video, all languages at once |
| **OpenAI** | paid per use (API credits, separate from ChatGPT Plus) | the wizard lists the models your key can use; cheaper ones (mini, nano) are usually enough |
| **Claude** | paid per use (API credits, separate from Claude.ai) | default model `claude-opus-5-5`; a cheaper one can be set in `[claude] model`, e.g. `claude-haiku-5-5` |
| **DeepL** | DeepL API Free: monthly character limit | more literal; ignores the channel description and glossary, keeps hashtags unchanged; links, @mentions, chapter timestamps and names from `do_not_translate` are protected |
| **Local model** | free, runs on your computer | Ollama or LM Studio (any OpenAI-compatible server), needs a strong graphics card; quality depends on the model |

Paid services bill your own account; check their current prices before translating a large channel.

## Which languages to pick

Not sure? After sign-in the wizard can suggest languages based on the countries your viewers watch from (optional, about 2 minutes). Later, run it any time with **`advanced\Suggest languages.bat`**.

- It asks you to enable one more free Google API (YouTube Analytics) and to sign in once more, **read-only**. That sign-in is not saved to disk.
- You see a list with estimated shares and decide what to add. Nothing is added without your OK.
- YouTube reports countries, not languages, so treat it as a hint: some viewers abroad may speak your language already.

## Report

Double-click **`3 - Report.bat`** to see your whole channel at a glance: every video, playlist and the channel itself, language by language. It shows which translations the tool wrote, which you typed by hand, which will be refreshed because the original changed, and where captions and dubbing are uploaded. The tool opens `data\report.html` in your browser, changes nothing on YouTube and uses a few quota units. Keep both reports private because they contain your titles.

For a spreadsheet, open `data\report.csv` in Excel. It has a row for each video, playlist and the channel, with one title and description status per target language (`auto`, `manual`, `stale`, `missing` or `other`). The CSV uses UTF-8 with a BOM for Polish letters. On Windows the columns are separated the way your regional settings expect (a comma or a semicolon), so a double-click opens it correctly. Titles and IDs that could be read as formulas get a leading apostrophe. Close the file in Excel before you run the report again, otherwise it cannot be refreshed.

![Translation report: progress cards and a table of videos by language (sample data)](docs/img/report-en.png)

<sub>Example with sample data.</sub>

## What it does

| Module | What it does | Needs |
|---|---|---|
| **Titles and descriptions** | Adds translations to the "Translations" field of every video, including scheduled and unlisted ones. Keeps links, hashtags, @mentions and chapter timestamps intact. | the setup wizard |
| **Playlists and channel** | The same for the titles and descriptions of your playlists and for the channel name and description (a personal or brand name stays as it is). Turn off with `playlists = false` / `channel = false` in `data\config.toml`. | the channel's original language set in Studio (for the channel) |
| **Captions** | Uploads ready `.srt` files as caption tracks. | the same + SRT files |
| **Dubbing** (advanced) | Turns translated captions into speech in your voice, checks every sentence, fits it to the video timing and mixes it with the music. | NVIDIA GPU, `advanced` folder |

Built-in safety rules:

- Translations you typed by hand are never touched.
- The script refreshes its own translation only when the original changed and nobody edited the translation in Studio.
- Tags, category and all other metadata stay untouched.
- When the free limit runs out, it stops and continues on the next run.
- You can take it back: **`advanced\Undo translations.bat`** removes what the tool added, for the languages you pick. Translations you typed or edited yourself stay. It costs 50 units per video, like saving.

## Your keys stay with you

This repository **contains no keys**. Every user creates their own Google project and their own AI key. Why not a shared sign-in: everyone would share one daily YouTube limit, and the tool's author would get access to your channel. The tool talks only to Google and the AI service you choose; there is no middle server.

Everything that grants access to your account lands in one folder: **`data`**. Git ignores it as a whole.

> [!WARNING]
> Never send anyone the `data` folder or its files.

| What | What it grants | If it leaks |
|---|---|---|
| `data\client_secret.json` | identifies your Google app | delete the client in Google Cloud → Clients and run `1 - Setup.bat` again |
| `data\token.json` | **management of your channel** | right away: https://myaccount.google.com/permissions → remove the app's access, then delete the file |
| Gemini key (`GEMINI_API_KEY` Windows variable; macOS and Linux: `data/config.toml`) | use of your Gemini quota | delete it at https://aistudio.google.com/apikey and run `1 - Setup.bat` again |
| OpenAI / Claude / DeepL key (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `DEEPL_API_KEY`) | **spending your paid credits** | delete it in that service's dashboard and run `1 - Setup.bat` again |

## Requirements

- Windows 10 or 11, or macOS / Linux (beta, [see above](#macos-and-linux)).
- A Google account with a YouTube channel.
- Python 3.11+ (on Windows the wizard installs it if missing).
- For dubbing: Windows and an NVIDIA GPU with CUDA (tested on an RTX 3060 12 GB; smaller cards not tested).

## Help from an AI assistant

Using Claude Code, Cursor, Codex or Copilot? Open this folder in your tool and say: **"Help me set up Channel Translator following AGENTS.md"**. The assistant explains every step, checks what is already done and helps with errors. Never paste keys to it: the wizard asks for them in its own window.

**No Gemini key?** Type `b` at step 2 of the wizard and translate with the assistant instead: paste a video link and say **"Translate this video following AGENTS.md"**. It writes the translated titles and descriptions, shows them to you and sends them through the tool (`2 - Translate.bat --translations`, [AGENTS.md section 4](AGENTS.md#4-translating-titles-and-descriptions-yourself-no-gemini--tłumaczenie-tytułów-i-opisów-bez-gemini)), so manual translations stay safe. Each video is a separate request in the chat instead of one click for the whole channel.

## Captions

Files: `data\captions\<video ID>\<language>.srt` (the ID is the 11 characters after `v=` or `/shorts/`). After the titles, `2 - Translate.bat` uploads missing tracks. One track costs 400 quota units, so about 24 go up per day; the next run sends the rest. A changed `.srt` replaces the old track; a language with manual captions in Studio is left alone. Source-language captions are not uploaded by default (YouTube makes automatic ones).

Where captions come from:

1. **Source** (e.g. `en.srt`): an export from your editor, captions downloaded from YouTube Studio, or a word-level transcript:
   ```powershell
   app\.venv\Scripts\python.exe app\captions.py --from-transcript C:\path\transcript.json --video VIDEO_ID
   ```
2. **Translations** (`de.srt`, `es.srt`…): translate the source file keeping **the same number of cues and the same timings**. The easiest way is an AI assistant; a ready task description is in [AGENTS.md](AGENTS.md#3-translating-captions--tłumaczenie-napisów).

Formats: the [examples](examples) folder.

## Dubbing (advanced)

For each video you get `data\dubbing\Short-<title>\en.mp3`, `es.mp3`, `fr.mp3`, `it.mp3`, `pt.mp3`, `ru.mp3`, `de.mp3`: your voice in another language, fitted to the video timing and mixed with the music.

> [!IMPORTANT]
> **Use only your own voice or the voice of someone who agreed to it.** Also check YouTube's current rules on altered or synthetic content.

Everything is in the `advanced` folder:

<details>
<summary>Step by step (6 steps)</summary>

1. **`Install dubbing.bat`**: installs Python 3.12, ffmpeg and the models (once, about 10 GB).
2. Record 10-20 s of your voice (no music, no reverb) and save it as `data\voice_sample.wav`.
3. Prepare source and translated captions (section above).
4. **`Video list for dubbing.bat`**: creates `data\captions\videos.json` with titles and durations. Optionally add `"project"` to each video: a folder with `renders\*_sfx.wav` (music and effects without voice). Without it the file holds only the voice, and since YouTube plays just the uploaded track for a dub, the video loses its music.
5. **`Generate dubbing.bat`**: creates missing files (finished ones are skipped). Per-sentence quality report: `data\dubbing\_work\<ID>\<language>_report.json`.
6. **`Upload dubbing.bat`**: opens the video's **Languages** page in Studio and copies the mp3 path to the clipboard. In the language row: **Add** in the dubbing column → **Ctrl+V** → **Enter** → **Publish**. In the script window: **Enter** = uploaded, **s** = skip file, **f** = skip video, **q** = quit. It never clicks anything for you, so it stays within YouTube's terms.

</details>


Run every 3 hours: `advanced\Auto-translate every 3h - ON.bat` (turn off: `... - OFF.bat`). In testing mode you have to sign in again once a week; until then it waits.

## Limits

| Service | Free limit | What it means |
|---|---|---|
| YouTube Data API | 10,000 units per day; saving a video's titles and descriptions = 50, a caption track = 400 | about 200 videos or about 24 caption tracks per day |
| Gemini API | changes over time; as of November 2026: Flash about 20 requests per day, Flash-Lite about 500. Current values in AI Studio | one request per video, all languages at once |

The YouTube limit resets at midnight Pacific Time. A large channel needs a few days for the first pass.

## Troubleshooting

<details>
<summary>Common problems and fixes</summary>

| Symptom | Fix |
|---|---|
| `Error 403: access_denied` at sign-in | the account is not a test user: `1 - Setup.bat`, step 1.4 |
| "Google hasn't verified this app" | normal, it is your own app: **Advanced → Go to Channel Translator** |
| "This Google account has no channel" | run `1 - Setup.bat` and pick the account (or channel) with your videos when signing in |
| "YouTube Data API v3 is not enabled" | `1 - Setup.bat`, step 1.2 |
| "The Gemini key is invalid" / "… rejected the key" | `1 - Setup.bat`, step 2 asks for a new key |
| "Cannot reach the local model" | start Ollama or LM Studio with the model loaded, then run again |
| "no credits" / "limit" from OpenAI, Claude or DeepL | add credits in that service's Billing, or wait for the monthly limit to reset |
| "Daily … limit used up" | normal with a backlog; the rest goes on later runs |
| "the video's default language is en, not pl" | the video has a different language set in Studio; skipped on purpose |
| anything else | details are in `data\logs\channel-translator.log`; show it to an AI assistant or open an Issue, **removing titles if they are private** |

</details>


## Settings by hand

<details>
<summary>Config file, language codes, commands for advanced users</summary>

The wizard saves settings in `data\config.toml`. Edit it in Notepad or run `1 - Setup.bat` again (step 3 asks whether to change them). Template with a note on every field: [app/config.example.toml](app/config.example.toml).

Language codes are YouTube codes, e.g. `en`, `de`, `es`, `fr`, `it`, `pt`, `pt-PT`, `uk`, `cs`, `sk`, `lt`, `ru`, `id`, `nl`, `sv`, `ja`, `ko`, `zh-CN`, `zh-TW`, `ar`, `hi`, `tr`, `ro`, `hu`.

Commands for advanced users (in the project folder):

| Command | What it does |
|---|---|
| `"2 - Translate.bat" --dry-run --limit 2` | preview two videos into `data\preview`, nothing goes to YouTube |
| `"2 - Translate.bat" --video ID` | one video only (an ID starting with `-`: `--video=-abc123`) |
| `"2 - Translate.bat" --video ID --force` | redo one video, including existing languages (overwrites manual ones!) |
| `"2 - Translate.bat" --verbose` | detailed log |

</details>


## Folder layout

<details>
<summary>What each file and folder is</summary>

| Path | What it is |
|---|---|
| `1 - Setup.bat` | setup wizard |
| `2 - Translate.bat` | everyday translation |
| `3 - Report.bat` | report of your channel's translations (`data\report.html`, `data\report.csv`) |
| `advanced\` | language suggestions, undo, dubbing and scheduled runs |
| `mac-linux\` | the same launchers for macOS and Linux |
| `app\` | program code (Python) |
| `data\` | **your** settings, keys, captions, dubbing; created by the setup, never goes to git |
| `examples\` | sample file formats |
| `tests\` | automated tests (fake YouTube and AI services, no keys needed) |
| `AGENTS.md` | instructions for AI assistants |

</details>


Updating: download the new ZIP and unzip it into the same place, overwriting files. The `data` folder stays untouched.

## Contributing

Bug reports, ideas and pull requests are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md). Small tasks for a first contribution are labelled [good first issue](https://github.com/wiktor-matyaszek/channel-translator/labels/good%20first%20issue). The tests run without any Google keys: `pip install -r tests/requirements.txt`, then `python -m pytest tests`.

## License

MIT, see [LICENSE](LICENSE). Not affiliated with Google or YouTube. By using the YouTube Data API you agree to the [YouTube API Services Terms of Service](https://developers.google.com/youtube/terms/api-services-terms-of-service).
