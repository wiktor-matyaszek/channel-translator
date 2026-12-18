#!/bin/bash
# Runs the real launchers from mac-linux/ in a fresh checkout (CI: Ubuntu and macOS). Creates app/.venv and data/.
# No keys and no sign-in: it checks that they install, start and say what to do next.
cd "$(dirname "$0")/.." || exit 1
fail() { echo "FAILED: $1"; exit 1; }
[ -e data ] && fail "there is a data folder here: run this only in a fresh copy"

for f in mac-linux/*.command; do
    [ -x "$f" ] || fail "not executable: $f"
    /bin/bash -n "$f" || fail "syntax: $f"
done
/bin/bash -n app/run.sh || fail "syntax: app/run.sh"
if command -v shellcheck >/dev/null; then shellcheck app/run.sh tests/launchers.sh mac-linux/*.command || fail "shellcheck"; fi

echo "== without a setup they say what to do"
out=$("./mac-linux/2 - Translate.command" </dev/null) && fail "should end with an error"
echo "$out"
grep -q "1 - Setup.command" <<<"$out" || fail "no hint"

echo "== setup installs everything and starts the wizard"
out=$(echo 2 | "./mac-linux/1 - Setup.command") && fail "should stop without answers"
echo "$out"
grep -q "Step 1/5" <<<"$out" || fail "the wizard did not start"
grep -q "Run '1 - Setup.command' again" <<<"$out" || fail "wrong launcher name in the messages"
grep -q 'ui_language = "en"' data/config.toml || fail "the language was not saved"

for f in "2 - Translate" "3 - Report" "Suggest languages" "Undo translations"; do
    echo "== $f asks for the sign-in"
    out=$("./mac-linux/$f.command" </dev/null 2>&1)
    echo "$out"
    grep -q "1 - Setup.command" <<<"$out" || fail "$f: no hint"
    grep -q "Installing" <<<"$out" && fail "$f: installed twice"
done
echo "launchers OK"
