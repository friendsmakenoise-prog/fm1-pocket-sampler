# B298 — FM856 Companion complete-project false STOP and real drum lane threshold

**18 December 2026. Companion-only change. No new FWSC or firmware code.**

## Report from real FM856 hardware

The owner installed the B295 independently audited experimental FM-1_856 candidate (FWSC SHA-256 `178024628fdf28d327d434feff31654a76fd7c38181e103614e7b95f9980d4dc`). Web Companion 0.3.32 **identified FM-1_856**, and the owner tested the DrumArpLFO song with live synth/arp plus drums.

Captured display figures (peak diagnostic readings, not continuously measured per-buffer execution):
- Drums engaged: CTL 29, OPS 3088, MIX 2682, TOT 5803, LATE 1, FLIP 6, VPEK 6, footer DUAL CORE. Owner heard audible crackling/distortion.
- Drum lanes cleared: CTL 30, OPS 2251, MIX 2678, TOT 4964, LATE 0, FLIP 0, VPEK 6, footer DUAL CORE. Owner heard **no** crackling. The UI synth-mode caption changed from POLY to CHORD, but arp-triggered note pattern reportedly unchanged; do not assert that all variables were perfectly controlled.
- Re-adding drums one lane at a time, **three drum lanes sound clean and activating the fourth triggers crackling**. No per-lane OPS/MIX/TOT values or exact triggering pad sequence were captured. This is a real hardware observation, not proof of the specific CPU1 scheduling root cause.

The owner later attempted **Save complete project** in Web Companion 0.3.32 for the modified song. The UI said `Complete save stopped: Song changed across capture`, after the prolonged capture/recall flow. Screenshot clearly shows `FM856 connected` / `FM-1_856 identified`. The capture did **not** save a new complete file.

## Confirmed exact source bug — false song mismatch

`web/protocol.mjs` explicitly includes FM856 in its `packedWriteIdentity` policy and `ReadOnlyMidi.captureComplete` reads the physical song at both ends of two complete sound read passes; it throws `Song changed during complete capture` if those records actually differ. `web/archive.mjs` already accepts FM856 sound/source manifests.

But the separate, last-step `web/complete-project.mjs:completeZip` contains a **duplicated static identity allowlist that ends at FM855**. Its single combined `need(identityAllowed && recordsMatch, "Song changed across capture")` throws the song mismatch message **for every FM856 identity** even when physical records are equal. This is fully consistent with the screenshot, but does not by itself prove the original song reads matched. The test result was therefore misleading and is not evidence of corruption.

**B298 fix**: Import and reuse `packedWriteIdentity` from the existing transport module instead of duplicating the version list. Distinctly check (a) supported firmware, (b) required before/after records, and (c) actual record equality. Preserve the strict two-pass bank/pad byte comparison, BBP1 CRC validation, manifest integrity, final ZIP readback and all transactional safety checks. The Web display version increments to **0.3.33** and both FM855 and FM856 shell launchers recognise the updated source. No change to hardware image, firmware identity, project format, or device communication.

New host test `web/tests/fm856-complete-capture.test.mjs` checks that FM855 and FM856 pass identity selection to the real nested BBP1 parser, true differing before/after bytes fail, unknown FM857/994/trailing-character identities fail, and missing reads have a separate message. This is a **negative/control suite**, not a stand-in for a physical end-to-end full project save. The existing FM856 identity and protocol suite is unchanged except for the Web version expectation.

## Run on Mac

Close the existing `localhost:8765` Companion tab or disconnect its MIDI ports, then stop its Terminal HTTP server with Ctrl+C.

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short
git fetch origin
git switch --track origin/feature/b298-fm856-complete-project-capture-fix

node --test web/tests/fm856-complete-capture.test.mjs web/tests/fm856-candidate-readiness.test.mjs web/tests/fm855-owner-trial.test.mjs web/tests/protocol.test.mjs
bash scripts/start-bboy-companion-fm856.sh
```

If B298 already exists, `git switch feature/b298-fm856-complete-project-capture-fix` then `git pull --ff-only origin feature/b298-fm856-complete-project-capture-fix` instead of switching with `--track`.

Open `http://localhost:8765/`, hard-reload (Cmd+Shift+R on Chrome/Edge) and confirm footer `B-BOY / WEB 0.3.33`. Stop transport, wait for all voices/sample tails, make no hardware edits during capture, click **Save complete project** on a throwaway song name. If failure recurs, record the now-specific message verbatim (e.g. `Song changed during complete capture` = true *transport-level* song before/after mismatch; `Song changed across capture` = actual exporter-level record mismatch, both distinct from unsupported firmware). **No sample writes, no firmware reflash, no disabling the capture consistency gate**.

The prior B297 original project backup is already SHA-verified, but the modified 3/4-drum-lane song must be captured again with 0.3.33. Do not overwrite the sole known-good original. The crackling remains OPEN; the Companion false STOP does not explain any audio deadline issue.

## Next physical diagnostic

Once the song is safely backed up, capture per-step peaks for zero, one, two, three and four drum lanes, especially the first crackling 4th lane, with the same FM arp and FX settings. Drums-off screenshot shows MIX barely moved (2682→2678) while OPS fell 3088→2251, but these are asynchronous peak values and not proof of CPU1 workload or the timer source. Avoid assuming "DUAL CORE" caption alone demonstrates successful CPU1 work distribution. Test the exact lane/pad addition for sample voice overlap and CPU0/CPU1 join timing without dropping the six-FM+Bass/drum features.
