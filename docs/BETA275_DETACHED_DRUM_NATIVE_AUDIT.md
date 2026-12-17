# B275 native review: detached CPU1 drum renderer (2026-12-17)

Status: **PASS native source integration; NOT ready to flash**.
Uploaded artifact: `B275_DETACHED_DRUM_NATIVE_REVIEW_ONLY.zip`.
ELF SHA-256: `badce59c89261a1ec44de4e580cd9beb5c76f2660e642ce75bfffe5a1020e164`.
ZIP CRC test passed and receipt reported all guards passed. Target compiler/linker completed with 12 C warnings (nonfatal; source review build only).

## Independent evidence

- Host replay of uploaded `b275_host.c`: `clang -std=c11 -O2 -Wall -Wextra -Werror -fsanitize=undefined -fno-sanitize-recover=all`, run successful: 1,280,000 drum frames, 20,000 randomized 64-frame blocks, 2,858 quiet fallbacks, state and output identical.
- Linked ELF32-pi32v2: `.text` 189672 B at 0x02000120, `.ram_text` 10756 B at 0x01c00000, `.data` 480 B at 0x01c08000, `.bss` 94396 B at 0x01c081e0. `_bss_end=0x01c1f29c`, free SRAM through 0x01c20000 = 3428 B, 356 B above required 3072 B reserve. This is an FM846-based full native link; **not an FM854 RAM layout**.
- `b275_shadow` is 580 B in the target ABI (host pointer ABI reports 648 B). Drum bus uses 64 x int32 = 256 B of the existing detached FM scratch after FM worker returns.
- Native `b275_worker` symbol at 0x02000772; `b251_compute` at 0x0201e6ca; `b251_idle` in SRAM at 0x01c0293c; `b251_start_review` at 0x0201e8ec.
- CPU1 computes FM voices 4–6 and calls `b275_worker()`, then acknowledges the original mailbox. CPU0 snapshots the drum state before submission and commits only after `B250_DONE` and digest validation. QUIESCENT fallback leaves live drums for CPU0; no new mailbox ABI.
- Inline original drum mixer code remains for fallback, including filters/ducking/delay in their existing order.
- Native link did **not** execute the virtual CPU1 nor measure wall-clock/physical CPU0 and CPU1 workloads, stack high-water, or audio deadlines.

## Blocker before hardware

This native ELF was linked from `B254 FM846` sources, not the current **FM854** installed baseline. The `b251_start_review` entry point is intentionally not called from normal playback in this review, so this ELF does not turn on CPU1 drum offload. The existing FM854 fast resonant filter and FM851 auto-core lifecycle are *overlay modifications* to the base ROM; they must be preserved by the rebase, not overwritten with this whole FM846 application. No FWSC was generated.

Next necessary build: FM854-pinned, review-only native integration that preserves the installed FM851 automatic core lifecycle and B271 filter fast path, hooks the actual mixed rendering and worker into the existing FM854 application, validates all exact aliases and changed call sites, and checks reserve/stack/digest/fallback before proposing a hardware trial. CPU1 workload is unmeasured; the 1 ms per-job timeout may need auditing without relaxing safety guards speculatively.

The owner requested filter character persistence on the next usable firmware; post-export PLAY/restart reset is deferred, with documented workaround (restart/reload). Current benchmark priority: the saved Overloaded project and Wob Bass project, with loaded TOT target <=4500 us as an aspiration, not a result.
