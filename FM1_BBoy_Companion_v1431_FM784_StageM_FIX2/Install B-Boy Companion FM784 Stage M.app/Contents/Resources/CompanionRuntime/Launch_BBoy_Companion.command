#!/bin/zsh
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
exec "$HERE/B-Boy Companion.app/Contents/MacOS/BBoyCompanion" "$@"
