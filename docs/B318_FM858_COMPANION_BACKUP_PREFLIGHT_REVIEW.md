# B318 — FM858 offline Companion readiness, backup and rollback boundary

**Date:** 24 December 2026. **Status: source/fixture review only; no real FM858 hardware acceptance, no flash authorization.**

B317 independently verified a distinct FM858 **699,956-byte** firmware image, SHA-256 `9adec1c0e9fba31ba700a2ec035b5f879e739152c6f2cbfda3e8bef076a45a57`. Its 185,128-byte CPU0 TIMER diagnostic app fits **52 bytes below the exact original FM857 executable boundary**, retains 64-byte CPU1 mailbox/20-byte transport and passes 9/9 original dual-core emulator cases with 45/45 musical hashes. Its encrypted SFC/JLFS/UFW wrapper and protected-sector comparison against the **saved FM857 firmware file** passed an independent decoder.

**This does not prove the user's current physical custom NOR sound banks, project save journal, real-time audio deadline or Companion transfers.** FM857 is still installed.

B318 adds only the exact `FM-1_858` identity to the existing **B-Boy Web Companion 0.3.36**, preserving FM855–857 exact allowlists. Unknown later firmware including FM859, malformed suffix identities, and FM831-only recorded sampler-gate capability remain rejected. It preserves all existing read-only identity/CRC/double-read physical capture and manually confirmed packed sample/DX7/drum/song restore pathways; there is no firmware-flash facility.

The original Web application retains the single `localhost:8765` endpoint and no-cache headers. The dedicated review launcher is `sh scripts/start-bboy-companion-fm858.sh`. Switching branches/updating the repo **does not** update an already running Web server or firmware. Do not restart Companion solely for this offline source acceptance.

Offline tests: from the GitHub branch, `sh scripts/run-bboy-web-tests.sh` generates independent synthetic project/drum/DX7 fixtures, then runs the **whole existing Node suite** plus new FM858 tests. New tests cover exact identity allowlists, FM831-only gates, complete-project before/after song snapshot consistency, 76,800-byte Sample C backup, all 56 drum-sector CRCs and rejection of unknown newer identities. These do not contact a MIDI device and are not a substitute for a real FM858 USB/MIDI test after installation.

## Pre-hardware safeguards remain mandatory

1. While FM857 is still installed, perform **two complete-project captures** using the already working Companion, each with before/after song snapshot and full A/B/C, DX7/Bass and drums. Compare their SHA-256 component hashes and successfully open/reparse both. Preserve separately any current FM857 *physical* NOR region readback and the user's last trusted projects/sound files.
2. Verify **exact preserved FM857 image** SHA `dbad28f39c761d91a1595b673f323ad6c08b79b64fac119410ba2596c63ea5c2` is available for rollback; `FM854` backup `6b44f4304ed31d7a8024b2257e977aad52a802a573ef1cafbd2a39fc12142baf` is a historical alternative, not a substitute for current sounds/project backups. Clarify manufacturer VM overlap with experimental journal and power-loss recovery.
3. Obtain explicit owner authorization for that **specific immutable FM858 FWSC SHA**. **No automatic firmware install, no owner flash instruction from this PR or review-only ZIP.**
4. A future controlled physical diagnostic trial must confirm actual on-screen `C0HX` raw TIMER peak behaviour, real refresh rate, project sound restoration under FM858, and identical-project FMUS/TOT/LATE/FLIP/CPU0 peak measurements. Test Sample C muted/unmuted and reduced/original mixer levels to separate sum clipping from DSP deadline crackle.

**B318 is an integration review, not a standalone new app. Running firmware stays FM857, Companion 0.3.35 on its current server stays unchanged unless explicitly relaunched.**
