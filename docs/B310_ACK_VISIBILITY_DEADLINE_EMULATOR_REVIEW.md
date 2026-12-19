# B310 — CPU1 ACK publication vs CPU0 guarded join (review only)

## Background

B308 established matching audio/state hashes across 18 serial/CPU1 emulator cases. B309 recorded 17 matched pairs of CPU0 join entry and CPU1 **compute-success** events. That success marker is not CPU1 ACK publication. It would be unsafe to infer the physical 24,000-TIMER-tick worker deadline from B309 global emulator steps.

## Native trace design

B310 uses the exact SHA-pinned B301 (one pre-join voice) and B307 (two pre-join voices) native ELF applications; no target instructions are modified.

For each native ELF it independently disassembles its `.ram_text` section with the JieLi objdump on the owner's Mac. It verifies the single CPU1 `b251_idle` store into mailbox ACK at offset **72** (after result, inverse, completed stores) and the immediately following `csync`. The breakpoint is placed **before executing the ACK store**, so the observed instruction time is not an assertion that the ACK was already visible. It also checks the native CPU0 `join` disassembly: original 24,000/120,000 tick guard compare instructions, followed by the first ACK load, as well as the native timer source.

The existing B286 nine-case functional and failure harness runs separately on both binaries. Eight total breakpoints preserve the six functional/fault landmarks already required by B286, plus CPU0 join entry and CPU1 ACK-store instruction. The series must have the expected events in order and not overflow the 64-event emulator logging budget. B310 records per-job global emulator instruction counters, preserves serial/parallel audio/voice/digest parity, and STOPS for absent or duplicated ACK events.

The model sweep also varies **synthetic-only** per-voice and drum loads to illustrate how the original worker deadline can reject even an already-computed CPU1 result. No physical time is inferred.

## Gate semantics

- `PASS B310 ... 18/18 ...` means both native images, emulator cases, breakpoint traces and audio/state parity were verified.
- **It does not prove** that the CPU1 store completed and became visible before CPU0's ACK read, that CPU0 entered the join before the 1 ms deadline in hardware, or that crackling is fixed.
- The original watchdogs, fault paths, flash layout and musical features remain unchanged.
- B310 creates a review ZIP, **not** a flashable FWSC.

## Owner Mac run

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git fetch origin
git switch feature/b310-ack-visibility-deadline-review 2>/dev/null || \
git switch --track origin/feature/b310-ack-visibility-deadline-review
git status --short
git pull --ff-only origin feature/b310-ack-visibility-deadline-review
python3 -m py_compile scripts/beta310_ack_deadline_emulator_review.py &&
python3 -m unittest discover -s tests -p 'test_beta310*.py' -q &&
python3 scripts/beta310_ack_deadline_emulator_review.py
```

For a native-only preflight, run `python3 scripts/beta310_ack_deadline_emulator_review.py --prepare-only`.

Upload **`B310_CPU1_ACK_CPU0_GUARDED_JOIN_EMULATOR_REVIEW_ONLY.zip`**, including STOP results. Leave FM857 installed.

## After reviewing B310

Compare the sign and distribution of `join_minus_ack_store_global_steps` for light and heavy drums, and the synthetic deadline risks. Continue to a genuinely calibrated or physical TIMER-tick comparison for both prejoin schedules before approving any new firmware for hardware testing. Do not automatically infer that a later join, or fewer emulator global steps, is better in every scenario.


## B310 native ACK marker correction — evidence from actual linked B307 ELF

The owner's first B310 run stopped because the JieLi RAM disassembly did not contain an exact `b251_idle:` label. Parsing by its linked ELF symbol address and 0xc8-byte extent solved that issue. The second run stopped at `missing or duplicate CPU1 mailbox store +76`, before any emulator testing.

The actual uploaded B307 linked ELF conclusively explains the second STOP: `b251_idle` at `0x01c0293c` uses a compiler-rebased base register. Source offsets relative to `b228_mb=0x01c1db40` are `result=+76`, `result_inv=+80`, `completed=+96`, `ack=+72`. Native code instead loads the original address into `r4`, computes `r1 = r4 + 72`, and performs the same stores at **`[r1+4]`, `[r1+8]`, `[r1+24]`, `[r1+0]`**.

Verified exact native opcode sequence at `0x01c029c2`: `90 61 90 62 95 66 20 00 95 60 20 00`; the **CPU1 ACK-store instruction starts at `0x01c029ca`** and the next instruction is `csync`. The bytes were read directly from the already uploaded native ELF, not inferred from test output.

The revised script now accepts the original-base or exactly verified rebased-base layout, but still fails closed unless all four stores are unique, properly ordered, derived from the exact mailbox address, and surrounded by the existing pre-ACK and post-ACK memory barriers. It does not change firmware bytes, ACK handling, timeouts or runtime behaviour. A negative regression intentionally corrupts the base address and the native opcode pattern is pinned independently in the host tests.

This is a **tooling correction**; no new ACK timing measurements have been obtained. All B310 emulator tests and native preflight remain pending a rerun on the Mac.
