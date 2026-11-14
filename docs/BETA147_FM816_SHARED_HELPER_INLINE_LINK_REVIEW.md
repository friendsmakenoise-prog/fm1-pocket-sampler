# Beta147 — Timer 5 shared-input-helper inlining review (FM816)

**14 November 2026 — OFF-DEVICE LINK FEASIBILITY ONLY, NOT SAFE TO FLASH**

## Owner-Mac evidence driving this revision

- Beta145 UI-only linked successfully: **344,800 B**, **11,184 B free static
  RAM**, **7,168 B gap** to BBD1. It is not physically tested.
- Beta146: **274/274 host tests passed**.
- Beta146 `--source-only --variant irq`: **PASS**.
- Beta146 `--link-review --variant irq`: **STOP**, native pi32v2 linker:
  `(.text.fm1_input_scan+0x6): relocation truncated to fit:
  R_PI32V2_LONG_JUMP_23M2 against fm1__led_lines`.
- The link does not prove usable Timer5 IRQ functionality. Because the commands
  used `&&`, the Beta146 `combined` candidate did **not** execute.
- Separately, the `fm1_fault` internal declaration warning from the pinned
  Sloop `fm1_irq.h` remains unresolved. Other existing unused-variable /
  missing-braces warnings are not the native-link STOP.

## Explanation

Beta145 placed the IRQ entry in fast RAM, while `fm1_input_tick()` remained in
XIP flash; the IRQ could not jump to it. Beta146 corrected the tick and helper
placement but moved the shared GPIO helper `fm1__led_lines()` to fast RAM too.
The *required* pre-IRQ `fm1_input_scan()` polling/boot fallback still lives in
flash and calls that helper, producing the opposite-direction long-jump STOP.

Removing the polling fallback just to make a build pass would change key and
recovery behaviour. **Beta147 does not do that.**

## Exact experimental change

- NEW: `scripts/beta147_fm816_timer5_shared_inline_lab.py`, using independent
  `hardware/ac791n/build/beta147_fm816_timer5_shared_inline_review/` outputs.
- The ONLY explicitly relocated input function is
  `fm1_input_tick()` in `.ram_text`. Shared GPIO/74HC595 and matrix key helpers
  are annotated with `__attribute__((always_inline))` on forward declarations
  immediately before the *unchanged*, locally pinned Sloop `fm1_input.h`.
- Thus the same helper logic is expanded in both the foreground polling
  scanner and RAM Timer5 tick, eliminating a cross-region call to shared
  helpers without removing the boot/polling fallback.
- Pinned ISR lookup tables keep their B146 `.data` declarations; pinned HAL
  SHA/clean-check and all protected source, native memory and identity guards
  remain.
- The native ELF must have exactly one emitted `fm1_input_tick` in `.ram_text`.
  The known shared helpers must have **no out-of-line symbol**; an emitted
  helper is a STOP pending a full disassembly review. The 24KiB fast-RAM
  ceiling, 4KiB code gap, 3KiB free static RAM minimum and 15,360B double-LCD
  buffers are still mandatory.
- An ordinary host Clang -O2 smoke test showed that forward-declaration
  `always_inline` attributes can eliminate out-of-line shared functions.
  **This is not a JieLi build test.**

Beta145 and Beta146 scripts, native reports and user firmware are unmodified.
No sound, sequencer, Companion, NOR, firmware updater or project code is changed.

## Owner Mac commands

First inspect worktree state and preserve local changes. Branch can be
checked out directly from the new remote:

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git fetch origin
git switch --track origin/feature/fm816-b147-timer5-shared-helper-inline-review

python3 -m unittest discover -s tests/beta124 -p 'test_beta147*' -q && \
python3 scripts/beta147_fm816_timer5_shared_inline_lab.py --source-only --variant irq && \
python3 scripts/beta147_fm816_timer5_shared_inline_lab.py --link-review --variant irq && \
python3 scripts/beta147_fm816_timer5_shared_inline_lab.py --source-only --variant combined && \
python3 scripts/beta147_fm816_timer5_shared_inline_lab.py --link-review --variant combined
```

If the branch is already checked out locally: `git switch
feature/fm816-b147-timer5-shared-helper-inline-review`; then `git pull
--ff-only origin feature/fm816-b147-timer5-shared-helper-inline-review`.
Never force-reset a dirty tree. Stop on the first error; send the exact native
compiler/linker output. If both link reviews pass, run the complete
`python3 -m unittest discover -s tests/beta124 -q` regression suite.

## Second owner-Mac B147 attempt — post-link scanner symbol STOP

Owner results: 6/6 focused tests **PASS**; `--source-only --variant irq`
**PASS**. The JieLi native link progressed beyond the B145/B146 relocation
failures and the source wrapper entered its **post-link ELF audit**:

```text
STOP: STOP B147 UI/LED review: required TIMER5 scanner missing from fast RAM
```

The old audit combined two different causes: a missing `fm1_input_tick`
symbol, or the symbol in the wrong ELF section. We have not received the
owner ELF symbol table, so **the exact cause of this STOP is unproven**.

The scanner is a `static` source function compiled with `-Os`, so it may
have been inlined into the Timer5 IRQ and garbage-collected as a separate
symbol. The narrow follow-up changes **only** `BB147_FAST_FN` to
`__attribute__((section(".ram_text"),noinline,used))`. That forces an
inspectable, out-of-line scanner symbol while leaving the eight shared
GPIO/key helpers explicitly `always_inline`.

The native ELF audit now reports separately:
- No unique emitted `fm1_input_tick` symbol (with observed matches).
- Emitted `fm1_input_tick` in a section other than `.ram_text` (with
  observed VMA).
- A surviving out-of-line shared helper, or an existing resource STOP.

A local host-Clang (`-Os -ffunction-sections`) smoke compile confirms this
declaration style emits a local `fm1_input_tick`-style function symbol in
`.ram_text` while inlining a shared helper. **It is not a native JieLi
link or safety test.**

No combined candidate was run because the commands used `&&`. After the
next clean `irq` review, run the `combined` variant and then full tests.
No firmware generation or physical access is permitted.

## Owner re-run — protected previous review C (not a code failure)

The owner's follow-up after the `noinline,used` correction returned
**6/6 focused tests PASS**, then stopped at source-only generation:

```text
STOP FM816 MPC UI review: refusing to overwrite differing previous review
file .../beta147_fm816_timer5_shared_inline_review/irq/
B147_FM816_irq_REVIEW_ONLY_DO_NOT_FLASH.c
```

This is the **intended immutable-source writer check**. The old review file
was generated before the scanner attributes changed. Reusing its filename
for new source was a build-harness defect; this is **not** evidence of an
MCU compiler, RAM placement, or physical-device failure.

The B147 script now derives an output location from the **full SHA-256 of
the exact generated C source**, placing each revision under:

`hardware/ac791n/build/beta147_fm816_timer5_shared_inline_review/<variant>/source-<sha256>/`

The previous unversioned `irq/B147_FM816_irq_REVIEW_ONLY_DO_NOT_FLASH.c`
(and any older JSON/ELF output) is preserved. A repeat of unchanged C
returns to the same content-addressed directory and still uses the original
`parent.safe_write` immutable-source checks. A source change, including
the latest scanner attribute patch, goes to a different directory. Parent
directory symlinks are rejected before output creation.

An added regression test checks determinism, revision separation and
disallowed variant path traversal. **The modified B147 suite and native
JieLi link remain unverified on the owner's Mac.**

Next step: pull the latest B147 branch and rerun focused tests, source-only
IRQ and native-link IRQ in that order. Stop and report the output on any
error. Neither manual directory deletion nor force reset is required.

## Owner-Mac native link milestone — IRQ-only PASS

The owner's revised Beta147 `irq` review from 14 November 2026 produced:

- **7/7 focused tests PASS**.
- **IRQ source-only generation PASS**.
- **IRQ JieLi native link + post-link symbol/section gates PASS**.
- **Native application 345,848 B** (Beta138 344,784 B; +1,064 B).
- **Free linked static RAM 10,928 B** (Beta138 11,184 B; −256 B).
- **Gap to BBD1 6,120 B** (Beta138 7,184 B; −1,064 B).
- Immutable owner output:
  `irq/source-5c19efe73b289ba0b01ac61a825eab3856097f129b2e49bfb820d269311a20ac/Beta147_irq_Link_Review.json`
  inside `hardware/ac791n/build/beta147_fm816_timer5_shared_inline_review/`.

The native compiler emitted 12 warnings. Most are older unused-variable or
missing-braces warnings; **the undefined internal `fm1_fault` reference
remains an explicit unresolved IRQ integration concern**. This success does
not approve firmware packaging or physical flashing.

The IRQ-only build establishes link feasibility and section-symbol checks,
**not LED flicker improvement, real-time IRQ safety, XIP/NOR isolation or
hardware behaviour**. The `combined` variant and complete regression suite
have not yet been reported by the owner.

Next: use the unchanged Beta147 script with `--source-only --variant combined`
and then `--link-review --variant combined`; if both pass, run the full
`python3 -m unittest discover -s tests/beta124 -q` regression suite.
Do not flash any Beta147 review output.

## Owner-Mac combined UI + Timer5 link — PASS, full regression PASS

Latest owner-reported results (14 November 2026):

| Review | Native app bytes | Delta vs Beta138 | Linked static RAM free | Gap to BBD1 |
|---|---:|---:|---:|---:|
| Beta138 combined baseline | 344,784 | 0 | 11,184 | 7,184 |
| Beta147 IRQ-only | 345,848 | +1,064 | 10,928 | 6,120 |
| **Beta147 UI + IRQ combined** | **345,864** | **+1,080** | **10,928** | **6,104** |

- Beta147 `combined --source-only`: **PASS**.
- Beta147 `combined --link-review`: **PASS** (JieLi linker, existing
  memory reserve checks, and current fast-RAM symbol/section checks).
- Complete `python3 -m unittest discover -s tests/beta124 -q`:
  **281/281 PASS**, 37.555 seconds.
- Content-addressed combined review source:
  `combined/source-a03ca801dd61dc2cd4690f53ba93aa15fdff07b7372b05e8fe15535df39184bd/`.
- 12 compiler warnings persist, including the material `fm1_fault`
  internal declaration with no definition reported by Clang.
- No firmware package, flash, MIDI or NOR device write was performed.

The original FM816 native static-RAM-free figure was 3,504 B.
Thus the combined Beta147 still shows a **net +7,424 B linked free static
RAM** compared with original FM816, after the display-buffer optimisation
and the Timer5 scanner experiment. These bytes are NOT an approved runtime
stack/heap/audio memory allocation or persistent flash capacity.

**Link pass is not operational or safety proof.** Before hardware approval
the outstanding checks remain: transitive RAM-only IRQ instruction and data
access during NOR/XIP suspension; interrupt vector/IRQ63 ownership and
`fm1_fault`; ISR execution/stack/latency at 10kHz; timer ownership; button
edge persistence and recovery gesture; flash journal and audio continuity.

The next engineering work is a **read-only ELF disassembly/relocation and
FM816 IRQ/NOR control-flow audit** rather than creating a flashable Beta147
binary. No hardware testing is authorised by this result.

## Next audit: pinned, read-only native ELF inspection

A new **read-only** utility uses the successful, content-addressed native
ELF + app binary + source and report from the owner Mac. It performs
no compilation, no file writes and no device access.

`scripts/beta147_timer5_elf_readonly_audit.py`

Verification before inspection:

- Required exact Beta147 IRQ/combined source-directory SHA-256.
- C source hash agrees with directory name and linked report.
- Native app hash and bytes match linked report; ELF magic is present.
- Report remains explicitly non-flash, with the linked static-RAM and
  app-slot reserves in place.
- JieLi `objdump -h`, `-t`, and `-d -j .ram_text` only.
- The Timer 5 IRQ and input tick have one surviving RAM symbol each;
  shared helpers have no out-of-line symbols; RAM section size agrees
  with the linked report. Bounded 85-line disassembly excerpts per
  named function and fault/IRQ symbol inventory are printed as JSON.

Owner Mac next steps (stop after any error; do not run firmware updater):

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git pull --ff-only origin feature/fm816-b147-timer5-shared-helper-inline-review

python3 -m unittest discover -s tests/beta124 -p 'test_beta147_timer5_elf_readonly_audit.py' -q && \
python3 scripts/beta147_timer5_elf_readonly_audit.py --variant combined
```

**Important:** These results are inspection leads, not a transitive callgraph
proof. The full disassembly, memory references, ISR entry/exit, IRQ63 vector,
fault handling and flash busy windows still need manual engineering review
before a separate hardware trial can be contemplated.

## Still blocking any hardware firmware candidate

1. A full transitive disassembly proof must establish no XIP code/data access
   from the 10kHz Timer5 ISR while NOR is busy (save/load, drum replacement,
   updater/recovery). Function-symbol placement alone is **not proof**.
2. Resolve Sloop `fm1_irq.h`'s `fm1_fault` requirement and check IRQ63
   vector ownership against FM816's existing audio/exception/USB handlers.
3. Establish worst-case IRQ timing, stack, timer resource ownership,
   foreground/IRQ edge transfer, OCT-DOWN recovery and LED-frame publication.
4. Only after independent recovery review should a separately approved FWSC
   packaging/hardware A/B trial be proposed.

**NO FWSC / NO MIDI / NO USB / NO NOR WRITES / NEVER FLASH Beta147.**
