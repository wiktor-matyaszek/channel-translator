#!/bin/bash
# Channel Translator launcher for macOS and Linux (Windows: run.ps1). Prepares the environment and starts a task.
# Called by the files in mac-linux/:  run.sh <setup|translate|report|suggest-languages|undo|video-list> [args]
# Works with bash 3.2, the version macOS ships.
TASK="$1"
[ $# -gt 0 ] && shift
APP="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(dirname "$APP")"
DATA="${CHANNEL_TRANSLATOR_DATA:-$ROOT/data}"
VENV="$APP/.venv"
PY="$VENV/bin/python"
MAC=false
[ "$(uname -s)" = "Darwin" ] && MAC=true
cd "$ROOT" || exit 1
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8
umask 077   # keys and the sign-in are files here (no Windows registry): readable only by this user

is_polish() {
    if [ -f "$DATA/config.toml" ]; then grep -Eq '^[[:space:]]*ui_language[[:space:]]*=[[:space:]]*"pl"' "$DATA/config.toml"; return; fi
    case "$($MAC && defaults read -g AppleLocale 2>/dev/null)${LC_ALL:-$LANG}" in pl*) return 0 ;; esac
    return 1
}
PL=false
is_polish && PL=true
say() { if $PL; then echo "$1"; else echo "$2"; fi; }

# Prints the path of Python 3.11 or newer.
find_python() {
    local name path
    for name in python3.14 python3.13 python3.12 python3.11 python3 /opt/homebrew/bin/python3 /usr/local/bin/python3 \
                /Library/Frameworks/Python.framework/Versions/Current/bin/python3; do
        path="$(command -v "$name" 2>/dev/null)" || continue
        $MAC && [ "$path" = "/usr/bin/python3" ] && continue   # Apple's stub: too old, and it opens an install dialog
        if "$path" -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; then echo "$path"; return 0; fi
    done
    return 1
}

prepare_venv() {
    local base
    if ! "$PY" -c '' 2>/dev/null; then
        if ! base="$(find_python)"; then
            if $MAC; then
                say "Potrzebny jest Python 3.11 lub nowszy. Otwieram python.org: pobierz instalator, zainstaluj i uruchom ten plik ponownie." \
                    "Python 3.11 or newer is needed. Opening python.org: download the installer, install it and run this file again."
                open "https://www.python.org/downloads/macos/" 2>/dev/null
            else
                say "Potrzebny jest Python 3.11 lub nowszy. Zainstaluj go, np. sudo apt install python3 python3-venv, i uruchom ten plik ponownie." \
                    "Python 3.11 or newer is needed. Install it, e.g. sudo apt install python3 python3-venv, and run this file again."
            fi
            exit 1
        fi
        say "Tworzę środowisko Pythona (jednorazowo)..." "Creating the Python environment (once)..."
        if ! "$base" -m venv --clear "$VENV"; then
            say "Nie udało się utworzyć środowiska. Na Debianie i Ubuntu pomaga: sudo apt install python3-venv" \
                "Could not create the environment. On Debian and Ubuntu this helps: sudo apt install python3-venv"
            exit 1
        fi
    fi
    if ! cmp -s "$APP/requirements.txt" "$VENV/installed.txt"; then
        say "Instaluję potrzebne biblioteki (kilka minut przy pierwszym razie)..." "Installing the required libraries (a few minutes the first time)..."
        if ! "$PY" -m pip install --quiet --disable-pip-version-check -r "$APP/requirements.txt"; then
            say "Instalacja bibliotek nieudana (sprawdź internet i spróbuj ponownie)." "Installing libraries failed (check the internet and try again)."
            exit 1
        fi
        cp "$APP/requirements.txt" "$VENV/installed.txt"
    fi
    # Python from python.org has no certificates on macOS until the user runs an extra script: use certifi's
    if $MAC && [ -z "$SSL_CERT_FILE" ]; then
        SSL_CERT_FILE="$("$PY" -m certifi 2>/dev/null)" && export SSL_CERT_FILE
    fi
}

need_setup() {
    if [ ! -f "$DATA/config.toml" ]; then
        say "Channel Translator nie jest jeszcze skonfigurowany. Uruchom '1 - Setup.command'." \
            "Channel Translator is not set up yet. Run '1 - Setup.command'."
        exit 1
    fi
}

has_option() {   # has_option --name "$@"
    local wanted="$1" arg
    shift
    for arg in "$@"; do [ "$arg" = "$wanted" ] && return 0; done
    return 1
}

case "$TASK" in
    setup)
        prepare_venv
        "$PY" "$APP/setup_wizard.py" "$@"
        ;;
    translate)
        need_setup
        prepare_venv
        "$PY" "$APP/translate.py" "$@"
        code=$?
        # --translations sends one video's titles from a file: captions stay for the normal run
        if has_option --translations "$@"; then :
        elif has_option --dry-run "$@"; then "$PY" "$APP/captions.py" --dry-run
        elif ! has_option --auth-only "$@"; then "$PY" "$APP/captions.py"
        fi
        exit $code
        ;;
    report)
        need_setup
        prepare_venv
        "$PY" "$APP/report.py" "$@"
        ;;
    suggest-languages)
        need_setup
        prepare_venv
        "$PY" "$APP/setup_wizard.py" --suggest-languages
        ;;
    undo)
        need_setup
        prepare_venv
        "$PY" "$APP/undo.py" "$@"
        ;;
    video-list)
        need_setup
        prepare_venv
        "$PY" "$APP/captions.py" --video-list "$@"
        ;;
    *)
        echo "Unknown task: $TASK"
        exit 2
        ;;
esac
