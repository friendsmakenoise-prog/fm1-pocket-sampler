# B281 — FM855 owner-approved hardware trial and Companion restore

Date: 17 December 2026. Owner explicitly approved a **controlled experimental flash** of only the exact FM855 B277 image SHA-256 `1967d6ceeeb04f4a0b861ee5404e76d9ff70291d60ff0d330a875422ebba800e`. The original firmware artifact had the review-only name before owner approval. This does **not** approve any modified binary or guarantee stability. FM854 exact rollback SHA-256 `6b44f4304ed31d7a8024b2257e977aad52a802a573ef1cafbd2a39fc12142baf`.

## Before any flash

1. On running FM854, save/verify a separate complete .bboyproj project with song, A/B/C, DX7/Bass and 16 pads; keep the original file outside the project repository. Do not overwrite the only backup. Owner's previous complete projects were reviewed separately; their archived member hashes passed, but this is not proof that the current device matches them.
2. Note baseline under identical project/voice/FX/filter conditions: CTL, OPS, MIX, TOT, LATE, FLIP, audible glitching and CPU1 indicators. Record a reboot-and-load result. Keep stable power.
3. Inspect B280 PASS archive, the two firmware checksums and rollback location. The B280 receipt intentionally says `flash_approved:false` because this is an *offline generator safety state*; explicit owner approval occurred in the subsequent conversation.
4. Install *only* the byte-pinned FM855 candidate through the same established vendor firmware-update procedure used for FM854. Web Companion is not a firmware flasher. Stop and report a checksum mismatch or unexpected identity. Do not flash the rollback unless necessary.

## Companion 0.3.31 — restore and verify

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git switch feature/fm831-gates-stretch-209
git pull --ff-only origin feature/fm831-gates-stretch-209
node --test web/tests/fm855-owner-trial.test.mjs web/tests/protocol.test.mjs web/tests/gate-stretch.test.mjs
bash scripts/start-bboy-companion-fm855.sh
```

Open `http://localhost:8765/` in desktop Chrome or Edge; close any other Companion instance and grant Web MIDI permission. Select matching FM-1 input/output, click **Connect & identify**; firmware must read exactly `FM-1_855`. Keep transport stopped and do not press PLAY, trigger drum pads/notes, or perform onboard SAVE while transferring. The FM855 CPU1 automatic path may be activated by audio activity.

Choose **Library** → **Choose library folder** (or reconnect saved library); on **Projects**, select the complete backup or **Or open a project file**. Select **Verify banks**, then **Compare with FM-1** if desired. Choose **Restore changed project sounds** only if actual bank/pad differences require it. The existing guarded method backs up old occupied samples, requires physical SELECT+HOME confirmation per write, checks physical CRC/readback, and preserves recovery files. Unknown is not assumed blank. A full drum-bank read and pad-specific changes are checked. Any name-only drum difference may stop *before* any write; report rather than bypass. A drum-restore recovery warning means leave power and USB connected; no reboot until recovery is assessed.

On verified success, **reboot**, reconnect/re-identify and verify banks, then use **Recall song** to load the RAM snapshot, followed by onboard **SAVE** if persistence is wanted. Avoid transfers, SAVE or export during the benchmark; known post-export PLAY reset persists. Filter character is not persistent across reboot.

If existing sounds survived the firmware installation, CRC comparison will identify no-op banks and no reupload should be necessary. A complete project restore has not yet been tested on physical FM855; do not confuse host regression PASS with hardware parity.

## Benchmark and rollback

Record FM855 versus FM854 at 4/16 drums, single and multiple FM notes, resonant filter and delay, plus 16-drum density. Capture CTL/OPS/MIX/TOT/LATE/FLIP, audible artifacts, CPU1 activation and worker/ACK indications if exposed. Pause immediately on crash, display lockup, sound corruption or sustained regression. Revert to the exact FM854 rollback under the established firmware-update procedure if needed, then compare/restore sounds from the saved complete backup if necessary. B278 emulator parity confirms only functional DSP equivalence, not 1ms CPU1 deadline/5ms half-buffer hardware timing.
