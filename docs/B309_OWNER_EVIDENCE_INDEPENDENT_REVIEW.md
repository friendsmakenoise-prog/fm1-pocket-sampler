# B309 independently reviewed emulator evidence — 19 December 2026

## Evidence and result

Owner archive: `B309_CPU0_JOIN_CPU1_SUCCESS_EMULATOR_REVIEW_ONLY.zip`  
SHA-256: `8a9b708b648a2bd18c222dca0889a867bb7c4212fb24bc271c85d4be6cf73bc6`  
Archive CRC: PASS; 4 members.  
Receipt: `PASS B309 18/18 NATIVE-IMAGE EMULATOR CASES + CPU0 JOIN/CPU1 COMPLETION TRACES - NO FWSC`.

Both embedded nine-case emulator archives pass ZIP CRC and their byte hashes match the outer receipt. Each reported 9/9 PASS, zero incomplete cases, and no breakpoint-exhaustion or emulator nonzero exit. Exact 45/45 audio and voice-state fields matched between the two sets. Both CPUs were observed on their respective rendering paths. In parallel normal/retrigger cases, four worker joins completed per case. Digest-fault recovery passed with one join and `first_failure=6`.

Native app identifiers: B301 `1b9c1fb6d04c81c120b65b4c565903f19b7e5c555c39016c672c3f6b78846ece`, B307 `9f594820d20b55f41238823ab8d198a0b439e966199cfe4a4e6a2e47318b5dc2`.

## Job-by-job join-vs-compute-success observation

The numbers below are **means of four matched jobs per normal/retrigger scenario**. Signed gap is `CPU0 join entry global emulator step minus CPU1 compute-success global emulator step`.

| Scenario | 1-voice B301 signed global steps | 2-voice B307 signed global steps | CPU1 compute span equal? |
| --- | ---: | ---: | --- |
| 4 drums | -11,587 | +26,857 | Yes |
| 4 drums + retrigger | -9,830 | +28,616 | Yes |
| 16 drums | -100,642 | -63,044 | Yes |
| 16 drums + retrigger | -98,882 | -61,284 | Yes |

Digest fault (one matched job): B301 -11,109, B307 +26,403 global emulator steps. In total **17 matched job pairs**: B307 joined after the CPU1 compute-success marker in all **9 light-load/fault jobs** and before it in all **8 sixteen-drum jobs**.

The shift is approximately +37,500 to +38,500 global emulator steps when CPU0 renders a second voice before joining. CPU1 compute spans did not change. This supports a reduction in *possible remaining CPU1 compute work* at the join under the sixteen-drum synthetic scenarios; it does not measure a physical waiting interval.

## Critical limitation

CPU1 `b251_compute` success is *before mailbox ACK publishing* by CPU1, so a positive join-minus-success gap does not establish whether the ACK was visible at that moment. The emulator's global step numbers are not calibrated target TIMER ticks, physical CPU cycles, audio-half duration or milliseconds. The original native `join` guard reads elapsed TIMER time **before** checking the ACK. Therefore, a later join may cause safe retirement/fallback even if CPU1 has completed in time; no safety conclusion follows from this functional PASS.

The 24,000 TIMER-tick worker guard, 120,000-tick audio-half guard, digest/fault path and worker retirement must remain intact. **Hardware deadline safety and audible crackle reduction have not been demonstrated.** FM857 remains the installed rollback baseline; no B309 FWSC was generated.

## B310 engineering direction

1. Instrument the *actual CPU1 ACK-publication point* and CPU0 join/ACK-read order, reusing the exact native binaries and no-flash emulator, with fail-closed trace validation. This closes the compute-success vs ACK-observed gap but remains uncalibrated timing.
2. Establish target-clock/worst-case deadline evidence for both one- and two-voice prejoin under realistic demanding FM patches and 4/16-drum activity, including deadline and fallback counts. Do not infer hardware milliseconds from emulator global steps.
3. Only then evaluate a fixed two-voice schedule against an adaptive/nonblocking readiness strategy; do not relax worker deadlines or reduce six FM voices, Bass, sixteen drums or filter characters.
