#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
export JIELI_TOOLCHAIN="${JIELI_TOOLCHAIN:-$HOME/.jieli/toolchain}"
BUILD="$ROOT/hardware/ac791n/build"
mkdir -p "$BUILD"
SUMMARY="$BUILD/Beta79A_Duck_Profiles_Resource_Summary.txt"
: > "$SUMMARY"
printf 'BETA 7.9A / FM-1_764: SHORT LINK MARKER PROFILES; original memory gates UNCHANGED\n' | tee -a "$SUMMARY"
for profile in tag4 tag3 bounded_tag3; do
    printf '\n--- BB79 DUCK PROFILE: %s ---\n' "$profile" | tee -a "$SUMMARY"
    output="$BUILD/Beta79A_Duck_${profile}_Build.log"
    if BB79_DUCK_PROFILE="$profile" python3 ./scripts/report-beta79a-resources.py 2>&1 | tee "$output"; then
        printf '\nPASS: %s met the firmware memory gate; review-only bundle produced.\n' "$profile" | tee -a "$SUMMARY"
        printf 'UPLOAD: %s\n' "$BUILD/Beta79A_Duck_Review_Bundle.zip" | tee -a "$SUMMARY"
        exit 0
    fi
    if ! grep -Fq 'resource gate remains enforced' "$output"; then
        printf 'STOP: build failed for a reason OTHER than application/RAM/fast-code reserve.\n' | tee -a "$SUMMARY"
        printf 'Upload %s and the profile build log.\n' "$SUMMARY" | tee -a "$SUMMARY"
        exit 1
    fi
    cat "$BUILD/Beta79A_Duck_Resource_Diagnostic.txt" >> "$SUMMARY"
    printf '\n' >> "$SUMMARY"
done
printf '\nSTOP: all three short-marker attempts failed; do not flash or lower any limits.\n' | tee -a "$SUMMARY"
printf 'UPLOAD: %s\n' "$SUMMARY" | tee -a "$SUMMARY"
exit 1
