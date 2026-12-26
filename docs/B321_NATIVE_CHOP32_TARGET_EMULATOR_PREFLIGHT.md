# B321 — PI32v2 native A/B/C chop arithmetic target preflight

**Date:** 26 December 2026  
**Branch:** `feature/b321-native-sample-c-chop32-preflight`  
**Disposition:** full source and actual backup-sample C parity proved on the host. PI32v2 compiled target arithmetic, static code-size evidence and native emulator output **still require the owner Mac JieLi SDK**. **No FWSC, no firmware-flash approval and no hardware write.**

## Why this is the next relevant target experiment

FM857 Synth Performance photos with the same busy project showed Sample C playing: `CTL 40, OPS 2846, MIX 3312, TOT 6203, LATE 566`; Sample C muted: `CTL 39, OPS 2806, MIX 2951, TOT 5798, LATE 0`. User reports turning Sample C's channel level down **does not change the crackling**. The original 44.1kHz/256-frame DMA processing deadline is approximately **5,804 µs**; the observed busy peak exceeded it by 399 µs. Note the photographs' `LATE` and `FLIP` are accumulators; they cannot prove relative event *rates* without matched reset/duration.

In the accepted original source `bb_chop_render_voice` still computes slice interpolation and advances phase when the track is muted, before the channel gain zeros the output. It would be incorrect to skip all C rendering when muted or to remove mixer/filter features. B320 instead has only four per-voice arithmetic substitutions: signed 64-bit sample interpolation, two gain products, and output scaling become **bounded 32-bit unsigned products with identical negative sample flooring**.

**Independent actual-owner-sound replay complete:** extracted the user's verified `Latesttest2` A/B/C `.ulaw` sound data and ran the exact B320 archive's real C reference-versus-optimised voice-state harness on **GCC `-O0/-O2` and Clang `-O0/-O2`** with `-Wall -Wextra -Werror -fsanitize=undefined`. Every one of the **14,976 real-slice scenarios ×36 frames** and the **1.5 million random/extreme arithmetic cases** passed per compiler, with zero mismatched samples or voice states. Private sample audio is not committed to GitHub or embedded into B321.

## Exact immutable inputs

- Accepted original B313 archive: SHA-256 `80fc4c09781ddcecd542e3aeaadb45b7210f84951f598c679b49ef4d2fad9a32`.
- Original B313 PI32v2 native ELF: `78068c3a0225ba53da98821c29b93b6fedec51aacd9d4f84e54576b4e0524fe6`.
- Original B313 raw main program source: `87a9d81c7df1a3d89ae649ae05734170b3250459db2dae573aae40a45c8aad98`.
- Independently host-proven B320 patched main source: `655167c2424427cb0f87b7b68c80635b1eb15864c2917c3211eacff05ea752dc`.
- Exact original host-accepted B320 arithmetic header (1,050 bytes): `8746558d411d8cafa70ec899ea184f0854e9209b93ed7d61dd70648aa918cd3d`.
- Pre-existing B313 reference `bb_chop_render_voice`: **434 PI32v2 `.text` bytes / 131 disassembled instructions**. Target function sizes are static evidence and are **not CPU instruction-cycle counts**.

## B321 implementation / fail-closed gates

`scripts/beta321_native_chop32_target_preflight_review.py` **reuses the entire already accepted B313 target build**, including its exact pinned B307/B308/B312/B288 inputs and host handoff tests:

1. Authenticate the original B313 owner ELF, native program, entire ZIP, nine-case emulator receipt, 64-byte CPU1 mailbox, 3,072-byte stack, 20-byte transport link, extra 20B diagnostic BSS and **5,856 bytes static RAM remaining**. Verify original voice function is exactly 434 target bytes.
2. During the original B313 native source-staging step, apply only `b320.patch(main_b300.c)` and the exact 1,050B header. The patch is **reversible byte-for-byte** against the original source and leaves FM, CPU1 drums/worker, phase accumulator, filters, loop/reverse, sample A/B/C banks and user mixer controls unchanged.
3. Compile and link the *entire CPU0/CPU1 app* with the real JieLi PI32v2 toolchain; pass B313's immutable mailbox/stack/link/BSS gates, then recompile and rebase both original filter and AUTO overlays, with **exactly nine approved call sites**.
4. Extract **old/new actual PI32v2 function sizes and instruction counts** from target symbol tables/disassembly. Report `b321_native_size_proxy_improved` and `b321_native_instruction_count_proxy_improved` as *static proxies only*. The result makes no claim about measured execution cycles, audio deadline or clipping.
5. Replay the real nine-case dual-core emulator, including the digest-fault path. First require parity with the original B308 B307 reference, then **independently compare all nine cases × five musical hash fields against the accepted B313 emulator archive**. The digest-fault case must retain `first_failure=6`.
6. Return PASS only after **native compile + original 64-byte CPU1 mailbox/20-byte link + full 9/9 parity/45 hashes**. Else emit STOP, compiler logs and a review ZIP. **No firmware wrapper, no Companion change, no flash approval.**

### Exact one-shot Mac native preflight (after CI)

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git fetch origin
git switch feature/b321-native-sample-c-chop32-preflight 2>/dev/null || git switch --track origin/feature/b321-native-sample-c-chop32-preflight
git pull --ff-only origin feature/b321-native-sample-c-chop32-preflight
python3 -m py_compile scripts/beta321_native_chop32_target_preflight_review.py && python3 -m unittest discover -s tests -p 'test_beta321*.py' -q && python3 scripts/beta321_native_chop32_target_preflight_review.py
```

Expected artifact (PASS or STOP): `B321_PI32V2_CHOP32_NATIVE_NINE_CASE_REVIEW_ONLY.zip`. The B313 script still handles old input switches (`--b307-zip`, `--b308-zip`, `--b312-zip`, `--b288-zip`); B321 additionally accepts `--b313-zip` if necessary. Source tests alone are not a PI32v2 result.

## What remains AFTER an offline native PASS

The original B308 nine-case emulator is principally an audio/state regression suite with drum retrigger/digest-fault examples, **not a calibrated performance benchmark for the actual user Sample C workload**. A compiled `bb_chop_render_voice` static reduction may be promising but it cannot prove the result will finish inside 5,804 µs on the hardware. A further sample-C-active CPU timing probe or a separately approved FM858/B322 trial must compare **matched playback duration and reset**; sample C muted vs playing, reduced/original volume, Legacy/other filters, `TOT/MIX/LATE/FLIP`, raw `C0HX` peak and audible crackling.

Even if all hashes match, **never flash the B321 review binary**. An independently audited new firmware wrapper must protect original FM857's non-FF executable suffix and current user NOR banks, and must meet the existing FM857 rollback, two verified complete-project backups and Companion FM858 compatibility requirements. No consent to flash has been granted.
