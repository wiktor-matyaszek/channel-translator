"""Removes translations this tool added to YouTube. Translations typed or edited by hand always stay.

  python undo.py                    # asks which languages to remove (what "advanced/Undo translations.bat" does)
  python undo.py --dry-run          # only shows what would be removed
  python undo.py --lang de,es       # these languages, still asks before removing

A translation is the tool's own only while its hash matches data/state.json (the same rule as in translate.py).
Removed texts stay in the state as "pending", so adding the language again later needs no AI request.
Removed languages leave target_languages too, otherwise the next run would add them back.
"""
import argparse
import sys

import banner
import languages
import translate as tr
from common import QuotaExhausted, load_config, load_state, log, log_ok, save_state, setup_console, setup_logging, t


def own_languages(item: dict, istate: dict) -> list[str]:
    """Languages of this item whose translation was written by the tool and not edited since."""
    auto = istate.get("auto", {})
    default = item["snippet"].get("defaultLanguage")
    return [l for l, loc in (item.get("localizations") or {}).items()
            if l != default and auto.get(l) == tr.text_hash(loc.get("title", ""), loc.get("description", ""))]


def build_removal(kind: str, item: dict, langs: list[str], src: str) -> tuple[str, dict]:
    """The same request as for saving translations, with these languages left out of localizations."""
    kept = {l: loc for l, loc in (item.get("localizations") or {}).items() if l not in langs}
    item = {**item, "localizations": kept}
    if kind == "video":
        return tr.build_update(item, {}, src)
    if kind == "playlist":
        return tr.build_playlist_update(item, {}, src)
    return tr.build_channel_update(item, {})


def collect(yt, state: dict, quota) -> list[tuple[str, dict, dict]]:
    """[(kind, item, the state section it belongs to)] for everything with the tool's own translations."""
    found = []
    videos = tr.fetch_videos(yt, tr.list_upload_ids(yt, quota), quota)
    playlists = tr.fetch_playlists(yt, quota)
    channel = tr.fetch_channel(yt, quota)
    for kind, items, section in (("video", videos, "videos"), ("playlist", playlists, "playlists"),
                                 ("channel", [channel] if channel else [], "channels")):
        store = state.setdefault(section, {})
        found += [(kind, item, store) for item in items if own_languages(item, store.get(item["id"], {}))]
    return found


def remove(yt, kind: str, item: dict, langs: list[str], store: dict, src: str, quota) -> None:
    part, body = build_removal(kind, item, langs, src)
    getattr(yt, {"video": "videos", "playlist": "playlists", "channel": "channels"}[kind])().update(part=part, body=body).execute()
    quota.spend(tr.UPDATE_COST)
    istate, sn = store[item["id"]], item["snippet"]
    src_hash = tr.text_hash(sn["title"], sn.get("description", ""))
    if istate.get("src_hash") == src_hash:   # texts of the current original: worth keeping for later
        pending = istate.get("pending", {})
        locs = pending.get("locs", {}) if pending.get("src_hash") == src_hash else {}
        istate["pending"] = {"src_hash": src_hash, "locs": {**locs, **{l: item["localizations"][l] for l in langs}}}
    for l in langs:
        istate["auto"].pop(l, None)


def ask(prompt: str) -> str:
    try:
        return input(prompt).strip()
    except EOFError:
        return ""


def run(args) -> int:
    cfg, state = load_config(), load_state()
    quota = tr.Quota(state, cfg.get("youtube", {}).get("daily_quota_budget", 10000))
    src = cfg["source_language"]
    yt = tr.youtube_client()
    from googleapiclient.errors import HttpError
    try:
        found = collect(yt, state, quota)
    except HttpError as e:
        if tr.is_quota_error(e):
            raise SystemExit(t("Dzienny limit YouTube API wyczerpany. Spróbuj jutro.", "Daily YouTube API limit used up. Try again tomorrow.")) from None
        raise SystemExit(tr.explain_api_error(e) or str(e)) from None
    finally:
        save_state(state)   # keeps the daily quota counter right

    counts: dict[str, int] = {}
    for _, item, store in found:
        for l in own_languages(item, store[item["id"]]):
            counts[l] = counts.get(l, 0) + 1
    if not counts:
        log.info(t("Nie ma tłumaczeń dodanych przez to narzędzie.", "There are no translations added by this tool."))
        return 0
    log.info(t("Tłumaczenia dodane przez narzędzie (język: liczba filmów, playlist i kanał):",
               "Translations added by the tool (language: number of videos, playlists and the channel):"))
    for l, n in sorted(counts.items(), key=lambda x: (-x[1], x[0])):
        log.info("   %-8s %s", l, n)

    wanted = args.lang or ("" if args.dry_run else ask(t(
        "Które języki usunąć? (kody po przecinku, „all” = wszystkie, Enter = nic): ",
        "Which languages to remove? (codes separated by commas, 'all' = every one, Enter = none): ")))
    if wanted.lower() == "all" or (args.dry_run and not wanted):
        langs = list(counts)
    else:
        langs, unknown = languages.resolve([x for x in wanted.replace(";", ",").replace(" ", ",").split(",") if x], counts)
        if unknown:
            log.warning(t("Brak tłumaczeń narzędzia w: %s", "No translations by the tool in: %s"), ", ".join(unknown))
    todo = [(kind, item, own, store) for kind, item, store in found
            if (own := [l for l in own_languages(item, store[item["id"]]) if l in langs])]
    if not todo:
        log.info(t("Nic nie usunięto.", "Nothing was removed."))
        return 0
    cost = len(todo) * tr.UPDATE_COST
    log.info(t("Do usunięcia: %s z %s elementów (koszt %s jednostek limitu YouTube). Ręczne tłumaczenia zostają.",
               "To remove: %s from %s items (costs %s YouTube quota units). Manual translations stay."), ", ".join(langs), len(todo), cost)
    if args.dry_run:
        for kind, item, own, _ in todo:
            log.info("   %s „%s”: %s", item["id"], item["snippet"]["title"], ", ".join(own))
        return 0
    if ask(t("Usunąć je z YouTube? Wpisz „tak”: ", "Remove them from YouTube? Type 'yes': ")).lower() not in ("tak", "yes", "si", t("tak", "yes")):
        log.info(t("Nic nie usunięto.", "Nothing was removed."))
        return 0

    # settings first, so that an interrupted run does not add them back
    if drop := [x for x in cfg["target_languages"] if languages.youtube_code(x, langs)]:
        import setup_wizard
        values = setup_wizard.current_values()
        values["target_languages"] = [x for x in values["target_languages"] if x not in drop]
        setup_wizard.save_config(values)
        log.info(t("Usunięte też z języków docelowych w ustawieniach: %s", "Also removed from the target languages in the settings: %s"), ", ".join(drop))
    done = errors = 0
    for kind, item, own, store in todo:
        try:
            if not quota.can(tr.UPDATE_COST):
                raise QuotaExhausted
            remove(yt, kind, item, own, store, src, quota)
            done += 1
        except HttpError as e:
            if not tr.is_quota_error(e):
                errors += 1
                log.error("%s: %s", item["id"], tr.explain_api_error(e) or getattr(e, "reason", e))
                continue
            quota.exhaust()
            break
        except QuotaExhausted:
            break
        finally:
            save_state(state)
    left = len(todo) - done - errors
    if left:
        log.warning(t("Dzienny limit YouTube wyczerpany: zostało %s elementów. Uruchom to samo jutro.",
                      "Daily YouTube limit used up: %s items left. Run this again tomorrow."), left)
    (log.warning if errors or left else log_ok)(t("Usunięto tłumaczenia z %s elementów, błędy: %s.",
                                                  "Removed translations from %s items, errors: %s."), done, errors)
    return 1 if errors and not done else 0


def main() -> int:
    setup_console()
    p = argparse.ArgumentParser(description="Channel Translator: remove translations added by this tool")
    p.add_argument("--lang", default="", help="languages to remove, e.g. de,es (or: all)")
    p.add_argument("--dry-run", action="store_true", help="only show what would be removed")
    p.add_argument("-v", "--verbose", action="store_true")
    args = p.parse_args()
    if sys.stdout.isatty():
        banner.logo()
        print()
    setup_logging(args.verbose)
    try:
        return run(args)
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
