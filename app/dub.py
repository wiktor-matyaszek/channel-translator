"""Dubbing in your own voice: translated captions → speech (Chatterbox) → mix with the background track → file for Studio.

Runs in a separate environment with PyTorch + CUDA and chatterbox-tts (multilingual model):
  advanced/Generate dubbing.bat                 (all videos from data/captions/videos.json)
  python dub.py --video ID --languages en,de
Quality check as in Chatterbox-TTS-Extended: every sentence is checked with Whisper, the most faithful take wins.

Input: data/captions/<ID>/<source_language>.srt + data/captions/<ID>/<language>.srt (same cues, 1:1),
data/captions/videos.json (title, duration, optional "project": a folder with renders/*_sfx.wav and *_voice.wav)
and the voice sample data/voice_sample.wav (10-20 s, your own voice only).
Output: data/dubbing/Short-<title>/<language>.mp3 or data/dubbing/Long-<title>/<language>.mp3 (voice + background,
video length), to upload in Studio: Languages → Dubbing → Add. Work files: data/dubbing/_work/<ID>/.
Languages: en, es, fr, it, pt, ru, de (others are not supported by Chatterbox).
"""

import argparse
import difflib
import json
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

from common import (CAPTIONS_DIR, DUB_DIR, DUB_WORK, VIDEO_LIST, VOICE_SAMPLE, load_config, setup_console,
                    setup_logging, log, t)
from dub_names import folder_names
from spoken_numbers import speakable

SR = 24000                      # Chatterbox sample rate
MAX_SPEEDUP = 1.25              # faster speech sounds unnatural
SUPPORTED = {"en", "es", "fr", "it", "pt", "ru", "de"}


# ---------------------------------------------------------------- text and timing

def read_srt(path: Path) -> list[dict]:
    def sec(ts: str) -> float:
        return sum(float(x) * k for x, k in zip(ts.strip().replace(",", ".").split(":"), (3600, 60, 1)))

    cues = []
    text = path.read_text(encoding="utf-8-sig").replace("\r\n", "\n").strip()
    for block in re.split(r"\n\s*\n", text):
        lines = block.splitlines()
        a, b = lines[1].split(" --> ")
        cues.append({"start": sec(a), "end": sec(b), "text": " ".join(lines[2:]).strip()})
    return cues


def sentences(src: list[dict], tl: list[dict]) -> list[dict]:
    """Joins captions into sentences by the source punctuation (the translator may move words within a sentence)."""
    groups, cur = [], []
    for s, x in zip(src, tl):
        cur.append((s, x))
        if re.search(r"[.?!…]$", s["text"]):
            groups.append(cur)
            cur = []
    if cur:
        groups.append(cur)
    return [{"start": g[0][0]["start"], "end": g[-1][0]["end"], "text": " ".join(x["text"] for _, x in g)}
            for g in groups]


def similarity(a: str, b: str) -> float:
    wa = re.sub(r"[^\w\s]", " ", a.lower()).split()
    wb = re.sub(r"[^\w\s]", " ", b.lower()).split()
    return difflib.SequenceMatcher(None, wa, wb).ratio()


# ---------------------------------------------------------------- audio

def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-y", "-v", "error", *args], check=True)


def atempo(wav: np.ndarray, factor: float) -> np.ndarray:
    """Changes tempo without changing pitch (ffmpeg atempo)."""
    if abs(factor - 1) < 0.02:
        return wav
    with tempfile.TemporaryDirectory() as d:
        src, dst = Path(d) / "a.wav", Path(d) / "b.wav"
        sf.write(src, wav, SR)
        ffmpeg("-i", str(src), "-filter:a", f"atempo={factor:.4f}", str(dst))
        out, _ = sf.read(dst, dtype="float32")
    return out


def trim_silence(wav: np.ndarray, thr: float = 0.01) -> np.ndarray:
    idx = np.where(np.abs(wav) > thr)[0]
    if not len(idx):
        return wav
    pad = int(0.03 * SR)
    return wav[max(0, idx[0] - pad): idx[-1] + pad]


def rms(x: np.ndarray) -> float:
    x = x[np.abs(x) > 0.005]
    return float(np.sqrt(np.mean(x ** 2))) if len(x) else 0.0


def newest(folder: Path, pattern: str) -> Path | None:
    files = sorted(folder.glob(pattern), key=lambda p: p.stat().st_mtime)
    return files[-1] if files else None


# ---------------------------------------------------------------- generation

class Voice:
    """en: Chatterbox's native English voice + voice conversion to your voice (cloning straight from a
    non-English sample gave a strong accent). Other languages: the multilingual model clones from the sample."""

    def __init__(self, ref: Path, whisper_size: str):
        import torch
        from faster_whisper import WhisperModel
        self.torch = torch
        self.ref = str(ref)
        self.en = self.mtl = self.vc = None
        self.whisper = WhisperModel(whisper_size, device="cuda", compute_type="float16")

    def say(self, text: str, lang: str, seed: int, cfg: float, exaggeration: float) -> np.ndarray:
        self.torch.manual_seed(seed)
        cfg = max(cfg, 0.05)  # cfg_weight=0 crashes Chatterbox (wrong tensor size)
        if lang == "en":
            if self.en is None:
                from chatterbox.tts import ChatterboxTTS
                from chatterbox.vc import ChatterboxVC
                self.en = ChatterboxTTS.from_pretrained(device="cuda")
                self.vc = ChatterboxVC.from_pretrained("cuda")
            native = self.en.generate(text, cfg_weight=cfg, exaggeration=exaggeration)
            with tempfile.TemporaryDirectory() as d:
                src = Path(d) / "n.wav"
                sf.write(src, native.squeeze(0).cpu().numpy(), SR)
                wav = self.vc.generate(str(src), target_voice_path=self.ref)
        else:
            if self.mtl is None:
                from chatterbox.mtl_tts import ChatterboxMultilingualTTS
                self.mtl = ChatterboxMultilingualTTS.from_pretrained(device=self.torch.device("cuda"))
            wav = self.mtl.generate(text, language_id=lang, audio_prompt_path=self.ref,
                                    cfg_weight=cfg, exaggeration=exaggeration)
        return wav.squeeze(0).detach().cpu().numpy().astype("float32")

    def check(self, wav: np.ndarray, text: str, lang: str) -> float:
        segs, _ = self.whisper.transcribe(wav, language=lang, beam_size=1, vad_filter=False)
        return similarity(" ".join(s.text for s in segs), text)

    def best(self, text: str, lang: str, slot: float, args, ref: str | None = None) -> tuple[np.ndarray, float]:
        """Takes of a sentence until one passes Whisper; the most faithful wins, on a tie the one that fits the time better."""
        cands = []
        for i in range(args.takes + args.retries):
            wav = trim_silence(self.say(text, lang, seed=args.seed + i * 7919, cfg=args.cfg, exaggeration=args.exaggeration))
            score = self.check(wav, text, lang)
            if ref and ref != text:   # Whisper writes numbers sometimes as digits, sometimes as words
                score = max(score, self.check(wav, ref, lang))
            fit = max(len(wav) / SR / slot, 1.0) if slot > 0 else 1.0
            cands.append((round(score, 2), -fit, wav))
            if i + 1 >= args.takes and max(c[0] for c in cands) >= args.threshold:
                break
        score, _, wav = max(cands, key=lambda c: (c[0], c[1]))
        return wav, score


# ---------------------------------------------------------------- one video

def dub_video(vid: str, info: dict, folder: str, src_lang: str, langs: list[str], voice: Voice, args) -> None:
    # background (music + effects without voice) and the original voice (for loudness): both optional
    renders = Path(info["project"]) / "renders" if info.get("project") else None
    sfx = newest(renders, "*_sfx.wav") if renders and renders.is_dir() else None
    orig_voice = newest(renders, "*_voice.wav") if renders and renders.is_dir() else None
    if not sfx:
        log.info(t("   brak ścieżki tła *_sfx.wav: plik będzie zawierał sam głos (bez muzyki i efektów)",
                   "   no *_sfx.wav background track: the file will hold the voice only (no music or effects)"))
    src = read_srt(CAPTIONS_DIR / vid / f"{src_lang}.srt")
    total = sf.info(sfx).duration if sfx else src[-1]["end"] + 1
    total = max(total, info["duration"])  # the published video can be longer than the render
    out_dir = DUB_DIR / folder
    work = DUB_WORK / vid
    out_dir.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)
    if orig_voice:
        ov = sf.read(orig_voice, dtype="float32")[0]
        target_rms = rms(ov.mean(axis=1) if ov.ndim > 1 else ov)
    else:
        target_rms = 0.1

    for lang in langs:
        dst = out_dir / f"{lang}.mp3"
        if dst.exists() and not args.overwrite:
            log.info(t("   %s: już jest, pomijam", "   %s: already done, skipping"), lang)
            continue
        tl_file = CAPTIONS_DIR / vid / f"{lang}.srt"
        if not tl_file.exists():
            log.info(t("   %s: brak pliku napisów %s, pomijam", "   %s: no caption file %s, skipping"), lang, tl_file.name)
            continue
        tl = read_srt(tl_file)
        if len(tl) != len(src):
            log.info(t("   %s: %s napisów, a w oryginale %s; tłumaczenie musi mieć te same napisy 1:1, pomijam",
                       "   %s: %s cues, but the source has %s; the translation must match cue by cue, skipping"),
                     lang, len(tl), len(src))
            continue
        sents = sentences(src, tl)
        spoken_f = work / f"{lang}_spoken.json"   # optional hand-written spoken versions of sentences
        spoken_map = json.loads(spoken_f.read_text(encoding="utf-8")) if spoken_f.exists() else {}
        track = np.zeros(int((total + 10) * SR), dtype="float32")
        report = []
        cursor = 0.0                                       # end of the previous sentence
        for i, s in enumerate(sents):
            nxt = sents[i + 1]["start"] if i + 1 < len(sents) else total
            start = max(s["start"], cursor + 0.08)         # never talk over the previous sentence
            slot = max(nxt - start - 0.05, 0.3)            # up to the start of the next sentence
            spoken = spoken_map.get(s["text"]) or speakable(s["text"], lang)
            wav, score = voice.best(spoken, lang, slot, args, ref=s["text"])
            factor = min(max(len(wav) / SR / slot, 1.0), MAX_SPEEDUP)
            wav = atempo(wav, factor)
            a = int(start * SR)
            if a + len(wav) > len(track):              # delays grew beyond the margin: extend the track
                track = np.pad(track, (0, a + len(wav) - len(track) + SR))
            track[a:a + len(wav)] += wav
            cursor = start + len(wav) / SR
            report.append({"start": round(start, 2), "text": s["text"], "spoken": spoken, "whisper": score,
                           "speedup": round(factor, 2), "delay_s": round(start - s["start"], 2)})
        track = track[: int(cursor * SR) + SR // 10]
        if cursor > total:                                 # the delay did not fit before the end of the video
            track = atempo(track, cursor / total)
        track = np.pad(track, (0, max(0, int(total * SR) - len(track))))[: int(total * SR)]
        if rms(track):
            track *= target_rms / rms(track)
        voice_wav = work / f"{lang}_voice.wav"
        sf.write(voice_wav, np.clip(track, -1, 1), SR)
        tmp = work / f"{lang}.mp3"
        if sfx:
            ffmpeg("-i", str(voice_wav), "-i", str(sfx), "-filter_complex",
                   "[0:a]aresample=48000,pan=stereo|c0=c0|c1=c0[v];[v][1:a]amix=inputs=2:normalize=0:duration=longest,"
                   "alimiter=limit=0.95[m]", "-map", "[m]", "-t", f"{total:.3f}", "-b:a", "192k", str(tmp))
        else:
            ffmpeg("-i", str(voice_wav), "-ar", "48000", "-ac", "2", "-b:a", "192k", str(tmp))
        tmp.replace(dst)  # only finished files land in the titled folder
        (work / f"{lang}_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
        weak = sum(1 for r in report if r["whisper"] < args.threshold)
        log.info(t("   %s: OK, zdań %s, słabszych %s", "   %s: OK, sentences %s, weaker %s"), lang, len(report), weak)


def main() -> int:
    setup_console()
    p = argparse.ArgumentParser(description="Channel Translator: dubbing in your own voice")
    p.add_argument("--video", action="append", help="video ID (can be repeated)")
    p.add_argument("--all", action="store_true", help="every video in data/captions/videos.json (shortest first)")
    p.add_argument("--languages", default="en,es,fr,it,pt,ru,de")
    p.add_argument("--voice", type=Path, help="your voice sample (wav, 10-20 s); default data/voice_sample.wav")
    p.add_argument("--cfg", type=float, default=0.5)
    p.add_argument("--exaggeration", type=float, default=0.5)
    p.add_argument("--takes", type=int, default=1, help="takes of each sentence")
    p.add_argument("--retries", type=int, default=4, help="extra takes when a take fails the Whisper check")
    p.add_argument("--threshold", type=float, default=0.85, help="minimum match with the text according to Whisper")
    p.add_argument("--seed", type=int, default=1234)
    p.add_argument("--whisper", default="medium", help="'small' confuses short sentences and forces needless retakes")
    p.add_argument("--overwrite", action="store_true", help="overwrite existing mp3 files")
    args = p.parse_args()
    setup_logging()

    langs = [l.strip() for l in args.languages.split(",") if l.strip()]
    for l in langs:
        if l not in SUPPORTED:
            p.error(f"language {l} is not supported by Chatterbox (supported: {', '.join(sorted(SUPPORTED))})")
    if not VIDEO_LIST.exists():
        p.error(t("brak data/captions/videos.json: uruchom „advanced/Video list for dubbing.bat”",
                  "missing data/captions/videos.json: run 'advanced/Video list for dubbing.bat'"))
    videos = json.loads(VIDEO_LIST.read_text(encoding="utf-8"))
    vids = list(args.video or [])
    if args.all:
        vids = sorted(videos, key=lambda v: videos[v]["duration"])
    if not vids:
        p.error("give --video ID or --all")
    ref = args.voice or VOICE_SAMPLE
    if not ref.exists():
        p.error(t("brak próbki głosu {0}",
                  "missing voice sample {0}",
                  ref))
    src_lang = load_config()["source_language"]
    names = folder_names(videos)
    voice = Voice(ref, args.whisper)
    for n, vid in enumerate(vids, 1):
        log.info("== [%s/%s] %s", n, len(vids), names[vid])
        try:
            dub_video(vid, videos[vid], names[vid], src_lang, langs, voice, args)
        except Exception as e:  # one video does not stop the rest
            log.error(t("   BŁĄD %s: %s", "   ERROR %s: %s"), vid, e)
            log.debug("details", exc_info=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
