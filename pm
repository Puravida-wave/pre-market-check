#!/bin/sh
# ./pm: short commands for the pre-market agent. Run ./pm on its own to see them.
# Each one prints the real command before it runs it. Details: docs/short-commands.md
cd "$(dirname "$0")" || exit 1
if command -v python3 >/dev/null 2>&1; then
  exec python3 -m premarket.cli.shortcuts "$@"
fi
if command -v python >/dev/null 2>&1; then
  exec python -m premarket.cli.shortcuts "$@"
fi
echo "Python was not found on this machine. Install Python 3.9 or later, then try again." >&2
exit 127
