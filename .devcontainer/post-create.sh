#!/usr/bin/env bash
# Runs once, when the DevPod is made. Installs Claude Code with Anthropic's native installer, and the Python package of the Claude Agent SDK.
# It does not sign in: that is each person's own step (Step 0, in .devcontainer/step0.txt). It never fails the build: a person can run the
# same command by hand, and `./pm ready` says whether it worked.
#
# The command is the one in Anthropic's setup guide, https://code.claude.com/docs/en/setup ("Native Install"):
#     curl -fsSL https://claude.ai/install.sh | bash
set -u

BIN="$HOME/.local/bin"
export PATH="$BIN:$PATH"

if command -v claude >/dev/null 2>&1; then
  echo "Claude Code is already installed: $(claude --version 2>/dev/null || echo 'version unknown')"
else
  echo "Installing Claude Code (native installer)..."
  if curl -fsSL https://claude.ai/install.sh | bash; then
    echo "Claude Code installed: $("$BIN/claude" --version 2>/dev/null || echo 'version unknown')"
  else
    echo "WARNING: the Claude Code install did not finish (no network, or a proxy?)." >&2
    echo "         Run this in a terminal when you are online:  curl -fsSL https://claude.ai/install.sh | bash" >&2
  fi
fi

# The Python package of the Claude Agent SDK (the `sdk` extra of pyproject.toml), so `./pm agent --sdk` can start. `./pm agent`, the app's own
# way, starts Claude Code and needs no package; `./pm ready` says in a note whether the package is here. A failed install never
# fails the build: run the same command by hand. The package needs Python 3.10 or later, and this image has 3.11.
echo "Installing the Python package for the Agent SDK..."
if python3 -m pip install --quiet --disable-pip-version-check -e ".[sdk]"; then
  echo "The Agent SDK package is installed."
else
  echo "WARNING: the Agent SDK package did not install (no network, or a proxy?)." >&2
  echo "         Run this in the repo folder when you are online:  python3 -m pip install -e \".[sdk]\"" >&2
fi

# The installer normally edits the shell start-up file. Make sure of it, once, for the shells this image has.
for rc in "$HOME/.bashrc" "$HOME/.zshrc"; do
  [ -f "$rc" ] || continue
  grep -qs '\.local/bin' "$rc" || printf '\nexport PATH="$HOME/.local/bin:$PATH"\n' >> "$rc"
done

exit 0
