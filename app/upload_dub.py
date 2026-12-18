"""Semi-automatic dubbing upload in YouTube Studio (the YouTube API does not accept audio tracks).

The script opens the video's "Languages" page in your browser and copies the mp3 file path to the clipboard.
You click "Add" in the dubbing column, paste the path (Ctrl+V), press Enter and publish.
It never clicks anything for you, so it follows YouTube's terms and does not break when Studio changes.

  python upload_dub.py           # next files to upload
  python upload_dub.py --list    # only show what is left
"""

import argparse
import json
import os
import subprocess
import sys
import webbrowser

from common import DUB_DIR, VIDEO_LIST, load_state, save_state, setup_console, t
from dub_names import folder_names

LANGS = {"en": ("angielski", "English"), "es": ("hiszpański", "Spanish"), "fr": ("francuski", "French"),
         "it": ("włoski", "Italian"), "pt": ("portugalski", "Portuguese"), "ru": ("rosyjski", "Russian"),
         "de": ("niemiecki", "German")}


def lang_name(code: str) -> str:
    return t(*LANGS[code])


def to_clipboard(text: str) -> bool:
    try:
        if sys.platform == "win32":
            # through an environment variable, so spaces and accents in the path need no quoting
            subprocess.run(["powershell", "-NoProfile", "-Command", "Set-Clipboard -Value $env:CLIP_TEXT"],
                           env={**os.environ, "CLIP_TEXT": text}, check=True)
        elif sys.platform == "darwin":
            subprocess.run(["pbcopy"], input=text.encode("utf-8"), check=True)
        else:
            subprocess.run(["xclip", "-selection", "clipboard"], input=text.encode("utf-8"), check=True)
        return True
    except (OSError, subprocess.CalledProcessError):
        return False


def queue(state: dict) -> list[tuple[str, str, str]]:
    videos = json.loads(VIDEO_LIST.read_text(encoding="utf-8"))
    names = folder_names(videos)
    done = state.get("dubbing_uploaded", {})
    out = []
    for vid in sorted(videos, key=lambda v: videos[v]["duration"]):
        folder = DUB_DIR / names[vid]
        for lang in LANGS:
            if (folder / f"{lang}.mp3").exists() and lang not in done.get(vid, []):
                out.append((vid, names[vid], lang))
    return out


def main() -> int:
    setup_console()
    p = argparse.ArgumentParser(description="Channel Translator: semi-automatic dubbing upload in YouTube Studio")
    p.add_argument("--list", action="store_true", help="only show what is left to upload")
    args = p.parse_args()

    if not VIDEO_LIST.exists():
        print(t("Brak data/captions/videos.json, nie ma czego wgrywać.", "No data/captions/videos.json, nothing to upload."))
        return 0
    state = load_state()
    todo = queue(state)
    films = list(dict.fromkeys(x[0] for x in todo))
    print(t("Do wgrania: {0} plików w {1} filmach.",
            "To upload: {0} files in {1} videos.",
            len(todo), len(films)))
    if args.list or not todo:
        for vid, name, lang in todo:
            print(f"   {name}  {lang}")
        return 0

    print(t("\nW każdym kroku: Enter = wgrane, s = pomiń plik, f = pomiń cały film, q = koniec.\n",
            "\nAt each step: Enter = uploaded, s = skip file, f = skip the whole video, q = quit.\n"))
    opened = skip_film = None
    for n, (vid, name, lang) in enumerate(todo, 1):
        if vid == skip_film:
            continue
        if vid != opened:
            print(f"\n=== {name}")
            webbrowser.open(f"https://studio.youtube.com/video/{vid}/translations")
            opened = vid
        path = str(DUB_DIR / name / f"{lang}.mp3")
        copied = to_clipboard(path)
        print(f"[{n}/{len(todo)}] {lang_name(lang)} ({lang}): "
              + (t("ścieżka pliku jest w schowku.", "the file path is in the clipboard.") if copied else path))
        print(t("   W wierszu „{0}” kliknij Dodaj w kolumnie dubbingu, Ctrl+V, Enter, Opublikuj.",
                "   In the '{0}' row click Add in the dubbing column, Ctrl+V, Enter, Publish.",
                lang_name(lang)))
        try:
            answer = input("   > ").strip().lower()
        except EOFError:
            break
        if answer == "q":
            break
        if answer == "f":
            skip_film = vid
            continue
        if answer == "s":
            continue
        state.setdefault("dubbing_uploaded", {}).setdefault(vid, []).append(lang)
        save_state(state)
    print(t("\nZostało do wgrania: {0}.",
            "\nLeft to upload: {0}.",
            len(queue(load_state()))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
