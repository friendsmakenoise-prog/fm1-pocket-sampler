# B276 — FM854-behaviour dual-core drum integration, native review only

**Owner intent:** extend the working FM854 dual-core synthesis engine by doing the detached 16-voice drum render on CPU1 during the existing 64-frame FM worker job. Preserve the automatic musical-action CPU1 launch from FM851 and the bit-exact resonant fast path from FM854. Do not ship a flashable file until independent native review and an emulator/physical scheduling gate.

## What B276 really is

This is **not** a byte-for-byte alteration of the flashed FM854 app. The B275 native ELF was compiled from the pinned FM846/B254 source with the drum worker integrated, so it replaces parts of the base application (including moving call-site addresses and static RAM symbols). B276 takes that *full native linked app* and **rebuilds** the two later, known-working firmware overlays with newly mapped addresses:

1. The B265 FM851 automatic musical-action CPU1 activation, flash/audio retirement interlocks, power checks, and simplified DUAL CORE footer. The auto-core overlay is compiled from the original B265 source against **B275 symbols**, not the old FM846 addresses.
2. The B271 FM854 bit-exact resonant steady-state filter fast path. It is compiled against the **B275 `b237_run`** entry point; wet/dry transitions and mode changes use the original linked filter.

All eight auto-core and one filter hook instructions are checked for exact old targets, then replaced with native `call` encodings to the new overlay addresses. The existing load sections (`.text`, `.ram_text`, `.data`) must otherwise remain byte-for-byte unchanged. Overlay `.bss`, `.data`, and hidden RAM sections are rejected. The only source binary change is nine call sites plus appended XIP overlay code; the B275 drum work is already inside the parent ELF.

The original FM854 `.fwsc` is SHA-pinned for provenance. **This is semantic porting of its auto-core + filter behaviour**, not a proof of full binary or physical equivalence to FM854. The test and approval process must explicitly account for that difference.

## Verified before distribution

- B275 full native ELF SHA-256 `badce59c89261a1ec44de4e580cd9beb5c76f2660e642ce75bfffe5a1020e164`; static RAM free **3,428 B** (356 B above the 3,072 B reserve).
- B275 baseline application reconstructed from ELF: **200,908 B**. Original XIP load and RAM load/data sections individually checked.
- CPU1 `b251_compute` contains a call to the actual native `b275_worker`; normal activation is still an external integration concern.
- Nine original `call` instructions checked against the B275 linked ELF, including four precise footer call sites and the *only* `b237_run` call.
- B265 automatic-core overlay originally native reviewed; B271 filter fast path originally native reviewed. Headers for the coefficient/filter ABI match byte-for-byte.
- Original B275 host sanitizer replay: **1,280,000 exact frames**, 20,000 randomized blocks, 2,858 simulated worker fallbacks.
- Original B271 host sanitizer replay: **1,032,192 exact output/state comparisons** and 2,000,029 saturation/residual comparisons.
- All patch dependencies, the parent ELF and FM854 firmware are SHA-256 pinned and included in the distribution.

## Build on the Mac

```sh
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
unzip -o "$HOME/Downloads/B276_FM854_Dual_Core_Drum_Rebase_Native_Patch.zip"
python3 scripts/beta276_fm854_drum_rebase_review.py
```

Upload `B276_FM854_DUAL_CORE_DRUM_NATIVE_REVIEW_ONLY.zip` from the printed `UPLOAD:` location. The runner includes its diagnostic log and `STOP` receipt even if the compiler/linker fails. It does not create an FWSC or access the device. Optional preliminary dry run: `python3 scripts/beta276_fm854_drum_rebase_review.py --preflight-only` (this proves only source, ZIP and hook geometry, **not** native rebase).

## Unresolved gates / known bugs

- **Real native compilation and link of B276 auto-core + filter overlays** has not yet happened. The owner runs the pinned native toolchain on macOS/Docker.
- **CPU1 timer**: 1 ms per job and 5 ms cumulative half cap remain unchanged. Added drum work might cause fallback rather than saving time. Never raise these limits without instrumentation and independent review.
- **CPU1 safety**: worker stack high-water, cache/memory coherency, flash interlocks, digest visibility, mailbox ack ordering, exact fallback and per-half-bus ownership need emulation/native audit before a flash trial.
- **Filter setting persists? NO.** Source resets `bb241_target` to zero in `bb237_reset`; no backed-up filter-character setting has been added in B276. It remains a separate next usable firmware requirement. No new flash writes were introduced.
- **Post-export PLAY reset** in dual-core mode remains an acknowledged deferred bug; do not interpret it as fixed. Workaround is power-cycle/reload the saved project.
- **Audio fidelity and CPU scheduling are not physically verified**. There is no measured TOT/MIX improvement, and there is no authorization to flash.

If native compile succeeds, perform instruction/call-graph review and RAM/stack constraints, then emulate dispatch/fallback. Only then consider packaging a separate, explicitly approved FM855 hardware experiment from this candidate.
