#!/bin/bash
# macOS: double-click. Linux: run it in a terminal.
bash "$(dirname "$0")/../app/run.sh" translate "$@"
code=$?
[ -t 0 ] && { echo; read -r -p "Enter = OK "; }
exit $code
