"""Captions on YouTube: source-language SRT from a word-level transcript, and upload of translated tracks.

Caption files live in data/captions/<video ID>/<language>.srt. Uploads go in batches, because one track
costs 400 units of the daily YouTube API quota (about 24 tracks per day).

  python captions.py --from-transcript <transcript.json> --video ID   # creates data/captions/ID/<source>.srt
  python captions.py --video-list                                     # creates/refreshes data/captions/videos.json (for dubbing)
  python captions.py                                                  # uploads missing tracks
  python captions.py --dry-run                                        # shows what would be uploaded

transcript.json: {"words": [{"text": "Word", "start": 0.12, "end": 0.48}, ...]} ("word" instead of "text" also works).
"""

import argparse
import json
import re
from pathlib import Path

import translate as tr
from common import (CAPTION_ORDER, CAPTIONS_DIR, VIDEO_LIST, load_config, load_state, log, log_ok, save_state,
                    setup_console, setup_logging, t)

INSERT_COST = 400   # captions.insert
LIST_COST = 50      # captions.list / captions.delete
LINE_MAX = 42       # characters per caption line
CUE_MAX = 84        # two lines
CUE_MAX_SEC = 6.0


# ---------------------------------------------------------------- SRT

def fmt_time(sec: float) -> str:
    ms = max(0, round(sec * 1000))
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


def wrap(text: str) -> str:
    """Splits a caption into two lines at the space nearest the middle if it is too long for one."""
    text = " ".join(text.split())
    if len(text) <= LINE_MAX:
        return text
    spaces = [i for i, ch in enumerate(text) if ch == " "]
    if not spaces:
        return text
    cut = min(spaces, key=lambda i: abs(i - len(text) / 2))
    return text[:cut] + "\n" + text[cut + 1:]


def cues_from_words(words: list[dict]) -> list[dict]:
    """Groups transcript words into captions: end of sentence, pause in speech or length limit."""
    cues, cur = [], []

    def flush():
        if cur:
            cues.append({"start": cur[0]["start"], "end": cur[-1]["end"],
                         "text": " ".join(w["text"].strip() for w in cur)})
            cur.clear()

    for w in words:
        if cur:
            text_len = len(" ".join(x["text"].strip() for x in cur + [w]))
            if text_len > CUE_MAX or w["end"] - cur[0]["start"] > CUE_MAX_SEC or w["start"] - cur[-1]["end"] > 0.8:
                flush()
        cur.append(w)
        sentence_end = re.search(r"[.?!…]$", w["text"].strip())
        if sentence_end and len(" ".join(x["text"].strip() for x in cur)) >= 20:
            flush()
    flush()
    # at least 1 s per caption, never overlapping the next one
    for a, b in zip(cues, cues[1:] + [None]):
        a["end"] = max(a["end"], a["start"] + 1.0)
        if b:
            a["end"] = min(a["end"], b["start"])
    return cues


def write_srt(path: Path, cues: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    blocks = [f"{i}\n{fmt_time(c['start'])} --> {fmt_time(c['end'])}\n{wrap(c['text'])}" for i, c in enumerate(cues, 1)]
    path.write_text("\n\n".join(blocks) + "\n", encoding="utf-8")


def read_srt(path: Path) -> list[dict]:
    def to_sec(ts: str) -> float:
        return sum(float(x) * k for x, k in zip(ts.strip().replace(",", ".").split(":"), (3600, 60, 1)))

    cues = []
    text = path.read_text(encoding="utf-8-sig").replace("\r\n", "\n").strip()
    for block in re.split(r"\n\s*\n", text):
        lines = block.splitlines()
        a, b = lines[1].split(" --> ")
        cues.append({"start": to_sec(a), "end": to_sec(b), "text": " ".join(lines[2:]).strip()})
    return cues


def from_transcript(transcript: Path, video_id: str) -> Path:
    data = json.loads(transcript.read_text(encoding="utf-8"))
    words = [{"text": w.get("text", w.get("word", "")), "start": w["start"], "end": w["end"]} for w in data["words"]]
    out = CAPTIONS_DIR / video_id / f"{load_config()['source_language']}.srt"
    write_srt(out, cues_from_words(words))
    return out


# ---------------------------------------------------------------- video list for dubbing

def parse_duration(iso: str) -> int:
    """ISO 8601 duration from YouTube (e.g. PT5M31S) in seconds."""
    d, h, mi, s = (int(x or 0) for x in re.fullmatch(
        r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso).groups())
    return d * 86400 + h * 3600 + mi * 60 + s


def build_video_list() -> int:
    """data/captions/videos.json: title and duration of every video in data/captions/ (taken from YouTube).

    The optional "project" field (a folder with renders/*_sfx.wav and *_voice.wav) is yours to fill in; kept as is."""
    videos = json.loads(VIDEO_LIST.read_text(encoding="utf-8")) if VIDEO_LIST.exists() else {}
    ids = [p.name for p in CAPTIONS_DIR.iterdir() if p.is_dir() and any(p.glob("*.srt"))]
    if not ids:
        log.info(t("Brak folderów data/captions/<ID filmu>/ z plikami .srt.", "No data/captions/<video ID>/ folders with .srt files."))
        return 0
    yt = tr.youtube_client()
    found = {}
    for i in range(0, len(ids), 50):  # 1 quota unit per 50 videos
        r = yt.videos().list(part="snippet,contentDetails", id=",".join(ids[i:i + 50]), maxResults=50).execute()
        found.update({v["id"]: v for v in r.get("items", [])})
    for vid in ids:
        if vid not in found:
            log.warning(t("%s: nie ma takiego filmu na YouTube (nazwa folderu = ID filmu), pomijam",
                          "%s: no such video on YouTube (the folder name must be the video ID), skipping"), vid)
            continue
        v = found[vid]
        entry = videos.get(vid, {})
        entry.update(title=v["snippet"]["title"], duration=parse_duration(v["contentDetails"]["duration"]))
        videos[vid] = entry
    # newest first: dubbing folder names number repeated titles from the oldest
    newest_first = sorted(found, key=lambda x: found[x]["snippet"]["publishedAt"], reverse=True)
    ordered = {v: videos[v] for v in newest_first if v in videos}
    ordered.update({v: e for v, e in videos.items() if v not in ordered})
    VIDEO_LIST.write_text(json.dumps(ordered, ensure_ascii=False, indent=1), encoding="utf-8")
    log.info(t("Zapisano %s (%s filmów)", "Saved %s (%s videos)"), VIDEO_LIST, len(ordered))
    return 0


# ---------------------------------------------------------------- upload

def upload(args) -> int:
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload

    cfg = load_config()
    state = load_state()
    quota = tr.Quota(state, cfg.get("youtube", {}).get("daily_quota_budget", 10000))
    sent = state.setdefault("captions", {})            # {video: {language: hash of the uploaded file}}
    meta = state.setdefault("captions_meta", {})       # {video: {"manual": [...], "ids": {language: track id}}}
    order = json.loads(CAPTION_ORDER.read_text(encoding="utf-8")) if CAPTION_ORDER.exists() else []
    captions_cfg = cfg.get("captions", {})
    langs = captions_cfg.get("language_order") or cfg["target_languages"]

    todo = []
    for folder in (p for p in CAPTIONS_DIR.iterdir() if p.is_dir()):
        for srt in folder.glob("*.srt"):
            lang = srt.stem
            if lang == cfg["source_language"] and not captions_cfg.get("upload_source", False):
                continue
            digest = tr.text_hash(srt.read_text(encoding="utf-8"))
            if sent.get(folder.name, {}).get(lang) != digest:
                todo.append((folder.name, lang, srt, digest))
    # language first (en to every video, then the next one), within a language the video order
    rank = lambda xs, x: xs.index(x) if x in xs else len(xs)
    todo.sort(key=lambda x: (rank(langs, x[1]), rank(order, x[0]), x[0]))
    if not todo:
        return 0
    log.info(t("Napisy do wysłania: %s ścieżek (%s filmów)", "Captions to upload: %s tracks (%s videos)"),
             len(todo), len({x[0] for x in todo}))
    if args.dry_run:
        for vid, lang, _, _ in todo[:30]:
            log.info("   %s %s", vid, lang)
        return 0

    yt = tr.youtube_client()
    done = skipped = 0
    for vid, lang, srt, digest in todo:
        info = meta.get(vid)
        if info is None:  # once per video: which languages have manual captions and which are ours
            if not quota.can(LIST_COST + INSERT_COST):
                break
            try:
                items = yt.captions().list(part="snippet", videoId=vid).execute().get("items", [])
            except HttpError as e:
                if tr.is_quota_error(e):
                    quota.exhaust()
                    break
                log.error(t("%s: nie mogę pobrać listy napisów: %s", "%s: cannot read the caption list: %s"),
                          vid, tr.explain_api_error(e) or getattr(e, "reason", e))
                continue
            quota.spend(LIST_COST)
            ours = sent.get(vid, {})
            tracks = {c["snippet"]["language"]: c["id"] for c in items if c["snippet"]["trackKind"] != "asr"}
            info = meta[vid] = {"manual": sorted(l for l in tracks if l not in ours),
                                "ids": {l: i for l, i in tracks.items() if l in ours}}
            save_state(state)
        if lang in info["manual"]:
            log.info(t("   %s %s: film ma już ręczne napisy w tym języku, pomijam",
                       "   %s %s: the video already has manual captions in this language, skipping"), vid, lang)
            sent.setdefault(vid, {})[lang] = digest
            skipped += 1
            continue
        replace = info["ids"].get(lang)
        if not quota.can(INSERT_COST + (LIST_COST if replace else 0)):
            break
        try:
            if replace:  # changed file: delete our previous version
                yt.captions().delete(id=replace).execute()
                quota.spend(LIST_COST)
            resp = yt.captions().insert(
                part="snippet",
                body={"snippet": {"videoId": vid, "language": lang, "name": "", "isDraft": False}},
                media_body=MediaFileUpload(str(srt), mimetype="application/octet-stream", resumable=False),
            ).execute()
            quota.spend(INSERT_COST)
        except HttpError as e:
            if tr.is_quota_error(e):
                log.warning(t("Dzienny limit YouTube API wyczerpany, reszta jutro.", "Daily YouTube API limit used up, the rest tomorrow."))
                quota.exhaust()
                break
            log.error(t("   %s %s: wysyłka nieudana: %s", "   %s %s: upload failed: %s"),
                      vid, lang, tr.explain_api_error(e) or getattr(e, "reason", e))
            continue
        info["ids"][lang] = resp.get("id")
        sent.setdefault(vid, {})[lang] = digest
        save_state(state)
        done += 1
        log_ok(t("   OK, napisy %s → %s", "   OK, captions %s → %s"), lang, vid)

    save_state(state)
    left = len(todo) - done - skipped
    (log.info if left else log_ok)(t("Napisy: wysłano %s, zostało %s%s. Limit YouTube dziś: %s/%s",
               "Captions: uploaded %s, left %s%s. YouTube quota today: %s/%s"), done, left,
             t(" (dokończy kolejne uruchomienie, jutro)", " (the next run finishes them, tomorrow)") if left else "",
             quota.used, quota.budget)
    return 0


def main() -> int:
    setup_console()
    p = argparse.ArgumentParser(description="Channel Translator: captions on YouTube")
    p.add_argument("--from-transcript", type=Path, help="word-level transcript.json of the final edited video")
    p.add_argument("--video", help="video ID (with --from-transcript)")
    p.add_argument("--video-list", action="store_true", help="create/refresh data/captions/videos.json (titles and durations)")
    p.add_argument("--dry-run", action="store_true", help="only show what would be uploaded")
    p.add_argument("-v", "--verbose", action="store_true")
    args = p.parse_args()
    setup_logging(args.verbose)
    if args.from_transcript:
        if not args.video:
            p.error("--from-transcript needs --video ID")
        log.info(t("Zapisano %s", "Saved %s"), from_transcript(args.from_transcript, args.video))
        return 0
    if not CAPTIONS_DIR.exists():
        log.debug("no data/captions folder, nothing to upload")
        return 0
    try:
        return build_video_list() if args.video_list else upload(args)
    except SystemExit as e:
        if isinstance(e.code, str):  # a message for the user: red in the console, also in the log file
            log.error(e.code)
            return 1
        raise
    except Exception as e:
        log.error(t("Nieoczekiwany błąd: %s. Szczegóły: data/logs/channel-translator.log",
                    "Unexpected error: %s. Details: data/logs/channel-translator.log"), e)
        log.debug("details", exc_info=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
