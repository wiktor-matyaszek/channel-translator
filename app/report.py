"""HTML and CSV reports of your channel's translations: every video, playlist and the channel, language by language.

  python report.py             # writes both reports and opens the HTML in the browser (what "3 - Report.bat" does)
  python report.py --no-open   # only writes the files

Read-only: it changes nothing on YouTube and uses a few quota units (about 1 per 50 videos).
Captions and dubbing come from what this tool uploaded (data/state.json), because asking YouTube for every
video's caption tracks would cost 50 units per video.
"""

import argparse
import csv
import datetime as dt
import html
import os
import sys
import webbrowser

import banner
import languages
import translate as tr
from common import CAPTIONS_DIR, DATA, load_config, load_state, log, log_ok, save_state, setup_console, setup_logging, t, ui_lang

REPORT_FILE = DATA / "report.html"

# status of a title + description translation
AUTO, MANUAL, STALE, MISSING, OTHER = "auto", "manual", "stale", "missing", "other"


def title_status(item: dict, lang: str, src: str, istate: dict) -> str:
    """auto = written by this tool and current, manual = typed by hand, stale = ours but the original changed
    (the next run refreshes it), missing = no translation, other = the item is in another language (skipped)."""
    sn = item["snippet"]
    default = sn.get("defaultLanguage")
    if default and not tr.same_lang(default, src):
        return OTHER
    locs = item.get("localizations") or {}
    lang = languages.youtube_code(lang, locs) or lang   # YouTube may keep zh-Hans as zh-CN
    loc = locs.get(lang)
    if not loc:
        return MISSING
    if istate.get("auto", {}).get(lang) != tr.text_hash(loc.get("title", ""), loc.get("description", "")):
        return MANUAL
    if istate.get("src_hash") not in (None, tr.text_hash(sn["title"], sn.get("description", ""))):
        return STALE
    return AUTO


def caption_status(state: dict, vid: str, lang: str) -> str | None:
    if lang in state.get("captions", {}).get(vid, {}):
        return "sent"
    if lang in state.get("captions_meta", {}).get(vid, {}).get("manual", []):
        return "manual"
    if (CAPTIONS_DIR / vid / f"{lang}.srt").exists():
        return "waiting"
    return None


def collect(yt, cfg: dict, state: dict, quota) -> dict:
    """Everything the report shows, fetched read-only from YouTube plus the local state."""
    src = cfg["source_language"]
    langs = [l for l in cfg["target_languages"] if not tr.same_lang(l, src)]
    ch = tr.fetch_channel(yt, quota)
    ids = tr.list_upload_ids(yt, quota)
    videos = tr.fetch_videos(yt, ids, quota)
    playlists = tr.fetch_playlists(yt, quota)

    def row(kind, item, store):
        istate = store.get(item["id"], {})
        sn = item["snippet"]
        cells = {l: {"title": title_status(item, l, src, istate)} for l in langs}
        if kind == "video":
            dubbed = state.get("dubbing_uploaded", {}).get(item["id"], [])
            for l in langs:
                cells[l]["captions"] = caption_status(state, item["id"], l)
                cells[l]["dub"] = l in dubbed
        status = item.get("status", {})
        thumbs = sn.get("thumbnails") or {}
        thumb = (thumbs.get("medium") or thumbs.get("default") or {}).get("url", "")
        return {"kind": kind, "id": item["id"], "title": sn.get("title", ""), "thumb": thumb,
                "privacy": status.get("privacyStatus", ""), "publish_at": status.get("publishAt", ""), "cells": cells}

    rows = [row("video", v, state.get("videos", {})) for v in videos]
    prow = [row("playlist", p, state.get("playlists", {})) for p in playlists]
    crow = [row("channel", ch, state.get("channels", {}))] if ch else []
    return {"channel": ch["snippet"]["title"] if ch else "", "channel_has_lang": bool(ch and ch["snippet"].get("defaultLanguage")),
            "langs": langs, "src": src, "videos": rows, "playlists": prow, "channel_rows": crow,
            "quota_used": quota.used, "quota_budget": quota.budget,
            "generated": dt.datetime.now().strftime("%Y-%m-%d %H:%M")}


# ---------------------------------------------------------------- HTML

CSS = """
:root{--bg:#f7f8f8;--surface:#fff;--line:#e4e1ec;--text:#0c0715;--muted:#5f5a6e;--accent:#7c3aed;--accent-text:#6d28d9;
--soft:#efe8fe;--warn:#b45309;--warn-soft:#fdf3e1;--miss:#d4d0dc;color-scheme:light dark}
@media (prefers-color-scheme:dark){:root{--bg:#08090a;--surface:#0f1011;--line:#25222c;--text:#f7f8f8;--muted:#a9a6b4;
--accent-text:#b69cfb;--soft:#211634;--warn:#f0b357;--warn-soft:#2a1f0d;--miss:#3a3644}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:14px/1.45 system-ui,-apple-system,"Segoe UI",sans-serif}
.wrap{max-width:1400px;margin:0 auto;padding:32px 24px 64px}
header{display:flex;flex-wrap:wrap;align-items:flex-end;justify-content:space-between;gap:16px;margin-bottom:24px}
.brand{font:700 12px/1 ui-monospace,Consolas,monospace;letter-spacing:.14em;text-transform:uppercase;color:var(--accent-text)}
h1{font-size:30px;letter-spacing:-.02em;margin:6px 0 0}h2{font-size:18px;margin:36px 0 12px}
.meta{color:var(--muted);font-size:13px;text-align:right}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px}
.card{background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:14px 16px}
.card b{display:block;font-size:26px;letter-spacing:-.02em}.card span{color:var(--muted);font-size:13px}
.bar{height:6px;border-radius:3px;background:var(--miss);margin-top:10px;overflow:hidden}.bar i{display:block;height:100%;background:var(--accent)}
.tools{display:flex;flex-wrap:wrap;gap:12px;align-items:center;margin:28px 0 0}
.tools input[type=search]{flex:1;min-width:220px;padding:9px 12px;border-radius:10px;border:1px solid var(--line);background:var(--surface);color:var(--text);font:inherit}
.tools label{color:var(--muted);display:flex;gap:6px;align-items:center;cursor:pointer}
.legend{display:flex;flex-wrap:wrap;gap:14px;color:var(--muted);font-size:12.5px;margin:12px 0 0}.legend>span{display:inline-flex;gap:6px;align-items:center}
.scroll{overflow-x:auto;border:1px solid var(--line);border-radius:14px;background:var(--surface)}
table{border-collapse:collapse;width:100%}th,td{padding:8px 10px;border-bottom:1px solid var(--line);text-align:center;white-space:nowrap}
th{position:sticky;top:0;background:var(--surface);font:600 12px ui-monospace,Consolas,monospace;color:var(--muted);text-transform:uppercase}
td.item,th.item{text-align:left;white-space:normal;min-width:300px}tr:last-child td{border-bottom:0}
.it{display:flex;gap:12px;align-items:center}.it img,.it .ph{width:80px;height:45px;border-radius:6px;object-fit:cover;flex:none;background:var(--miss)}
.it a{color:var(--text);text-decoration:none;font-weight:550}.it a:hover{color:var(--accent-text);text-decoration:underline}
.it small{display:block;color:var(--muted);font-size:12px;margin-top:2px}
.st{display:inline-grid;place-items:center;width:24px;height:24px;border-radius:7px;font-size:13px;font-weight:700}
.auto{background:var(--accent);color:#fff}.manual{border:1.5px solid var(--accent);color:var(--accent-text)}
.stale{background:var(--warn-soft);color:var(--warn);border:1.5px solid var(--warn)}.missing{border:1.5px dashed var(--miss)}
.other{color:var(--muted)}
.ex{display:flex;gap:3px;justify-content:center;margin-top:4px;font:600 9.5px/1 ui-monospace,Consolas,monospace}
.ex i{font-style:normal;padding:2px 4px;border-radius:4px}.cc{background:var(--soft);color:var(--accent-text)}
.cc.waiting{background:none;border:1px dashed var(--accent-text)}.cc.manual{background:none;border:1px solid var(--accent-text)}
.dub{background:var(--text);color:var(--bg)}
.note{color:var(--muted);font-size:13px;margin:8px 0 0}
footer{margin-top:40px;color:var(--muted);font-size:12.5px}
"""

JS = """
const q=document.getElementById('q'),inc=document.getElementById('inc');
function f(){const s=q.value.toLowerCase();document.querySelectorAll('tbody tr').forEach(r=>{
const ok=(!s||r.dataset.t.includes(s))&&(!inc.checked||r.dataset.done==='0');r.style.display=ok?'':'none'})}
q.addEventListener('input',f);inc.addEventListener('change',f);
"""


def esc(s: str) -> str:
    return html.escape(s or "", quote=True)


def render(d: dict) -> str:
    langs = d["langs"]
    sym = {AUTO: "✓", MANUAL: "✓", STALE: "↻", MISSING: "", OTHER: "–"}
    tip = {AUTO: t("przetłumaczone przez Channel Translator", "translated by Channel Translator"),
           MANUAL: t("wpisane ręcznie (narzędzie go nie rusza)", "typed by hand (the tool never touches it)"),
           STALE: t("oryginał się zmienił: odświeży się przy następnym uruchomieniu", "the original changed: refreshed on the next run"),
           MISSING: t("brak tłumaczenia", "no translation"),
           OTHER: t("inny język oryginału, pomijane", "another original language, skipped")}

    def table(rows, extras: bool) -> str:
        head = "".join(f"<th>{esc(l)}</th>" for l in langs)
        body = []
        for r in rows:
            cells, complete = [], True
            for l in langs:
                c = r["cells"][l]
                st = c["title"]
                complete &= st in (AUTO, MANUAL, OTHER)
                ex = ""
                if extras:
                    marks = []
                    if c.get("captions"):
                        cls = {"sent": "", "waiting": " waiting", "manual": " manual"}[c["captions"]]
                        label = {"sent": t("napisy wysłane", "captions uploaded"), "waiting": t("napisy czekają na wysłanie", "captions waiting to upload"),
                                 "manual": t("napisy wgrane ręcznie", "captions added by hand")}[c["captions"]]
                        marks.append(f'<i class="cc{cls}" title="{esc(label)}">CC</i>')
                    if c.get("dub"):
                        marks.append(f'<i class="dub" title="{esc(t("dubbing wgrany", "dubbing uploaded"))}">DUB</i>')
                    ex = f'<div class="ex">{"".join(marks)}</div>' if marks else ""
                cells.append(f'<td><span class="st {st}" title="{esc(l + ": " + tip[st])}">{sym[st]}</span>{ex}</td>')
            if r["kind"] == "video":
                link = f"https://studio.youtube.com/video/{r['id']}/translations"
                sub = {"public": t("publiczny", "public"), "unlisted": t("niepubliczny", "unlisted"),
                       "private": t("prywatny", "private")}.get(r["privacy"], r["privacy"])
                if r["publish_at"]:
                    sub = t("zaplanowany ", "scheduled ") + r["publish_at"][:16].replace("T", " ")
            elif r["kind"] == "playlist":
                link, sub = f"https://www.youtube.com/playlist?list={r['id']}", t("playlista", "playlist")
            else:
                link, sub = "https://studio.youtube.com/", t("nazwa i opis kanału", "channel name and description")
            img = f'<img src="{esc(r["thumb"])}" alt="" loading="lazy">' if r["thumb"] else '<span class="ph"></span>'
            body.append(f'<tr data-t="{esc(r["title"].lower())}" data-done="{int(complete)}"><td class="item"><div class="it">{img}'
                        f'<div><a href="{esc(link)}" target="_blank" rel="noopener">{esc(r["title"])}</a><small>{esc(sub)}</small></div>'
                        f'</div></td>{"".join(cells)}</tr>')
        return (f'<div class="scroll"><table><thead><tr><th class="item">{esc(t("Element", "Item"))}</th>{head}</tr></thead>'
                f'<tbody>{"".join(body)}</tbody></table></div>')

    vids = d["videos"]
    total = len(vids) * len(langs)
    have = sum(1 for r in vids for l in langs if r["cells"][l]["title"] in (AUTO, MANUAL))
    full = sum(1 for r in vids if all(r["cells"][l]["title"] in (AUTO, MANUAL, OTHER) for l in langs))
    stale = sum(1 for r in vids + d["playlists"] for l in langs if r["cells"][l]["title"] == STALE)
    caps = sum(1 for r in vids for l in langs if r["cells"][l].get("captions") == "sent")
    waiting = sum(1 for r in vids for l in langs if r["cells"][l].get("captions") == "waiting")
    dubs = sum(1 for r in vids for l in langs if r["cells"][l].get("dub"))
    pl_full = sum(1 for r in d["playlists"] if all(r["cells"][l]["title"] in (AUTO, MANUAL, OTHER) for l in langs))
    pct = round(100 * have / total) if total else 0

    def card(value, label, bar=None):
        b = f'<div class="bar"><i style="width:{bar}%"></i></div>' if bar is not None else ""
        return f'<div class="card"><b>{esc(str(value))}</b><span>{esc(label)}</span>{b}</div>'

    cards = "".join([
        card(f"{pct}%", t("tłumaczeń tytułów i opisów filmów ({0} z {1})",
                          "of video title translations ({0} of {1})",
                          have, total), pct),
        card(f"{full}/{len(vids)}", t("filmów we wszystkich językach", "videos in every language")),
        card(f"{pl_full}/{len(d['playlists'])}", t("playlist we wszystkich językach", "playlists in every language")),
        card(caps, t("ścieżek napisów wysłanych", "caption tracks uploaded") + (t(" (+{0} czeka)",
                                                                                      " (+{0} waiting)",
                                                                                      waiting) if waiting else "")),
        card(dubs, t("ścieżek dubbingu wgranych", "dubbing tracks uploaded")),
        card(f"{d['quota_used']}/{d['quota_budget']}", t("limit YouTube użyty dziś", "YouTube quota used today")),
    ])
    legend = "".join(f'<span><span class="st {k}">{sym[k]}</span>{esc(tip[k])}</span>' for k in (AUTO, MANUAL, STALE, MISSING, OTHER))
    legend += (f'<span><span class="ex"><i class="cc">CC</i></span>{esc(t("napisy", "captions"))}</span>'
               f'<span><span class="ex"><i class="dub">DUB</i></span>{esc(t("dubbing", "dubbing"))}</span>')
    stale_text = t("{0} tłumaczeń do odświeżenia: uruchom „2 - Translate.bat”.",
                   "{0} translations to refresh: run 2 - Translate.bat.", stale)
    stale_note = f'<p class="note">{esc(stale_text)}</p>' if stale else ""
    ch_note = "" if d["channel_has_lang"] or not d["channel_rows"] else (
        f'<p class="note">{esc(t("Kanał nie ma ustawionego języka oryginału, więc jego nazwa i opis nie są tłumaczone (YouTube Studio → Dostosowywanie → Informacje podstawowe).", "The channel has no original language set, so its name and description are not translated (YouTube Studio → Customization → Basic info)."))}</p>')
    lang = ui_lang()
    return f"""<!DOCTYPE html>
<html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(t("Raport tłumaczeń", "Translation report"))}: {esc(d["channel"])}</title><style>{CSS}</style></head>
<body><div class="wrap">
<header><div><div class="brand">Channel Translator</div><h1>{esc(d["channel"]) or esc(t("Twój kanał", "Your channel"))}</h1></div>
<div class="meta">{esc(t("Raport z", "Report from"))} {esc(d["generated"])}<br>{esc(t("Język oryginału", "Original language"))}: {esc(d["src"])} · {esc(t("języki docelowe", "target languages"))}: {len(langs)}</div></header>
<div class="cards">{cards}</div>{stale_note}
<div class="tools"><input id="q" type="search" placeholder="{esc(t("Szukaj tytułu…", "Search titles…"))}">
<label><input id="inc" type="checkbox"> {esc(t("tylko niepełne", "incomplete only"))}</label></div>
<div class="legend">{legend}</div>
<h2>{esc(t("Filmy", "Videos"))} ({len(vids)})</h2>{table(vids, True)}
<h2>{esc(t("Playlisty", "Playlists"))} ({len(d["playlists"])})</h2>{table(d["playlists"], False) if d["playlists"] else ""}
<h2>{esc(t("Kanał", "Channel"))}</h2>{table(d["channel_rows"], False) if d["channel_rows"] else ""}{ch_note}
<footer>{esc(t("Napisy i dubbing: to, co wysłał Channel Translator (data/state.json). Tytuł kieruje do strony tłumaczeń w YouTube Studio.", "Captions and dubbing: what Channel Translator uploaded (data/state.json). A title opens its translations page in YouTube Studio."))}</footer>
</div><script>{JS}</script></body></html>
"""


def csv_delimiter() -> str:
    """The list separator from the Windows regional settings (";" in Polish, German or Spanish): Excel splits
    a double-clicked CSV only at that character. A comma everywhere else."""
    if os.name != "nt":
        return ","
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\International") as key:
            sep = winreg.QueryValueEx(key, "sList")[0]
    except OSError:
        return ","
    return sep if sep in (",", ";", "\t", "|") else ","


def csv_text(value: str) -> str:
    """Keep spreadsheet programs from reading a title, or a video ID like -abc123, as a formula."""
    return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) else value


def write_csv(d: dict) -> None:
    """Export title and description statuses in the same order as the HTML report."""
    path = REPORT_FILE.with_suffix(".csv")
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, delimiter=csv_delimiter())
        writer.writerow(["kind", "id", "title", *d["langs"]])
        for group in ("videos", "playlists", "channel_rows"):
            for row in d[group]:
                statuses = [row["cells"][lang]["title"] for lang in d["langs"]]
                writer.writerow([row["kind"], csv_text(row["id"]), csv_text(row["title"]), *statuses])


def main() -> int:
    setup_console()
    p = argparse.ArgumentParser(description="Channel Translator: HTML report of your channel's translations")
    p.add_argument("--no-open", action="store_true", help="do not open the report in the browser")
    p.add_argument("-v", "--verbose", action="store_true")
    args = p.parse_args()
    if sys.stdout.isatty():
        banner.logo()
        print()
    setup_logging(args.verbose)
    try:
        cfg, state = load_config(), load_state()
        quota = tr.Quota(state, cfg.get("youtube", {}).get("daily_quota_budget", 10000))
        yt = tr.youtube_client()
        from googleapiclient.errors import HttpError
        try:
            data = collect(yt, cfg, state, quota)
        except HttpError as e:
            if tr.is_quota_error(e):
                raise SystemExit(t("Dzienny limit YouTube API wyczerpany. Raport będzie dostępny jutro.",
                                   "Daily YouTube API limit used up. The report will work again tomorrow.")) from None
            raise SystemExit(tr.explain_api_error(e) or str(e)) from None
        save_state(state)   # keeps the daily quota counter right
        REPORT_FILE.write_text(render(data), encoding="utf-8")
        log_ok(t("Raport zapisany: %s", "Report saved: %s"), REPORT_FILE)
        csv_file = REPORT_FILE.with_suffix(".csv")
        try:
            write_csv(data)
            log_ok(t("Raport zapisany: %s", "Report saved: %s"), csv_file)
        except PermissionError:   # Excel locks an open file; the HTML report must still open
            log.warning(t("Plik %s jest otwarty w innym programie (np. w Excelu), więc nie został odświeżony. Zamknij go i uruchom raport ponownie.",
                          "%s is open in another program (Excel?), so it was not refreshed. Close it and run the report again."), csv_file)
        if not args.no_open:
            webbrowser.open(REPORT_FILE.resolve().as_uri())
        return 0
    except SystemExit as e:
        if isinstance(e.code, str):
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
