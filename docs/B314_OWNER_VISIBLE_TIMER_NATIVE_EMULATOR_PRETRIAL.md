# B314 — owner-visible CPU0 voice TIMER, offline native/emulator pretrial

**Status:** review only; independent native/emulator results pending Mac run. **FM857 stays installed.** No FWSC, hardware write or Companion update.

## Design choice: reuse the accepted B313 native program

B313's exact owner ZIP has SHA-256 `80fc4c09781ddcecd542e3aeaadb45b7210f84951f598c679b49ef4d2fad9a32`. It contains a native PI32v2 CPU0/CPU1 program already accepted as **57/57 host cases, 9/9 dual-core emulator cases, correct 64-byte mailbox address `0x01c1db40`, 20-byte `link` at `0x01c1e8f8`, and 5,856 bytes free static RAM**. This B314 run does **not** recompile or modify that CPU0/CPU1 parent or add diagnostic globals.

Instead it independently links **only** the display AUTO overlay (`b265_live.c`) and the unchanged filter overlay (`b271_fast.c`) against exact pinned B313 symbols, rebases both overlays after the original parent, and repatches the **same original nine** documented call instructions. It rejects changes to any parent byte outside those nine call windows. The B313 TIMER instrumentation, producer and its original 20-byte diagnostic BSS remain intact. This is substantially less intrusive than introducing another new memory layout.

## What appears on the FM-1 (only after an audited future hardware build)

On **SYNTH → PERFORMANCE** (`ARP`), bottom row, the historical B313 HPEK intercept is repurposed as:

| Position | Diagnostic text |
|---|---|
| x75, y220 | `C0PK` — CPU0 first-FM-voice peak TIMER ticks |
| x114, y220 | 5-digit raw tick count, `-----` before first counted voice, `OVER!` above 99,999 |
| x144, y220 | Original **FMUS** label restored |
| x185, y220 | Original **FMUS** numeric value restored |

Other unchanged diagnostics: VPEK, CTL, OPS, MIX, TOT, LATE, FLIP. Musical synth/bass/sequencer, 16 drums and filter characters are untouched. The original **HPEK** field is temporarily displaced on this *diagnostic* build; no physical production UI redesign is claimed.

If CPU1 is no longer running, the label shows the original `SING`, `FLASH`, `WORK`, `AUDIO` or `POWER` state; if `WORK`, the five-digit field becomes the original reason code. Status is never disguised as an FM timing value.

The number is a **boot-lifetime maximum**, not a calibrated microsecond value and not the CPU1 worker time. For comparable A/B tests, power-cycle and run the identical passage before recording the peak. B313 counts the first voice **only when a CPU1 batch was submitted**; with no live dual-core jobs, `-----` is expected, not a firmware defect. `OVER!` is an over-range warning, not `99999` falsely presented as the real measurement.

## Bounded, read-only display update

The accepted B265 footer-refresh hook already runs **after** `bb_audio_service`, with IRQs restored, only when the performance page is visible and no LCD strip is in progress or dirty. The new policy packs a 3-bit state and the top 12 bits of the existing 32-bit TIMER into the previously CPU0-owned `b228_mb.pad0[5]` `DISPLAYED` word. It requests only the existing two footer strips when state changes or when 24 TIMER phase units have elapsed with at least one counted FM voice. This is nominally **~1.05 seconds at the inferred 24 MHz TIMER rate** and remains wrap-safe. The actual hardware clock/calibration is pending, so do not assume exact seconds.

There are **no new interrupt handlers, audio DSP operations, USB messages, CPU1 mailbox/control writes or RAM variables**. Peak-value formatting happens only during LCD rendering. The five-digit formatter uses bounded subtraction rather than a target software division library.

## Mac offline acceptance

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git fetch origin
git switch feature/b314-owner-visible-timer-pretrial 2>/dev/null || \
git switch --track origin/feature/b314-owner-visible-timer-pretrial
git pull --ff-only origin feature/b314-owner-visible-timer-pretrial

python3 -m py_compile scripts/beta314_owner_visible_timer_pretrial_review.py && \
python3 -m unittest discover -s tests -p 'test_beta314*.py' -q && \
python3 scripts/beta314_owner_visible_timer_pretrial_review.py
```

Requires SHA-pinned original B313 owner ZIP and historical B307 reference (these remain in the owner's Mac build workspace). Use `--b313-zip /exact/path` and/or `--b307-zip /exact/path` if relocated. Expected generated archive:

`B314_OWNER_VISIBLE_TIMER_NATIVE_EMULATOR_REVIEW_ONLY.zip`

The runner validates the exact B313 native ELF/program/archive, symbol and mailbox geometry; source-level inverse equivalence of display source, original alias map and no AUTO/filter overlay RAM; protects flash gap and nine PI32v2 call windows; runs the **actual nine-case dual-core emulator** with B313 as matching reference and compares five audio/voice/drum/gain/state hash fields. It emits a STOP receipt and review ZIP on failure.

Mac/Linux CI can independently check the C formatter, wraparound timing policy and exact FMUS footer pass-through, but those host tests do **not** prove the native overlays or physical playback.

## Physical-trial blocking conditions

This is still **not** permission to flash. Before a new candidate build, B314 needs an independently audited full receipt with `guards_pass=true`, `emulator_cases_passed=9`, original parent unchanged, all nine hooks exact, sound bank/flash margin acceptable and no unplanned new RAM.

Then a **separately approved** FM-1 firmware package must pass exact identity/UFW/JLFS/SFC CRC, protected sound/NOR, VM/journal and owner backup/rollback checks. Existing FM857 SHA `dbad28f39c761d91a1595b673f323ad6c08b79b64fac119410ba2596c63ea5c2` and FM854 historical rollback SHA `6b44f4304ed31d7a8024b2257e977aad52a802a573ef1cafbd2a39fc12142baf` come from the earlier B305 independently audited files, **not** from the currently customised samples.

The first physical trial should compare FM857 and the separately approved diagnostic build on the **same** busy project with Sample C muted/unmuted, original/reduced mixer levels, Legacy/demanding filters, and repeat pad bursts. Log `C0PK`, `FMUS`, `TOT`, `LATE`, `FLIP` and audible distortion. Do not call amplitude clipping a CPU scheduling failure without separating signal level from deadline behaviour. **Adaptive overlap remains disabled at WCET=0** until real worst-case timing and join reserve have been measured.

**B314 itself generates no firmware image, has no device access and must never be installed.**
