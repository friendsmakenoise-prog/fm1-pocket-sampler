# Beta146 — FM816 Timer 5 RAM-placement native-link correction

**14 November 2026 | REVIEW ONLY / NOT SAFE TO FLASH**

This is a narrow follow-up to owner Mac Beta145 link evidence. It makes **no change**
to the working FM816 FWSC, drum/sample/FX/BBP1/NOR implementation, or installed
Companion. It generates off-device C and native JieLi linked review outputs only.
It does NOT produce an FWSC or access the connected FM-1.

## Physical Mac results prompting this follow-up

- B145 `ui`: **PASS**, 344,800 B app (+16 B vs B138), 11,184 B free static
  RAM (unchanged), 7,168 B gap to BBD1. Display colours not yet device tested.
- B145 `irq`: SOURCE ONLY PASS. During pi32v2 native compiler, two
  `#pragma clang section` directives were ignored; linker then STOPped:
  `relocation truncated to fit: R_PI32V2_LONG_JUMP_23M2 against fm1_input_tick`
  from `bb145_timer5_irq`.
- Clang also reported `fm1_fault` declared but undefined in the pinned Sloop
  `fm1_irq.h` path; this is a separate interrupt/fault integration concern,
  **not proven harmless** and not fixed by the RAM placement change.
- The owner's B145 268-test suite passed before the link attempt. The B145
  `combined` variant was not linked after the `irq` STOP.

## Exactly what Beta146 changes

New independent script: `scripts/beta146_fm816_timer5_ram_link_lab.py`.

- The existing B145 script stays byte-identical; generated B146 files go only
  to `hardware/ac791n/build/beta146_fm816_timer5_ram_link_review/`.
- The ignored Clang section pragmas are replaced with C function declarations
  annotated `__attribute__((section(".ram_text")))`, immediately before the
  pinned `fm1_input.h` definitions. This includes the timer scanner and
  scanner-reachable GPIO, key, latch, frame, and shift helpers.
- Exact pinned input lookup tables are redeclared into `.data` to prevent
  ISR access to flash-resident `.rodata` where possible. This is a source
  relocation experiment, NOT evidence the whole callgraph is XIP-safe.
- Pinned Sloop HAL `d691ba7b2d922f1a1f41a3622cffe29ce41c5506`
  and scanner/timer/time/IRQ headers must be unmodified locally.
- Native linker review checks the tick symbol exists in `.ram_text`, any
  surviving named helper symbols are in `.ram_text`, any surviving lookup
  tables are RAM-resident, and the original code gap, static-RAM and LCD
  buffer reserves still pass.
- Prior B145 UI-only palette change remains untouched. B146 `irq` and
  `combined` are native-link feasibility candidates only.

A separate desktop Clang compile smoke test showed that redeclaration
attributes can place a function in `.ram_text` and a const table in
`.data`. **No Beta146 Mac JieLi native link, timing test or hardware test
has yet been performed.**

## Owner's first Beta146 test and guard repair

The first owner Mac `python3 -m unittest discover -s tests/beta124 -q`
returned `Ran 273 tests`, `FAILED (errors=2)`. Both new Beta146
tests stopped in source generation before any B146 native-link run.
The source guard searched for zero occurrences of `fm1__sr_word(`,
but B146 deliberately introduces exactly one forward declaration
`static void fm1__sr_word(uint32_t) BB146_FAST_FN;` while removing
the original foreground GPIO writer. This was a false positive.

The guard now requires that exact one declaration and rejects a second
scanner call. The test suite mirrors the distinction and includes a new
negative test for a genuinely extra foreground shift-register call.

These are source/test corrections only; **the corrected B146 test suite and
native-link results are not yet verified on the owner's Mac**.

## Next owner Mac commands (no firmware, NOR, USB or MIDI writes)

Inspect the current checkout first; preserve uncommitted changes.

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git fetch origin
git switch --track origin/feature/fm816-b146-timer5-ram-link-review

python3 -m unittest discover -s tests/beta124 -q

python3 scripts/beta146_fm816_timer5_ram_link_lab.py --source-only --variant irq
python3 scripts/beta146_fm816_timer5_ram_link_lab.py --link-review --variant irq

python3 scripts/beta146_fm816_timer5_ram_link_lab.py --source-only --variant combined
python3 scripts/beta146_fm816_timer5_ram_link_lab.py --link-review --variant combined
```

If the branch already exists locally, use
`git switch feature/fm816-b146-timer5-ram-link-review`, then
`git pull --ff-only origin feature/fm816-b146-timer5-ram-link-review`.
**Do not** force-reset, delete local build assets, or continue after any
STOP. The pinned, Mac-linked B138 `combined` build artefacts must exist
locally; the program verifies their exact checksums.

## Gates before any hardware build

1. Review linked `.ram_text` and RAM table sizes and perform a complete
   disassembly/relocation-based transitive ISR callgraph review. Successful
   symbol placement alone is insufficient.
2. Reconcile Sloop `fm1_irq.h` / `fm1_fault` / IRQ63 vector ownership with
   FM816's existing exception/audio handlers. Do not install a second
   interrupt subsystem or overwrite the existing vector table.
3. Prove ISR and lookup-data XIP independence (or formally bracket every
   NOR/OTA transaction), including flash journal, drum-bank replacement,
   USB updater and recovery.
4. Verify 10 kHz interrupt worst-case timing, IRQ stack, encoder edges, LED
   publication, recovery OCT-DOWN, FM audio, and original transport.
5. Only then prepare a separately reviewed recovery-safe firmware candidate
   and request specific owner approval for a physical trial.

**DO NOT FLASH Beta146, even if both native links PASS.**
