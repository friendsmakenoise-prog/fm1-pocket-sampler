# B317 owner archive — independent FM858 firmware and emulator acceptance

**Audit date:** 24 December 2026  
**Owner ZIP:** `B317_HEX_TIMER_COMPACT_FM858_FWSC_REVIEW_ONLY.zip`  
**Exact full archive SHA-256:** `ae46fa6a1023eff0420dd4070ce8709cdb5670175b4363454802526c56124ae5`  
**Disposition:** **PASS — independent offline native/emulator/UFW/SFC/JLFS/firmware-wrapper validation. REVIEW ONLY. DO NOT FLASH.** No physical TIMER reading or audio crackle-fix claim.

## Independent findings using the *actual uploaded bytes*

The ZIP has **70 unique members**, all CRC-clean, with original parent and rollback firmware, three compiled display variants and an exact FM858 FWSC.

| Item | SHA-256 / bytes |
| --- | --- |
| Review-only FM858 FWSC `FM858_B317_HEX_TIMER_REVIEW_ONLY_DO_NOT_FLASH.fwsc` | **`9adec1c0e9fba31ba700a2ec035b5f879e739152c6f2cbfda3e8bef076a45a57`**, **699,956 B** |
| Original saved FM857 FWSC included in ZIP | `dbad28f39c761d91a1595b673f323ad6c08b79b64fac119410ba2596c63ea5c2`, 699,956 B |
| Historical FM854 rollback included in ZIP | `6b44f4304ed31d7a8024b2257e977aad52a802a573ef1cafbd2a39fc12142baf`, 699,956 B |
| Unlabelled compact FM858 native app | `67729a30b2313c0401e0e22cc3a1a7cc8f342034ab891f7cf5d9a268e36502f2`, **185,128 B** |
| Original B313 native CPU0/CPU1 parent | `e615a4f60435548b6190b8148f862c2cace57a1dd7e71317c983540ad9c8079e`, **182,360 B**, unchanged |

The first two variants STOPped on program size (185,248 B, 185,228 B); the third `oz_hex_directfmus_launch` passed **185,128 B**, **52 B below the exact original FM857 185,180-byte code boundary**, 240 B smaller than B314's decimal display. The 188-byte region previously blocking B315 has **141 non-FF bytes**, and **all remain unchanged**.

## Native code, 20-byte CPU1 protocol and CALL safety

- The accepted 182,360-byte B313 native CPU0/CPU1 parent is SHA-identical. Therefore the previously verified 64-byte CPU1 mailbox at `0x01C1DB40`, 3,072-byte CPU1 stack, 20-byte `link` and 5,856 static RAM bytes are unchanged. The B317 image does **not** independently recompile that main ELF; it rebases only the AUTO-display and original resonant filter overlay.
- Independently compared all 182,360 parent bytes: **only 21 bytes differ, strictly inside the nine approved original four-byte CALL windows**. There are **no differences outside those locations**.
- Re-encoded all nine real PI32v2 relative CALL opcodes using the documented signed halfword-relative displacement `(destination - pc - 4)/2`; every opcode agrees with the candidate bytes **and** its independently linked symbol destination. Seven calls redirect to new overlays. The original two FMUS draws at `0x0200B796` and `0x0200B7AA` remain exact original calls to `bb903_text` at `0x020090E2`. The nine-hook manifest was checked against physical bytes.
- Actual PI32v2 ELF sections: AUTO overlay **2,540 bytes of executable-only `.text`**; filter overlay **228 bytes executable-only `.text`**. Both contain **no new allocatable data/BSS**, preserving the original B313 RAM budget.
- Exact source diff from accepted B314 `b265_live.c`: **only** the `launch()` `noinline` attribute and the UI footer itself changed. No synth, drum, audio processing, filter-coefficient, CPU1, USB or NOR code was modified. The new five-digit display reads exact **raw hexadecimal TIMER ticks** labelled `C0HX`, not decimal or calibrated microseconds.

## Emulator proof (recomputed across four evidence archives)

- Opened the actual B317 inner dual-core emulator ZIP, verified CRC and nine successful case logs, and recomputed SHA-256 for **every one of the nine execution logs**. All 9 success flags and exit statuses are valid, no case exhausted its trace budget. The digest-fault scenario retains `first_failure=6`.
- Independently compared five state/audio fields for all nine cases — **45/45 bit-exact** — with the matched hash table and the actual **B308 B307-reference, B313 and B314** emulator ZIPs. These were all available as separate files, rather than trusting the B317 receipt's parity assertion.
- Independently compiled the **actual B317 telemetry header** twice with strict `-Werror`, once with UBSan and once at `-O0`; executed both to verify **all 1,048,576 possible 20-bit hex readings**, all **4,096** TIMER phase wrap positions, invalid/no-data and overrange markers. No compiler/undefined-behaviour failures.

## Firmware decode/CRC/protection proof — independent Python decoder

Without importing the B315/B317 packaging routines:

1. Independently decoded the original saved FM857, generated FM858 and historical FM854 outer 20 marker frames, eight UFW members, 64-byte UFW header, 8×80-byte UFW directory, 0x93000-byte encrypted flash body, SFC 32-byte rolling XOR blocks and seven 32-byte JLFS descriptors.
2. Independently validated each outer product identity, UFW header/list CRC, relevant member CRCs, JLFS row header CRCs and both **complete inner app and app-area CRCs**. All PASS. Decoded application program contains precisely **two `FM-1_858`** markers, and its 185,128 bytes equal B317's SHA-pinned native program after exact 8-byte marker rewrites.
3. FM857 vs FM858 plaintext flash differs at **164,150 byte positions total**: **164,142** in the approved 185,128-byte executable prefix and **eight** in the two JLFS CRC/header words. **Zero** bytes outside those permitted locations changed.
4. Protected boot/prefix region `0x0000…0x3FFF`, **all seven non-flash UFW member records and bytes**, other **five** JLFS descriptor records, the **entire 396,436-byte suffix after FM858's native program**, all original FM857 occupied suffix bytes and sectors `0x5A000…0x93000` are byte-identical. Protected bank gap: **166,840 bytes**. Even the original FM857's **52-byte tail within its previous code boundary** is retained.
5. Negative altered-file probes at outer product identity, encrypted UFW header, encrypted flash data and terminal UFW member were all rejected by the same independent structure/CRC parser.

**Source CI:** Head B317 source/portable C workflow passed macOS and Linux (<https://github.com/friendsmakenoise-prog/fm1-pocket-sampler/actions/runs/51600138173>). An inherited B316 workflow was marked failed because its macOS job was **cancelled**, while Ubuntu passed; do not report that inherited workflow as a source-code assertion failure or a CI PASS.

## Hardware trial still BLOCKED

- **Current-device customised NOR audio and project journal are NOT proven byte-identical to the saved FM857 firmware wrapper.** This is a comparison with the supplied historical firmware, not live on-device readback. Owner's Sample C/current drums/DX7 and projects must be backed up and recovery-verified separately before firmware installation.
- **Companion Web 0.3.35 has not been independently approved for `FM-1_858`**. Preserve explicit unsupported identity and write gates until complete-project double-read backups, A/B/C, DX7 and drum transport tests pass. Do not flash before that integration is verified.
- Firmware wrapper may interact with manufacturer's VM region overlapping the experimental B-Boy project journal. A separate preflash backup and rollback rehearsal/check is mandatory; retaining a historical FM854 `.fwsc` is not a backup of live custom projects.
- B317's physical CPU0 TIMER frequency, heavy-load audio deadline, and Sample C distortion have **not** been measured. Adaptive second FM voice remains fail-closed (`WCET=0`), with no scheduling feature claimed active.
- The **FM858 FWSC itself is real**, but its correct disposition is **review-only, NOT approved for flashing**. Future hardware consent must explicitly identify its exact SHA `9adec1c0e9fba31ba700a2ec035b5f879e739152c6f2cbfda3e8bef076a45a57`.

**FM857 remains installed, Companion unchanged. B317 completes the offline native/emulator/firmware-format gate and unlocks the separate Companion identity/backup and physical baseline gate.**
