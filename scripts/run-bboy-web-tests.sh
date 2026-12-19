#!/bin/sh
# Generate the established B-Boy synthetic web fixtures before Node tests.
# Offline only: does not access connected hardware, USB, MIDI or firmware.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$ROOT"

: "${TMPDIR:=/tmp}"
FIXTURE_DIR=$(mktemp -d "${TMPDIR%/}/bboy-web-fixtures.XXXXXXXX")
cleanup() {
    if [ -n "${FIXTURE_DIR:-}" ] && [ -d "$FIXTURE_DIR" ]; then
        rm -rf -- "$FIXTURE_DIR"
    fi
}
trap cleanup EXIT HUP INT TERM

python3 scripts/bboy_web_test_fixture.py "$FIXTURE_DIR/fixture.bboyproj"

# These three paths match .github/workflows/bboy-web.yml exactly.
export BBOY_WEB_FIXTURE="$FIXTURE_DIR/fixture.bboyproj"
export BBOY_WEB_SYNTH_FIXTURE="$FIXTURE_DIR/fixture-synth.bin"
export BBOY_WEB_DRUM_DIR="$FIXTURE_DIR"

test -s "$BBOY_WEB_FIXTURE"
test -s "$BBOY_WEB_SYNTH_FIXTURE"
test -s "$BBOY_WEB_DRUM_DIR/drum-old.raw"
test -s "$BBOY_WEB_DRUM_DIR/drum-old.bbd1"
test -s "$BBOY_WEB_DRUM_DIR/drum-next.bbd1"
test -s "$BBOY_WEB_DRUM_DIR/drum-target.bbdk"

echo "B304: synthetic web project/synth/drum fixtures generated in temporary directory."
echo "Running full Node suite with original fixture environment."
node --test web/tests/*.test.mjs
