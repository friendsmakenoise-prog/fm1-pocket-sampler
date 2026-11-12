# FM816 hardware resources and next creative feature phase

**12 November 2026 — audit of the latest verified FM816 build and its
currently documented storage ownership.** No firmware, HAL, USB/NOR
operations or app changes in this report.

## Firm measured baseline (latest FM816 JieLi link)

Previous independent FM816 preflight and build reports record:

| Metric | Actual bytes | Meaning |
|---|---:|---|
| Native linked application | **345,424** | PROGRAM code/data in JLFS `app.bin` before the BBD1 bank |
| Gap from linked application to BBD1 | **6,544** | program growth/headroom, NOT writable user sample space |
| Minimum required code-to-bank margin | **4,096** | current FM816 gate |
| **Growth possible without breaking that gate** | **2,448** | *conditional*, not a promise that another feature links |
| Free static RAM after link | **3,504** | does not include guaranteed DMA, stack, heap or dynamic buffers |
| Minimum remaining RAM reserve | **3,072** | established FM816 gate |
| **Extra RAM beyond minimum reserve** | **432** | *conditional*, far too small for generic time-stretch scratch |
| Flash chip / absolute address space | **1,048,576** | 1 MiB, 256×4096-byte sectors |

Source: `docs/BETA126_FM816_FIRST_BOOT_READONLY_HANDOFF.md`,
`docs/BETA126_FM816_FULL_COMPANION_HANDOFF.md`,
`docs/BETA126_FM816_LIVE_DRUM_TRANSFERS.md`, and
`scripts/beta126_fm816_drum_writer.py`. These are the latest
**linked-image** numbers on record, not a fresh physical RAM/CPU
measurement or a flash dump from the owner's current instrument.

FM816 native code occupies `0x4120 + 345424 = 0x58670` relative
to the absolute 1 MiB chip; BBD1 begins at `0x5A000`. The gap
is 6544B. The original application CRC covers the full app and BBD1,
so the program/BBD1 gap cannot be treated as an independent sample pool.

## NOR allocation map, physical addresses

| Region | Current interpretation | Bytes | Count | New arbitrary writes approved? |
|---|---|---:|---:|---|
| `0x00000..0x92FFF` | boot + JLFS, app/CFG, including **224 KiB BBD1** at `0x5A000..0x91FFF` | 602,112 | 147 | **NO**; only existing exact guarded one-pad FM816 transactions |
| `0x93000..0x96FFF` | historical system/VM/settings border | 16,384 | 4 | No |
| `0x97000..0x9AFFF` | B-Boy SAVE journal, two alternate 8-KiB records | 16,384 | 4 | Existing validated journal only |
| `0x9B000..0x9FFFF` | other stock/Sloop project slots, autosave and ownership uncertain | 20,480 | 5 | No |
| `0xA0000..0xD8FFF` | A/B/C one-copy bank slots (19 sectors each) | 233,472 | 57 | Existing protected per-slot writer only |
| `0xD9000..0xDAFFF` | 8-KiB DX7+Bass bank | 8,192 | 2 | Existing protected bank writer only |
| `0xDB000..0xFFFFF` | OEM VM, OTA/recovery, settings, other unassigned space | 151,552 | 37 | **NO; ownership unproven** |

All rows account for 256 sectors. Earlier `docs/StageBD_Storage_Decision.md`,
`docs/StageBE_FM804_Engineering_And_Feature_Gates.md`,
`docs/BETA124_DRUM_SWAP_IMPLEMENTATION.md`, and
`docs/BETA123_FM812_NOR_ONLY_PLAN.md` describe the known
underlying ownership and installed behavior.

**Do not interpret the 148 KiB after DX7 as 148 KiB free.**
Historical devices and Sloop use portions of the OEM VM for OTA,
settings and project/autosave. There has been no new current full-chip
ownership + writable/free-sector verification for FM816. **Newly
approved persistent space for extra sample slots/project archives = 0 B.**

The 224 KiB BBD1 drum bank is already allocated in the JLFS app
area, and its **54 audio sectors** are fixed to individual voices.
A few spare bytes in one drum's fixed pad cannot automatically extend
another pad or a phrase slot.

A/B/C each stores 76,800 G.711 u-law bytes at 14,400 bytes/s:
**5.333 seconds per slot**, or **16 seconds total across all three
independent slots** (not one continuous 16-s recording). The 19
sectors per slot include a header/padding allowance.

## Project slots: status and realistic migration

The current FM816 lineage retains a **single newest persistent
project**, with two independently committed **8-KiB** flash records
for interrupted-write resilience, at `0x97000..0x9AFFF`.
`HOME tap SAVE` then `hold SAVE to LOAD` was physically confirmed
on FM804 and inherited by later firmware; the exact current FM816
project recall/FX/power-cycle path should be retested before changing it.

BBP1 project payloads are up to **7,616 bytes** and do NOT include
the audio WAV/u-law banks. Existing `BBP2` compact-section codec is
host tested and lossless, but its achievable compression depends on
the project and it is not a physical multi-slot FM816 release.

**Proposal**: On-device `Projects → Load/Save → 1..4`, each with
song title and sound-bank fingerprint. Do NOT implement this by
erasing `0x9B000` or the current two-copy journal. First measure
the real size of representative dense and sparse projects, inventory
available persistent sectors, then design a versioned multi-slot
directory with per-slot CRC, generation, and commit-last/torn-write
tests. Keep read compatibility with the single-slot project. Companion
can have unlimited Mac-side projects and backup/import/export in
the meantime; firmware requires measured safe storage.

## Feature feasibility, constrained by *current* resources

1. **Firmware reliability/UI cleanup** — high priority. Crash/freeze,
   stale labels, page-light behavior, navigation/transport and FX
   regressions first. Prefer reclaiming unused UI strings and retired
   DSP features to growing the linked application.
2. **Multi save/load slots** — high musical value, modest CPU/RAM,
   but NEEDS more *owned persistent flash* and a validated migration.
   Try four named slots once storage is proven, not before.
3. **Resampling / bounce** — very musical and worth prototyping. Need
   access to final mixer output; streaming G.711 encode in bounded
   chunks into an approved sample bank, not a full RAM recording buffer.
   Uses one-copy A/B/C currently, meaning a new recording replaces an
   existing sound. Restore-from-Companion backup first and separate
   power-cut failure handling are mandatory; dynamic storage and
   realtime audio flash contention must be measured.
   Desktop Companion can produce the same effect OFFLINE before the
   device can.
4. **Time stretch** — test two tiers. Low-cost transient/chop-based
   beat syncing first; a true fixed-pitch stretch (OLA/WSOLA/granular)
   needs CPU benchmarking, pitch preservation and scratch buffer
   accounting. Given 432B above required RAM margin, DON'T assume
   multi-KiB grains fit without reclaim/reuse. Start with offline
   desktop rendering and a native host DSP performance test.
5. **UI overhaul** — share crate/dusty hip-hop design language with
   Companion but respect the screen's 240×240 display, existing
   framebuffer, LED/pad routing, and limited code/RAM. Pixel art,
   small palettes and reused typography are plausible; storing
   another 240×240 full RGB565 framebuffer costs **115,200B**,
   far beyond spare RAM. Keep page/status readability paramount.
6. **Desktop extended projects** — add non-destructive project editor
   and song arranger using existing `.bboyproj` BBP1/BBP2 data;
   allow more patterns, song chains and parameter automation on Mac.
   Hardware export must explicitly explain and validate capability
   limits: don't silently truncate material not representable on FM-1.

## Next measurement pass BEFORE another FM-1 firmware build

- Reproduce the **actual current Mac JieLi link** and report final
  code bytes, data+BSS, free RAM, flash-code gap and reserve deltas
  against independently pinned FM816. The known local script is
  `scripts/beta126_fm816_drum_writer.py --link-review`, but it
  requires the same pinned parent toolchain/source assets. It does
  not flash hardware.
- Create a READ-ONLY inventory of the current physical 1MiB NOR
  (or a separately validated existing full-chip dump). Compare known
  physical sectors and foreign/OEM markers **without authorising any
  erase**. A firmware package's `flash.bin` ends at 0x93000 and
  cannot show the actual current project/samples in VM.
- Measure peak runtime RAM/stack and CPU at playback with 16 drum
  voices, FM polyphony, delay/compression, recorded A/B/C and
  sequencer running together; final linker free RAM is insufficient
  to infer these runtime peaks.
- Export two representative dense and sparse `.bboyproj` files and
  compare BBP1 vs BBP2 sizes **without storing personal project
  content in the repo**.
- For all new DSP: host benchmark first; firmware linked candidate
  must preserve minimum 4KiB program-to-bank and 3KiB RAM reserve,
  all real sound/protected NOR data, and hardware baseline rollback.
- Only after this baseline should we choose **one small next
  firmware candidate**, ideally bug fixes + UI/resource trims, then
  introduce an additional musical feature at a time.

## Decision

Freeze Companion's major feature scope after the remaining physical
restore compatibility tests, and shift to a stabilization/UI pass.
Do not call cross-firmware physical restores fully implemented until
the next firmware's logical writer is physically proven; the v1
logical pad service is currently read-only host-tested source.

**No new writable NOR allocation, full real-time timestretch,
new project slot or hardware firmware release is approved here.**

## Owner Mac preflight — 12 November 2026

Owner ran the current development-branch host regression suite on the Mac:
`Ran 245 tests in 33.086s — OK`. The no-argument
`python3 scripts/beta134_fm816_resource_report.py` returned
`FM816 READ-ONLY RESOURCE REPORT` with the pinned and previously
independently audited values: linked app **345,424 B**, code-to-BBD1
gap **6,544 B**, above-guard code margin **2,448 B**, free static RAM
**3,504 B**, above-guard RAM **432 B**, and 16-sector/sector-ownership
summary covering all 256 sectors of the 1 MiB NOR. New arbitrary
writable sound or project space remains **0 B authorised**. The output
explicitly reported **NO MIDI / NO USB / NO NOR / NO M-UPGRADE / NO WRITES**.

**What this establishes:** the latest 245-test Mac host suite passed,
and the published conservative firmware storage/size baseline is
reproducible from repository code. This report does **not** establish
that the native JieLi binary was freshly linked, that runtime peak RAM
or CPU use was measured, or that unknown VM/OEM flash space is free.

**Next independent native-link gate** (off-device; no firmware packaging
or hardware writes):

```bash
python3 scripts/beta126_fm816_drum_writer.py --link-review && \\
python3 scripts/beta134_fm816_resource_report.py \\
  --review hardware/ac791n/build/beta126_fm816_live_drum_review/Beta126_FM816_Experimental_Drum_Writer_Review.json
```

`--link-review` generates source and a native review-only linked
binary/report in the existing build directory and verifies marker,
RAM and code-gap gates. It does not create a new approved FWSC and
must not be followed by any firmware flashing. A STOP indicates the
local source/toolchain/build state needs diagnosis; never bypass guards.

## Actual owner Mac JieLi relink and independent report PASS — 12 November 2026

Owner reran the pinned native review-only FM816 build after the report
metadata identity mismatch was fixed:

- \`PASS: MAC JIELI LINK PASS; WRITER REVIEW ONLY\`
- \`Native bytes: 345424 RAM free: 3504 Gap to BBD1: 6544\`
- The independent \`beta134_fm816_resource_report.py --review\` then
  returned \`FM816 READ-ONLY RESOURCE REPORT\`, naming the **local JieLi
  linked review report** as its source.
- Reserves confirmed independently from the new local report:
  **2,448B above mandatory code-to-bank minimum**, **432B above
  mandatory free static-RAM minimum**.
- All 256 physical NOR sectors remain identified as existing owned or
  unapproved for arbitrary new writes; no additional sound/project
  allocation is authorised.
- Both commands said **NO MIDI / NO NOR / NO M-UPGRADE**. No new firmware
  was approved or flashed.

This resolves the previous source-only metadata-report mismatch and
upgrades our baseline from pinned historical numbers to a **fresh
owner-Mac native link and independent report pass**. It is **not a
runtime stack/CPU profile**.

### Next measured optimisation gate: actual linked ELF inventory

New \`scripts/beta135_fm816_linked_symbols.py\` is READ ONLY. It
requires the native linked executable, exact native app SHA256 matching
the review report, identity FM-1_816 and both safety-reserve checks.
It runs the existing authenticated JieLi objdump in header/symbol
inspection mode, prints \`.text/.ram_text/.data/.bss\` section byte
counts and the largest nonzero named code/data symbols. No Mac
software install, build, firmware package, USB or physical NOR write.

\`\`\`bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git pull --ff-only origin feature/beta124-drum-swap
python3 -m unittest discover -s tests/beta124 -q
python3 scripts/beta135_fm816_linked_symbols.py --top 25
\`\`\`

The ELF file resides in the **same existing review build directory**
created by the successful \`--link-review\` command, so a second link
should not be needed if those files are still present. This tool
makes **no claim** that a function's displayed size is reclaimable.
Compiler inlining, duplicate symbol aliases, retained dependencies,
fixed storage geometry and feature regressions all affect actual
savings. Only a separate controlled native A/B relink can measure
real freed bytes and RAM, and no such firmware change is yet proposed.
