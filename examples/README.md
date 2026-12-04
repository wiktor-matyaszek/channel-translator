# Examples / Przykłady

These files show the formats the scripts use. Your real files live in `data/` (git-ignored).
Pliki pokazują formaty, których używają skrypty. Twoje prawdziwe pliki leżą w `data/` (ignorowanym przez git).

| File / Plik | What it is / Co to |
|---|---|
| `captions/<video ID>/pl.srt` | captions in the source language (`source_language`) / napisy w języku oryginału |
| `captions/<video ID>/en.srt` | translation: **same number of cues and same timings** as the source (dubbing pairs them 1:1) / tłumaczenie: **ta sama liczba napisów i te same czasy** co oryginał |
| `captions/videos.json` | dubbing list; `advanced/Video list for dubbing.bat` fills `title` and `duration` from YouTube, `project` (optional) is yours / lista do dubbingu; `project` (opcjonalny) wpisujesz sam |
| `transcript.json` | word-level transcript (e.g. Whisper with `word_timestamps`) for `captions.py --from-transcript` / transkrypt słowo po słowie |

Real locations / Prawdziwe miejsca: `data/captions/<video ID>/<language>.srt`, `data/captions/videos.json`, `data/voice_sample.wav`.

`project` = your edit folder with a `renders/` subfolder holding `*_sfx.wav` (music and effects without voice) and `*_voice.wav` (voice only). Without them the dub is voice only.
`project` = folder montażu z podfolderem `renders/`, w którym leżą `*_sfx.wav` (muzyka i efekty bez głosu) i `*_voice.wav` (sam głos). Bez nich dubbing ma tylko głos.

Replace `VIDEO_ID_1` with a real video ID (the 11 characters after `v=` or `/shorts/`).
`VIDEO_ID_1` zastąp prawdziwym ID filmu (11 znaków z linku po `v=` albo `/shorts/`).
