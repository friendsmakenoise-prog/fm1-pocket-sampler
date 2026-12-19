# B310 owner evidence — independent CPU1 ACK vs CPU0 join review

**Reviewed:** 19 December 2026
**Owner archive:** `B310_CPU1_ACK_CPU0_GUARDED_JOIN_EMULATOR_REVIEW_ONLY.zip`
**Archive SHA-256:** `57a14085d680963d0b0509757d478ed6975a06e7710ed6e898c5d78e923ad52e`

## Independent verification

- Outer ZIP CRC and path uniqueness: **PASS** (seven members: B301/B307 RAM disassemblies, both emulator evidence ZIPs, job timing table, synthetic deadline sweep, receipt).
- Both inner ZIP CRCs: **PASS**. Each SHA-256 matches the parent receipt:
  - B301 `fb6fa2bd24c6aff6683e66c5d8a68e339b7ea2de820d8305a2663457a749499c`.
  - B307 `6a38d0240074da1b0dd5f9d12fabe4a2b5b3e9a86e94354a6dda22cede4ee0d8`.
- Both emulator receipts: **9/9 PASS**; all nine case logs match their recorded SHA-256 hashes; no breakpoint exhaustion or failure return codes.
- Across nine paired cases, all **45/45 matched audio/voice/drum/gain/nonzero state fields** agree.
- **17 matched job pairs** inspected; independently parsed all **34 CPU0 join/CPU1 ACK-store records** from raw inner logs and checked exported timestamps and signed gaps. **PASS**.
- Native B307 ACK-store PC `0x01c029ca` verified; CPU0 joins are `0x0201e994` (B301) and `0x0201e980` (B307). Both native guard audits preserve the original 24,000 worker/120,000 audio-half tick thresholds, and CPU0 tests the limits before checking mailbox ACK.

## CPU0 join minus CPU1 ACK-store breakpoint

Signed gap in **global emulator steps**; negative = CPU0 join before CPU1 is about to store ACK. Positive = CPU1 reaches ACK-store instruction before CPU0 joins. Means from four jobs per normal/retrigger workload:

| Workload | One prejoin voice B301 | Two prejoin voices B307 |
| --- | ---: | ---: |
| Four drums | -11,617 | +26,827 |
| Four drums with retrigger | -9,860 | +28,586 |
| Sixteen drums | -100,673 | -63,074 |
| Sixteen drums with retrigger | -98,913 | -61,314 |
| Digest fault (one job) | -11,139 | +26,373 |

For four-drum/retrigger/fault samples: all **9** candidate B307 join events occur after the CPU1 ACK-store breakpoint. For 16-drum samples: all **8** candidate joins still occur before the ACK-store breakpoint, with a smaller signed gap than B301. The original DSP state and audio hashes match.

**The ACK breakpoint happens before the instruction executes.** It is not proof the store happened or became visible when CPU0 attempted its join. Emulator global steps are **not** calibrated hardware TIMER ticks. These results do not demonstrate physical deadline safety or reduction in audible crackle.

## Deadline model (illustrative only)

Of 16 combinations of synthetic per-voice load (4k/8k/12k/16k ticks) and synthetic CPU1 drum completion (2k/9k/16k/23k ticks), **8** illustrate a two-voice prejoin reached at or after the original 24k-tick worker threshold even when CPU1 completed before that join. Zero of these 16 one-voice synthetic examples crossed that prejoin threshold. This is a corner-case model, **not an observed hardware fallback rate**. A later CPU0 join can reject an already-completed CPU1 job because the worker guard executes before ACK examination.

## Acceptance and next engineering step

**B310 emulator functional and breakpoint-trace PASS. Hardware timing and audio crackle fix NOT PROVEN. No flash approval. FM857 stays installed.**

Recommended B311: model and native/emulator test a **guard-budgeted, nonblocking readiness strategy** which checks for CPU1 completion without burning CPU0 time in a join spin, and only renders a second prejoin voice when its execution can be bounded inside the original worker/half deadlines. Fail closed for ambiguous ACK, digest, timeout, worker retirement and fault paths. Preserve six FM voices, Bass, sixteen drums and filters. Separately obtain actual hardware TIMER and audio-half timing before any new firmware release; do not invent cycle conversion from emulator steps.

The model data should be used to reject unsafe scheduling strategies, not to approve a specific static/adaptive choice without native deadlines.
