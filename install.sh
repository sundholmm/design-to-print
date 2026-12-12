#!/bin/sh
set -eu
cd "$(dirname "$0")"
umask 077
case "${1:-}" in
  --previews)
    if [ -L local ] || [ -L local/preview ]; then echo "Use a local preview environment." >&2; exit 1; fi
    mkdir -p local
    if command -v uv >/dev/null; then
      export UV_CACHE_DIR="$PWD/local/uv-cache"
      if [ ! -x local/preview/bin/python ]; then uv venv --python 3.13 local/preview; fi
      uv pip install --only-binary=:all: --python local/preview/bin/python -r requirements-preview.txt
    else
      python3 -c 'import sys; sys.exit(not (3,11) <= sys.version_info[:2] <= (3,13))' || {
        echo 'Use Python 3.11–3.13 or install uv for optional previews.' >&2; exit 1;
      }
      python3 -m venv local/preview
      local/preview/bin/python -m pip install --only-binary=:all: -r requirements-preview.txt
    fi
    local/preview/bin/python -m dtp.preview --help
    exit 0 ;;
  ""|--offline) ;;
  *) echo "Usage: ./install.sh [--offline | --previews]" >&2; exit 2 ;;
esac
if ! python3 -c 'import sys, sqlite3; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; then
  echo 'Install Python 3.11+ with SQLite, then rerun ./install.sh.' >&2
  if [ "${1:-}" != --offline ] && [ -t 0 ] && command -v brew >/dev/null; then
    printf 'Install Python using Homebrew now? [y/N] '
    read -r answer
    case "$answer" in
      y|Y|yes) brew install python && PATH="$(brew --prefix)/bin:$PATH"; export PATH ;;
      *) exit 1 ;;
    esac
    python3 -c 'import sys, sqlite3; sys.exit(sys.version_info < (3, 11))' || exit 1
  else
    exit 1
  fi
fi
python3 -m dtp setup
if [ "${1:-}" != --offline ] && [ -t 0 ]; then
  if ! command -v npx >/dev/null && command -v brew >/dev/null; then
    printf 'Optional Bambu MCP needs Node with npx. Install Node using Homebrew? [y/N] '
    read -r answer
    case "$answer" in y|Y|yes) brew install node ;; esac
  fi
  python3 -m dtp wizard
fi
python3 -m dtp doctor
printf '\nTry the offline demo with python3 -m dtp demo\nOr open this project and ask: Run the getting-started demo.\nSee QUICKSTART.md for client setup and troubleshooting.\n'
