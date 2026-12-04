"""Dubbing folder names: Short-<title> / Long-<title>. Shared by dub.py and upload_dub.py."""

import re


def folder_name(info: dict) -> str:
    """Short-<title> / Long-<title>, without hashtags and characters Windows forbids in file names."""
    title = re.sub(r"#\S+", "", info["title"])
    title = title.replace(":", "-")  # "1:1" → "1-1", not "11"
    title = re.sub(r'[<>"/\|?*]', "", title)
    title = " ".join(title.split()).rstrip(" .!")[:70].rstrip(" .")
    return f"{'Long' if info['duration'] > 60 else 'Short'}-{title}"


def folder_names(videos: dict) -> dict:
    """Folder names for all videos; a repeated title gets (2), (3)… counted from the oldest (the file is newest first)."""
    names, used = {}, {}
    for vid, info in reversed(list(videos.items())):
        base = folder_name(info)
        used[base] = used.get(base, 0) + 1
        names[vid] = base if used[base] == 1 else f"{base} ({used[base]})"
    return names
