# B314 hardware diagnostic: trial card prepared ahead of time

**Not a flashing approval.** First require B313 native/emulator full PASS, independently audited firmware packaging, backup verification and explicit owner approval of the exact image. Installed firmware remains **FM857**; Companion Web 0.3.35 and Sample C restore are confirmed working.

## Exact historical rollback references

- **B305 independently audited FM857 firmware file:** SHA-256 `dbad28f39c761d91a1595b673f323ad6c08b79b64fac119410ba2596c63ea5c2` (699,956 bytes). Verify the exact saved file with `shasum -a 256`; do not assume its protected sound sectors match the unit's current customised banks.
- **B305 independently audited FM854 rollback file:** SHA-256 `6b44f4304ed31d7a8024b2257e977aad52a802a573ef1cafbd2a39fc12142baf`. This is a historical rollback **program** reference, not a backup of the currently installed custom samples, journal and project.
- Authority: `docs/BETA305_FM857_INDEPENDENT_OFFLINE_BINARY_AUDIT.md`. Neither filename nor old SHA proves the present device contents; check the exact candidate and rollback image files again on Mac.

## Required before any new flash

1. Re-open and independently verify **two complete project captures**, all A/B/C, drum and synth/bass bank backups, and song snapshot. Restore is not assumed proven solely by archive presence.
2. Require B313 `receipt.json` with `guards_pass=true`, `native_compiled=true`, `emulator_cases_passed=9`, `original_20_byte_transport_link=true`, all nine call sites present and full musical audio/state hash parity.
3. Create a **separate** firmware packaging candidate only after review. Audit all UFW/SFC/JLFS headers, CRCs, identity changes, boot/update resources, ROM sound banks, VM, project journal, RAM/stack reserve and protected flash. Never flash any `.elf`, `.bin` or `REVIEW_ONLY` ZIP directly.
4. Record the precise current firmware, candidate and rollback hashes, complete backup paths, transport idle/USB/power state and rollback procedure before attempting hardware.

## Reproducible audio-performance comparison

Use the same high-load musical project, tempo, drums, held notes, output level, filters and sequencer state for the **FM857 baseline** and any subsequently approved diagnostic firmware. Log `TOT`, `FMUS`, `LATE`, `FLIP`, selected filter and audible distortion.

| Case | Conditions | Purpose |
|---|---|---|
| A | Project running; Sample C muted; Legacy filter | Existing render baseline |
| B | A plus Sample C at original gain | New sample's combined signal/load |
| C | B with Sample C and bus gains reduced | Separate amplitude clipping from workload |
| D | B with preferred demanding filter, unchanged musical features | Filter CPU demand |
| E | D with 4-pad and 16-pad retrigger bursts | Detached drum deadline pressure |
| F | B with FM synth quiet, then multiple sustained FM keys | FM voice headroom |

Reducing gain clearing distortion while `TOT/FMUS` remain similar suggests signal overload. Distortion persisting at lower gain while `LATE/FLIP` rise supports deadline pressure. Both can coexist. No single peak proves causation.

## Stop and rollback

**STOP** for missing sound/project, unusual UI, firmware identity mismatch, persistent new `LATE/FLIP` events, severe clipping or failed restore verification. Do not issue blind retries after a bank-write BEGIN. Use an independently verified prior firmware, restore **current** sounds/projects from separate backups, confirm power-cycle, reload and pad operation.

The first B313/B314 diagnostic retains **second-voice WCET=0**: adaptive overlap is disabled. On-target TIMER values and profiling overhead must be observed before any bounded two-voice scheduling can be safely activated. No feature removals or silent Legacy filter substitution.
