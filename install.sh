#!/bin/sh
set -eu
cd "$(dirname "$0")"
umask 077
python=python3

check_python() {
  "$python" -c 'import sys, sqlite3; sys.exit(sys.version_info < (3, 12))' 2>/dev/null
}
if ! check_python; then
  for python in python3.15 python3.14 python3.13 python3.12; do
    if check_python; then break; fi
  done
fi
if ! check_python; then
  echo 'Install Python 3.12 or newer with SQLite, then rerun ./install.sh.' >&2
  if [ "$#" -eq 0 ] && [ -t 0 ] && command -v brew >/dev/null; then
    printf 'Install Python 3.15 using Homebrew now? [y/N] '
    read -r answer
    case "$answer" in
      y|Y|yes) brew install python@3.15; python="$(brew --prefix python@3.15)/bin/python3.15" ;;
      *) exit 1 ;;
    esac
    check_python || exit 1
  else
    exit 1
  fi
fi
case "${1:-}" in
  --previews|--engineering)
    if [ "$#" -ne 1 ]; then echo 'Run the installer from the intended workspace.' >&2; exit 2; fi
    if [ -L local ] || [ -L local/preview-env ]; then echo "Use a local preview environment." >&2; exit 1; fi
    mode="$1"
    set -- -r requirements-preview.txt
    if [ "$mode" = --engineering ]; then set -- "$@" -r dtp/requirements-engineering.txt; fi
    mkdir -p local
    if command -v uv >/dev/null; then
      export UV_CACHE_DIR="$PWD/local/uv-cache"
      if [ ! -x local/preview-env/bin/python ]; then uv venv --python "$(command -v "$python")" local/preview-env; fi
      uv pip install --only-binary=:all: --python local/preview-env/bin/python "$@"
    else
      "$python" -m venv local/preview-env
      local/preview-env/bin/python -m pip install --only-binary=:all: "$@"
    fi
    if [ "$mode" = --engineering ]; then
      local/preview-env/bin/python -c 'import trimesh, scipy.sparse.csgraph, manifold3d'
    fi
    local/preview-env/bin/python -m dtp.preview --help
    exit 0 ;;
esac
if [ "$#" -eq 1 ] && [ "$1" = --offline ]; then
  "$python" -m dtp setup
  "$python" -m dtp doctor
  echo 'Start a first job with python3 workflow.py init NAME'
  exit 0
fi
if [ "$#" -eq 0 ] && [ -t 0 ] && ! command -v npx >/dev/null && command -v brew >/dev/null; then
  printf 'Optional Bambu MCP needs Node with npx. Install Node using Homebrew? [y/N] '
  read -r answer
  case "$answer" in y|Y|yes) brew install node ;; esac
fi
if [ -f system/.release.json ]; then
  if [ "$#" -ne 0 ]; then echo 'Run updates or rollback from the development checkout.' >&2; exit 2; fi
  exec "$python" -m dtp wizard
fi
exec "$python" workspace.py "$@"
