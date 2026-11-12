# Beta 1.2.4 / FM813 — CRC-aware app-tail DRUM bridge, review-only

**6 November 2026 — host implementation complete, owner Mac native JieLi
link NOT YET RUN, no physical test, no USB/NOR writes or approved image.**

The owner has successfully edited an individual kick via the new drum
panel in the **complete** Beta124 FM812 Companion. The working FM812 and
its fully verified current A/B/C and DX7+Bass archive remain untouched.

## The important new engineering finding

Current FM812 retains all 16 ROM drums (188,498 bytes). Its true
JieLi-linked application is **338,992 bytes** inside the *existing*
fixed-size JLFS \`app.bin\` file:

| Component | Absolute physical 1 MiB NOR offsets | Bytes |
| --- | --- | ---: |
| Boot and JLFS headers | 0x00000..0x0411F | original, untouched |
| JLFS \`app.bin\` | **0x04120..0x920DB** | **581,564** |
| Existing FM812 linked program | 0x04120..approx 0x56D2F | 338,992 |
| Potential app program growth gap | after compiled program to 0x59FFF | 12,976 before new code |
| **Proposed BBD1 static asset** | **0x5A000..0x91FFF** | **229,376 (56 × 4K)** |
| Alignment tail | 0x92000..0x920DB | 220 |
| Manufacturer \`cfg_tool.bin\` | starts 0x920DC | protected |
| Manufacturer VM, projects and user NOR | 0x93000 and higher | preserve |

**The 224 KiB BBD1 asset mathematically fits** inside the *current*
fixed-geometry app file with no NOR partition move or changes to A/B/C,
DX7+Bass, OEM VM, projects, bootloader or CFG. Keeping **8,192 bytes**
between the native program and BBD1 restricts the new linked app to
**343,776 bytes**. This permits only **4,784 additional linked bytes**
over FM812, so a real JieLi link is essential before any claim of fit.
Native RAM must remain at least **3,072 bytes** available.

### Critical boot/checksum limitation

The JLFS file's **CRC16 protects all 581,564 bytes of app.bin**,
including our appended BBD1 bank, and the containing \`app_area\`
has its own CRC16. Changing even one drum slot in place changes both
checksums. Writing or erasing those 4K app/boot header sectors on a
running XIP firmware is **NOT APPROVED**; it could brick the unit.
The earlier FM795 boot regression following app/VM partition changes
makes an unvalidated repack/partition change especially undesirable.

**Therefore this is NOT a live drum-swap solution.** It is a *static
build-time asset bank* within a review-only firmware package. After
a reviewed, separately approved firmware flash, its boot-time player
could prove that the user-prepared custom kick plays on hardware,
while retaining all original ROM drums as fallback. Each subsequent
asset change under this architecture would need another full firmware
package and flash and may erase user NOR banks, so this is a bridge
to hardware validation, **not the finished replacement workflow**.

The actual live-swap design still requires an independently writable
region outside the boot-validated JLFS app, hardware-verified
repartition with rollback, external storage, or a carefully reviewed
much-smaller dedicated override pool. No such allocation is approved
by this milestone.

## What was implemented, not just designed

- \`hardware/ac791n/project/beta124_app_drum_bridge.c\`:
  integrated source-only C module. At boot (after the working BK9
  sample validation, before audio DMA) checks the exact
  0x5A000–0x92000 XIP mapping against physical NOR reads
  (accepting the exact AC791N-encrypted raw flash representation
  below 0x93000 as well as an already-decoded HAL read), validates
  the full BBD1 header/audio CRCs, and atomically changes the
  *in-RAM* 16 pointer/length table to validated BBD1 data. There
  are **no NOR erase/program functions**. If missing, corrupted,
  erased, mismatched or flash unavailable, all 16 original ROM
  pointers and lengths remain selected.
- \`hardware/ac791n/project/beta124_drum_image.[ch]\`:
  existing strict C BBD1 geometry/CRC/voice/rate validator.
- \`scripts/beta124_fm813_readonly_drum_bridge.py\`:
  SHA-pins the actual owner-generated FM812 C source
  (\`56f62bacac9f8caf948a82f01250e4983c79d17d887fcef5940533748c85d18f\`).
  Rewrites only the original drum pointers/lengths to be mountable
  at boot, preserves the original voice arrays and source
  sequencing/project/DX7/Bass paths, and includes the read-only
  C mount. In \`--link-review\`, invokes the existing actual JieLi
  native linker, checks linked app/ROM fallback marker and RAM
  margin. In \`--package-review-only\`, constructs a NEW
  **FM-1_813 review-only .fwsc** using authenticated FM812 FWSC
  SHA \`e62d47cb1456b1bee5dddda90947da79722d046e2bbff423e8d5b971655038aa\`,
  copies the exact prepared BBD1 56-sector asset into app.bin
  at the fixed offset, recalculates the **two JLFS CRC16** and
  outer UFW CRCs, and preserves all other UFW members and
  boot/CFG/VM bytes exactly.
- \`scripts/beta124_fm813_independent_preflight.py\`:
  independently opens and decrypts the reviewed FM813 FWSC
  and verifies bank placement, padded layout, exact BBD1 hash,
  all 16 original *linked* ROM fallback arrays, source/linked
  identity, original JLFS geometry/CRC and byte preservation
  outside app.bin + two header CRCs.
- \`tests/beta124/test_fm813_app_tail.py\`:
  tests the exact 0x5A000–0x92000 aligned bank, file length,
  new linked margin, CRC mutation, static source edits and
  rejection of any bank/source/marker mismatch.
- \`tests/beta124/fm813_app_bridge_host.c\` and
  \`tests/beta124/test_fm813_boot_mount_native.py\`:
  **real FM813 C bridge compiled on host** with a simulated
  NOR/XIP/HAL. Tests changed kick playback pointer/length, including
  an AC791N-encrypted raw SPI read against a decrypted CPU XIP view.
  It also confirms fallback on invalid audio CRC, erased bank, flash
  unavailable and raw-vs-XIP disagreement.

**Encryption gate:** The manufacturer JLFS app bytes within 0x4000–0x92FFF
are encrypted as 32-byte LFSR/XOR blocks with seed 0x980F, whereas
the FM812 A/B/C and DX7 user NOR region above 0x93000 is stored
plainly. A naive raw SPI-vs-XIP byte comparison would *reject*
a valid FM813 app-tail bank. The read-only bridge now checks whether
raw SPI already matches XIP OR decrypts each exact 32-byte block with
the pinned Stage AZ UFW algorithm and compares that to plaintext XIP
before performing the full per-drum CRC verification. The host native
C test exercises this mismatch, preventing a false-positive green
result based only on plain simulated NOR.

**Observed CI (6 November 2026):** 26/26 offline host unit tests PASS
on GitHub Actions run \`42315304942\`. This includes an actual native C
compile of the new boot-mount module, but it is a **host compile**, NOT
a native JieLi link or physical FM-1 playback.

## Restore-capable full Companion for a possible FM813 field trial

M-UPGRADE invalidated the user's complete A/B/C and DX7/Bass NOR banks
when FM812 was first installed; the owner manually restored them.
**FM812 Companion's identity gates will refuse FM813, by design.**
Never attempt an FM813 physical firmware test without a complete,
tested-compatible transfer UI ready to re-provision the four banks.

`scripts/install_beta124_fm813_companion.py` performs a **separate
complete Companion app clone** from
`~/Applications/B-Boy Companion Beta 1.2.4 FM812 Drum Lab.app`
into
`~/Applications/B-Boy Companion Beta 1.2.4 FM813 Drum Bridge.app`.

It changes only the **four already-proven FM812 USB identity gate
modules** to FM-1_813 (A/B/C swap, sample recovery, DX7/Bass bank swap,
and integrated Bank Transfer UI). The entire original 16 Drum Kit
offline editor, main Companion, project tools, library, synth patch
editing, BBS1 seed and existing firmware app remain intact.
`--check` is read-only and can verify an existing correct clone;
`--install` absolutely refuses an existing destination, and the Mac
app is re-signed after cloning. Neither command touches the device.

Before any *separately owner-approved* physical FM813 test:

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
python3 scripts/install_beta124_fm813_companion.py --check
# Run ONLY if --check says the new FM813 destination is available:
python3 scripts/install_beta124_fm813_companion.py --install
```

The initial host CI test of this full-app clone exercises exact
identity changes, no-overwrite, original app preservation and
DX7/Bass/drum runtime retention. macOS installer/codesign and actual
device transport tests are not yet complete until owner validation.

**Do not treat an FM813 Companion clone as authorization to write to
physical NOR.** Any restoration requires the same deliberate per-bank
backup, physical HOME+SELECT and readback procedure as FM812.

## Mac source-only gate STOP and exact startup hook repair — 7 November 2026

On the first owner Mac run, both `--source-only` and `--link-review`
correctly **STOPPED before compiling or touching hardware**:

```
STOP FM813: STOP FM813 app-tail bridge:
FM812 early pre-audio NOR boot service: expected unique anchor, found 0
```

**Root cause (confirmed from pinned FM807→FM812 source transform):**
the inherited BK9 validation is embedded in a one-line startup guard:

```c
if (flash_ok) { fl_plain_window_init(); bk9_check_slots_before_audio(); }
```

The FM813 patch incorrectly expected a standalone, four-space-indented
`bk9_check_slots_before_audio();` statement. The actual FM812
source-generation code from `scripts/stagebk8_abc_first_audio.py`
constructs the one-line `if (flash_ok)` wrapper, and
`scripts/stagebk9_factory_free.py` renames `bk8_` to `bk9_`.
Therefore this was a reproducible **source anchor mismatch**, not
a firmware linker or flash/boot failure.

The fix replaces that exact one-line startup guard with the equivalent
multi-line code, keeping the new mount **inside the same flash guard**:

```c
if (flash_ok) {
    fl_plain_window_init();
    bk9_check_slots_before_audio();
    b124_drum_boot_mount(); /* valid BBD1 or original ROM drums */
}
```

The transform now enforces the correct order inside the real
`fm1_cstart(void)`: recovery selection, guarded flash/window setup,
BK9 A/B/C validation, BBD1 drum mount, and finally the actual DMA
`bb_audio_init();`. Missing, duplicate, wrongly ordered, unguarded
or displaced startup hooks produce an immediate **STOP**.

The previously synthetic unit test had inserted an orphaned
`bk9_check_slots_before_audio();` in a separate mock boot function,
so it failed to catch this exact mismatch. The fixture now inserts
the **real one-line guard in the canonical FM793 fm1_cstart()** before
applying the pinned FM812-specific module markers. Negative regression
cases reject standalone, duplicated and pre-recovery mount hooks.

**Post-fix GitHub CI:** run `42316534742` **PASS 31/31 host tests**
(7 November 2026, commit `066451ac`). This proves source transform
against the authentic startup *structure*, not an actual full generated
FM812 source/link (the latter remains available only on owner Mac).

**Rerun on Mac — exact same read-only/local build gates:**

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git pull --ff-only origin feature/beta124-drum-swap
python3 scripts/beta124_fm813_readonly_drum_bridge.py --source-only
python3 scripts/beta124_fm813_readonly_drum_bridge.py --link-review
```

Do **not** run `--package-review-only` or any updater until the
source and native link gates succeed and the new build is independently
reviewed. No physical FM813 flash or NOR write has occurred.

## FM813 native JieLi build STOP: generated Bass validator include — 7 November 2026

After the guarded boot-hook fix, the owner reran the original Mac
commands. The **source-only transform PASSED**:

```
PASS: SOURCE ONLY — NO PHYSICAL DRUM WRITES
App-tail BBD1: 0x5A000..0x91FFF | 229,376 B
NO MIDI / NO APP-RUNTIME NOR WRITES / NO M-UPGRADE
```

The first actual native JieLi C compiler invocation then STOPPED:

```
fatal error: 'Beta123_BK11B_DX7_BASS_VALIDATOR.c' file not found
#include "Beta123_BK11B_DX7_BASS_VALIDATOR.c"
```

**Confirmed cause:** FM812 was built in
`hardware/ac791n/build/beta123_dx7_bass_nor/`, where
`scripts/beta123_fm812_with_bass.py` generates both the parent
`FM812 ... SOURCE_ONLY.c` and a separate, included
`Beta123_BK11B_DX7_BASS_VALIDATOR.c`. FM813 inherited the latter
`#include` but compiled from its own new build folder. The actual
JieLi linker includes that *new folder*, not FM812's private build
folder. The shared `bk11b_bank.c` core is present; the generated
BBS1-aware validator must be staged locally too.

**Fix in `scripts/beta124_fm813_readonly_drum_bridge.py`:**
`stage_fm812_validator(root,out,source)` now runs in both
`--source-only` and `--link-review`, *before* invoking the native
compiler. It requires the exact single inherited `#include`, reads
the SHA-pinned original `hardware/ac791n/project/bk11b_bank.c`,
regenerates its BBS1 validator using the previously audited FM812
`beta123_fm812_with_bass.validator` logic, and compares byte-for-byte
with the **existing successful FM812 generated validator**. It also
requires the FM812 `Beta123_Bass_Review_Report.json` to authenticate
the file's SHA-256. Only then is an identical copy staged in the
FM813 build folder. It never alters the FM812 parent and refuses
stale/different staged files or symlinks.

**GitHub host CI**: run `42316968337` **PASS 34/34 tests**, including
three new generated-dependency integrity, repeat-staging and
tampering/refusal checks. This proves the missing include is
staged correctly in a simulated build folder. It is *not* evidence
that the FM813 Mac native linker now passes.

**Exact safe Mac rerun:**

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git pull --ff-only origin feature/beta124-drum-swap
python3 scripts/beta124_fm813_readonly_drum_bridge.py --source-only
python3 scripts/beta124_fm813_readonly_drum_bridge.py --link-review
```

Neither operation writes to FM-1 or runs M-UPGRADE. Do not flash any
FM813 candidate. The actual native link, linked-code size and RAM
remain the next required checkpoint.

## Owner Mac native JieLi link PASS — 7 November 2026

The owner ran `git pull --ff-only origin feature/beta124-drum-swap`
and both `--source-only` and `--link-review` on the actual Mac
checkout, after authenticating and staging the FM812 BBS1 validator.
**Both PASSED.** The actual JieLi compiler and linker completed:

```
PASS: SOURCE ONLY — NO PHYSICAL DRUM WRITES
PASS: NATIVE JIELI LINKED SOURCE REVIEW ONLY
App-tail BBD1: 0x5A000..0x91FFF | 229,376 B
Linked app: 340128 | RAM remaining: 3696 | bridge-to-bank gap: 11840
NO MIDI / NO APP-RUNTIME NOR WRITES / NO M-UPGRADE
```

| Gate | Actual | Threshold | Verdict |
| --- | ---: | ---: | --- |
| Native linked code | **340,128 B** | ≤ 343,776 B | PASS |
| ROM/app-tail gap | **11,840 B** | ≥ 8,192 B | PASS |
| Free RAM | **3,696 B** | ≥ 3,072 B | PASS |
| Program growth vs FM812 (338,992 B) | **1,136 B** | ≤ 4,784 B | PASS |
| Dedicated static BBD1 app-tail | **229,376 B** | exactly 56 × 4,096 B | PASS geometry |

The compiler emitted **eight non-fatal warnings**: four unused
variables in the previous DX7 section, one unused factory-name table,
one unused Bass undo variable and two missing-brace initializer
warnings in the existing `stagebf_onecopy.c` project subsystem.
They did not block compilation or linking. These warnings have not
yet been independently compared byte-for-byte with the parent FM812
compiler log; do not assert that no warnings changed.

**This is native MAC LINK success, not UFW packaging success and
not physical FM-1 playback.** The actual signed FWSC file and
independent reviewer report have not yet been generated or passed.
Current working physical FM812 and all four restored NOR sound banks
remain untouched.

Next **off-device** review-only steps, using the new custom Kick
`FM812_Drums_Pad01_Edited.bbdk`:

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
python3 scripts/beta124_fm813_readonly_drum_bridge.py \
  --package-review-only \
  --kit "$HOME/Documents/FM1 B-Boy/Drum Kits/FM812_Drums_Pad01_Edited.bbdk"

python3 scripts/beta124_fm813_independent_preflight.py
python3 scripts/install_beta124_fm813_companion.py --check
```

The app-tail drum image is deliberately static and JLFS
checksum-protected; **this is still not live per-pad replacement**.
Even if all three checks succeed, **DO NOT FLASH** without fresh
hardware trial approval, validated FM812 rollback, verified current
four-bank NOR backup and a functioning full FM813 recovery Companion.

## Owner Mac FM813 review packager report NameError — 7 November 2026

The owner passed the real native JieLi link (340,128 B app,
3,696 B RAM free, 11,840 B gap) and then ran the
`--package-review-only --kit "...FM812_Drums_Pad01_Edited.bbdk"`
command. The compiler returned the same eight non-fatal warnings,
but the host Python packaging function crashed at its **report
dictionary**:

```
NameError: name 'tail' is not defined
scripts/beta124_fm813_readonly_drum_bridge.py:
  package_parent() -> "free_after_bbd1":tail
```

**Confirmed cause:** previous refactoring moved the `tail`
local to `layout_app_image()` while `package_parent()` still
referenced that unbound name after its UFW/JLFS construction and
internal roundtrip checks. The actual post-BBD1 tail is
`APP_END - BBD1_END = 0x920DC - 0x92000 = 220 bytes`.
This was a **host report-generation bug**, not a JieLi build
failure or evidence of firmware boot success. The
`REVIEW_ONLY_DO_NOT_FLASH.fwsc` output and its complete
independent preflight **have not yet been confirmed**.

The fix introduces pure, unit-testable
`package_review_metrics(parent,firmware,linked,bank)`
with all report fields, explicit 220-byte JLFS tail, 8KiB
pre-bank reserve, full BBD1 length, SHA-256 digests and the
mandatory `flash_approved=False` and
`runtime_drum_write_enabled=False` status. The actual
`package_parent()` invokes this helper after finishing its
existing firmware package checks, avoiding inaccessible locals.
New regression test uses the **owner's exact 340,128-byte linked
size**, asserts 11,840-byte pre-bank gap, 220-byte post-bank tail,
and fails closed on link-size or image-size drift.

**GitHub host CI run `42318327312`: 35/35 tests PASS.**
The regression test includes the report-construction step that
previously threw NameError. The native JieLi Mac compiler
and exact owner FM812 FWSC packaging must still be rerun by
the owner; host CI does not recreate those artifacts.

**Next Mac command (off-device only; source/link already proved):**

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git pull --ff-only origin feature/beta124-drum-swap

python3 scripts/beta124_fm813_readonly_drum_bridge.py \
  --package-review-only \
  --kit "$HOME/Documents/FM1 B-Boy/Drum Kits/FM812_Drums_Pad01_Edited.bbdk"

# Run only if packaging returns PASS:
python3 scripts/beta124_fm813_independent_preflight.py

# Also verify a separate, COMPLETE recovery Companion clone can be prepared:
python3 scripts/install_beta124_fm813_companion.py --check
```

Nothing above sends MIDI, flashes or modifies physical user NOR.
**Do not use M-UPGRADE for any FM813 review image.** A completed
package still needs independent review, verified sound-bank
restore capacity and fresh owner authorization before physical trial.

## Owner Mac independent package preflight STOP — 7 November 2026

The user ran `scripts/beta124_fm813_independent_preflight.py` after
the earlier FM813 review-only packaging attempt, and also ran the
separate full Companion `--check`. The outcomes were:

```
STOP FM813 PRE-FLIGHT: STOP independent FM813 preflight:
source lost original drum arrays or mount

PASS: full FM812 Companion with A/B/C, DX7/Bass and 16-drum editor
PASS: FOUR verified transfer clients prepared for FM-1_813 (offline)
PASS: new full FM813 Companion destination available:
  ~/Applications/B-Boy Companion Beta 1.2.4 FM813 Drum Bridge.app
NO USB / NO NOR DEVICE WRITES / NO M-UPGRADE
```

**Confirmed root cause of the firmware-review STOP:** the source
check used `source.count(b"BB_DRUM_KICK[")==1`. Authentic
historical C source legitimately contains **two** occurrences:
the `static const uint8_t BB_DRUM_KICK[5122] = { ... }`
declaration **and** the `_Static_assert(sizeof(BB_DRUM_KICK) /
sizeof(BB_DRUM_KICK[0]) == 5122u, ...)` compile-time length
assertion. The bank mount and kick original ROM were not proven
missing; this was a false rejection from overly broad substring
matching.

The independent preflight now has a dedicated
`verify_original_drum_declarations()` gate that confirms:
every one of the **16 exact original static C array declarations**
appears exactly once with its expected original length; the
read-only BBD1 bridge include appears once; the boot mount call
appears once; the writable-in-RAM 16-voice pointer and length
tables are present. Subsequent independent stages still verify
all original **linked ROM audio bytes**, bank CRCs, app.bin/JLFS
CRCs and protected manufacturer/UFW regions. No guard has
been disabled; the false-positive test was replaced by stricter,
more precise checks.

Five new host regression tests validate authentic C declarations
with their legitimate `sizeof([0])` references and reject
missing, duplicated, length-modified or corrupted guard anchors.
**GitHub Actions run `42318758668` PASS, 40/40 host tests**
(7 November 2026, commit `ed960689`).

The user's existing FM813 review-only candidate got as far as
the source validation stage, after successful checks on its FWSC
identity, protected members, JLFS CRCs and BBD1 bank. This does
**not** yet establish complete independent preflight success:
the linked ROM fallback and final region-diff checks still need
to run.

The separate full FM813 recovery Companion preflight PASSED
as a *new destination check*; the clone has not yet been installed
or physically tested.

**Only rerun the independent preflight now** — no reason to
recompile or recreate a review candidate which already passed
earlier package-stage checks:

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git pull --ff-only origin feature/beta124-drum-swap
python3 scripts/beta124_fm813_independent_preflight.py
```

Still **DO NOT FLASH** FM813. The owner-proven FM812 firmware,
original 16 sounds and all saved 4-bank NOR backups remain
the working rollback. Any physical trial requires separate
explicit approval, backup validation and recovery readiness.

## Owner Mac complete independent FM813 preflight PASS — 7 November 2026

**The owner independently decrypted and verified the actual FM813 review-only
FWSC successfully ON THE MAC.** This is separate from the Linux CI host tests
and the earlier native JieLi link:

```
PASS INDEPENDENT FM813 APP-TAIL REVIEW PREFLIGHT
FM812 parent: e62d47cb1456b1bee5dddda90947da79722d046e2bbff423e8d5b971655038aa
FM813 review: 061d6afb64590ef31a2f05eccaed27f9e2cab9c56476da9e37377e52afc0c162
Native app bytes: 340128 max: 343776
BBD1 bank: physical 0x5A000..0x91FFF, 56 sectors
15+1 original ROM fallback sounds preserved: 16
Static BBD1 image SHA256: 93aa1902440805e70aeb40d41ceec128175833ecaae325c05bc3958daa4f54db
Original JLFS geometry + boot/CFG/VM/UFW members preserved
NOT FLASH APPROVED, NO USB/NOR DEVICE ACCESS
```

The independent review validated all original ROM sample bytes in the
linked program, BBD1 sample/header CRCs, UFW identity, app.bin and app-area
JLFS CRCs, and byte protection outside the permitted app and two headers.
It **does not establish physical playback or NOR preservation across
M-UPGRADE**. This bank remains a static asset inside the CRC-covered app
partition; no live drum-writing service is authorised.

### Final recoverability checkpoint — new read-only guard

`scripts/beta124_fm813_recovery_readiness.py` combines ALL of:

1. Exact `FM812` double-read, four-bank backup manifest, matching SHA-256
   digests of `A.ulaw`, `B.ulaw`, `C.ulaw` and
   `dx7_bass_bank.bin`, with fully valid **50 DX7 + 10 Bass** bank.
2. Exact one-sound edited kit: **only internal voice 7 / physical key 01
   Kick changed**, the other 15 remain byte-identical to original ROM.
3. The verified one-Kick BBD1 image SHA is **identical to the static
   BBD1 embedded in the independently reviewed FM813 FWSC**.
4. A separately installed **complete FM813 recovery Companion** verified
   against the source full FM812 Companion, including four approved
   identity gates and unchanged drum edit panel.
5. It reruns the complete FM813 independent JLFS/UFW/ROM preflight and
   checks review-only/no-write status again.

GitHub CI `42320595161` **45/45 host tests PASS**, including five new
off-device recoverability tests. These tests use *synthetic* backup data
for malformed/double-read/hash negative cases and never claim physical
device transfer validation.

The user previously completed
`scripts/install_beta124_fm813_companion.py --check`
and got **PASS for a new destination available**. This is not equivalent
to installing and running that app. The next stage is **off-device only**:

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git pull --ff-only origin feature/beta124-drum-swap

# Create the SEPARATE full FM813 restoration Companion app (not FM812
# and not a replacement for the working full Companion).
python3 scripts/install_beta124_fm813_companion.py --install
python3 scripts/install_beta124_fm813_companion.py --check

# Verify the same original one-Kick image is actually in the review
# firmware, and all four old physical NOR banks can be restored.
python3 scripts/beta124_fm813_recovery_readiness.py \
  --backup-dir "$HOME/Documents/FM1 B-Boy/FM812_PostRestore_NOR_Backups/FM812_NOR_20261105T152525455016Z" \
  --kit "$HOME/Documents/FM1 B-Boy/Drum Kits/FM812_Drums_Pad01_Edited.bbdk"
```

The named backup directory is the previously confirmed owner physical
FM812 double-read snapshot; if it has been moved or later NOR content
has changed, use the current validated double-read snapshot directory
instead. A historical valid backup does not prove the current physical
banks still match. All three steps are Mac file operations only;
the final check explicitly prints **NOT FLASH APPROVED**.
If the clone already exists, **do not rerun --install**: `--check`
verifies it without overwriting.

The separate FM813 Companion is intended for **recovery readiness**,
not automatic NOR restoration. If a future owner-authorised firmware
trial triggers the earlier M-UPGRADE NOR bank erasure, use separately
approved guarded per-bank restore/readback. **NO FM813 FLASH has
occurred**. A physical trial still requires specific fresh owner
approval, physical backup verification and documented rollback.

## OWNER MAC FM813 final off-device recovery readiness PASS — 7 November 2026

The owner executed the complete real-Mac
`scripts/beta124_fm813_recovery_readiness.py` using their edited
`FM812_Drums_Pad01_Edited.bbdk` and existing **physical double-read**
FM812 backup at
`~/Documents/FM1 B-Boy/FM812_PostRestore_NOR_Backups/FM812_NOR_20261105T152525455016Z`.

**Result: `PASS OFF-DEVICE FM813 RECOVERY READINESS`**, preceded by a
fresh **`PASS INDEPENDENT FM813 APP-TAIL REVIEW PREFLIGHT`**
inside the same invocation. These are owner-Mac checks of the
ACTUAL files, not mock CI assertions.

| Item | Owner-confirmed bytes / SHA-256 |
| --- | --- |
| A.ulaw | 76,800 B · `46e92073fa42a1b2851534b64a6a6a2bda8907e939922cfbf3a52b01093ce4cc` |
| B.ulaw | 76,800 B · `ec9e2b47fc571a18572e7f3610fb02a998932f63003081fdc692c8dff20af91a` |
| C.ulaw | 76,800 B · `eca988e50b53abbcd1864a0ac254fe6f7413c0a4aa855f25e8802296ffa67e14` |
| DX7+Bass BK11+BBS1 | 8,192 B · `094120696ccf1f4d92ba7e6c1dc21ffa84bfdab00153d0dde2a56051030465f0` |
| Owner's custom key 01 Kick (voice 7) | `4e9f93d408120f12e72948386029b2cba1881bde9a82329b3a5c956fb246b00b` |
| 16-voice BBD1 image | `93aa1902440805e70aeb40d41ceec128175833ecaae325c05bc3958daa4f54db` |
| Working FM812 parent FWSC | `e62d47cb1456b1bee5dddda90947da79722d046e2bbff423e8d5b971655038aa` |
| FM813 review-only candidate FWSC | `061d6afb64590ef31a2f05eccaed27f9e2cab9c56476da9e37377e52afc0c162` |

Checks passed: the stored four-bank **double-read manifest and SHA-256**,
all 50 DX7 + 10 Bass voices in the backup, 15 unaltered original drum
sounds and ONLY the edited physical Kick on key 01, exact BBD1 image
agreement with the reviewed encrypted FM813 FWSC, original JLFS/UFW
geometry and OEM regions, and **separately installed and verified full
FM813 recovery Companion** at
`~/Applications/B-Boy Companion Beta 1.2.4 FM813 Drum Bridge.app`.
The original FM812 Companion has not been overwritten.

The output explicitly says:
`NOT FLASH APPROVED / NO USB / NO NOR WRITE / NO M-UPGRADE`.

### Final physical device preflight before a separately approved trial

The Nov 5 backup was valid when captured but **does not attest to the
unit's NOR contents on Nov 7**. Before attempting a physical FM813
installation, close any application currently using the MIDI port,
attach working FM812 as **Felucca** and take a fresh **READ-ONLY
double-read physical snapshot** (NO BEGIN/DATA/COMMIT/ERASE):

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
python3 scripts/beta123_backup_restored_fm812.py --port Felucca
```

It creates a **new** timestamped four-bank snapshot and prints each
SHA-256. Compare the newly read banks with those in the previous
Nov 5 manifest; if changed, preserve **both** sets and treat the new
snapshot as the restore source. Copy the backup folder to a separate
disk before a firmware trial. Do NOT skip or overwrite this step.
The firmware recovery package remains the known working FM812
`FM-1_812`, authenticated by the SHA-256 above.

The controlled experiment, after **specific fresh owner approval**,
would be (1) preserve verified backups and FWSC hashes, (2) physically
install only the already reviewed static `FM-1_813` candidate through
the separate owner-operated recovery method, (3) check boot and
custom Kick key 01 / original other 15, (4) check sequencer, effects,
project persistence, A/B/C and 50+10 DX7/Bass, (5) restore affected
NOR banks one at a time with the **complete FM813 recovery Companion**
and a verified readback / power cycle as required, and (6) if
boot/audio regress, revert to exact FM812 plus full NOR restore.
Do not assume M-UPGRADE preserves sound NOR: it previously invalidated
the four banks. FM813 bridge has **no live per-pad write path**.

**NO physical firmware installation has happened yet; PR remains draft.**
A positive read-only snapshot and separate owner approval are still
required before a hardware trial.

## Fresh owner FM812 double-read hardware backup VERIFIED — 7 November 2026, 10:15 GMT

The owner ran the actual physical `Felucca` read-only snapshot command,
`python3 scripts/beta123_backup_restored_fm812.py --port Felucca`,
against the **working FM-1_812 unit**. It independently read each
A/B/C sound bank and the shared DX7+Bass bank **twice**; all four
double-reads matched and a fresh timestamped archive was created:

```
~/Documents/FM1 B-Boy/FM812_PostRestore_NOR_Backups/
  FM812_NOR_20261107T101510247758Z
```

| Bank | Size | 7 Nov 2026 snapshot SHA-256 | 5 Nov backup comparison |
| --- | ---: | --- | --- |
| A.ulaw | 76,800 B | `46e92073fa42a1b2851534b64a6a6a2bda8907e939922cfbf3a52b01093ce4cc` | **EXACT MATCH** |
| B.ulaw | 76,800 B | `ec9e2b47fc571a18572e7f3610fb02a998932f63003081fdc692c8dff20af91a` | **EXACT MATCH** |
| C.ulaw | 76,800 B | `eca988e50b53abbcd1864a0ac254fe6f7413c0a4aa855f25e8802296ffa67e14` | **EXACT MATCH** |
| dx7_bass_bank.bin | 8,192 B | `094120696ccf1f4d92ba7e6c1dc21ffa84bfdab00153d0dde2a56051030465f0` | **EXACT MATCH** |

Physical bank metadata: **50 DX7 + 10 Bass voices**, format
**BK11+BBS1**. The owner output explicitly says **NO DEVICE WRITE,
NO FIRMWARE FLASH**. These matching physical hashes close the
previously outstanding question about whether physical FM812
sound banks had changed since the 5 November backup.

All earlier Mac firmware gates remain passed: native JieLi FM813
link (340,128 app bytes; 3,696 RAM free), independent `FM813`
FWSC validation and static BBD1 embedded-image hash,
single-key-01 Kick preservation, and full installed recovery
Companion with four firmware identity gates. The FM812 parent
FWSC is pinned at SHA-256
`e62d47cb1456b1bee5dddda90947da79722d046e2bbff423e8d5b971655038aa`
and the experimental, still REVIEW-ONLY FM813 FWSC at
`061d6afb64590ef31a2f05eccaed27f9e2cab9c56476da9e37377e52afc0c162`.

### Controlled hardware-trial GO/NO-GO (not automatic)

**Physical NOR backup / recovery readiness: PASS, but physical
firmware installation is NOT YET APPROVED.**

Before the owner explicitly approves a firmware trial, preserve a
second off-Mac copy of the fresh backup folder and original FM812
rollback package and verify the copy. In the proposed first
experimental trial, the separate FM813 firmware app would only
mount/read the **static** BBD1 kit embedded in CRC-protected
`app.bin`. It **does not** perform a live one-pad transfer.

Known risks: first physical boot may fail; manufacturer's
M-UPGRADE may again erase/replace the four user NOR banks,
requiring A/B/C and 50+10 DX7/Bass bank restoration with the
separately installed complete FM813 recovery Companion.
The first sound check should confirm Kick on physical key 01
and all other 15 original drums; subsequent checks cover sample
slots, sequencing, FX, saved projects and DX7/Bass. If anything
fails, preserve the symptoms, use the authenticated FM812
rollback image and re-provision all four banks from the fresh
double-read snapshot before further experiments.

**Trial decision:** Await fresh, explicit owner approval to
flash the exact reviewed FM813 candidate. No GitHub code or
ChatGPT action in this checkpoint flashes, erases, sends USB/MIDI
writes or changes the installed FM812. PR #4 remains draft.

## OWNER APPROVED first controlled FM813 physical trial — 7 Nov 2026

After the 7 Nov 10:15 physical FM812 double-read A/B/C+DX7/Bass
backup returned four SHA-256 matches against the 5 Nov snapshot,
the owner explicitly said **"Happy to move on :)"** in response to
the request for permission to start the controlled FM813
hardware-flash stage.

This is authorisation to **prepare and attempt the exact already
reviewed static FM813 firmware** via the owner's previously
successful manufacturer's M-UPGRADE workflow. It is NOT a request
to change other NOR partitions, create a new firmware build, erase
settings as a separate operation or enable an automatic MIDI
drum-bank writer. No device-side operation is performed by the
repository or ChatGPT.

### Pinned contents — ONLY these are authorised

- \`FM-1_813\` static Kick manual-trial FWSC:
  SHA-256 \`061d6afb64590ef31a2f05eccaed27f9e2cab9c56476da9e37377e52afc0c162\`;
  app linked 340,128 B, 3,696 B RAM free; full firmware
  native link and independent JLFS/UFW/16-ROM/BBD1 audit PASS.
- Known-good \`FM-1_812\` rollback FWSC:
  SHA-256 \`e62d47cb1456b1bee5dddda90947da79722d046e2bbff423e8d5b971655038aa\`.
- Fresh 7 Nov 10:15 physical FM812 double-read restore set:
  \`FM812_NOR_20261107T101510247758Z\`, exactly A/B/C
  (76,800 B each) and combined DX7+Bass 8,192 B
  (50 DX7 + 10 Bass), with exact individually pinned SHA-256
  values earlier in this report.
- Original edited \`FM812_Drums_Pad01_Edited.bbdk\`:
  **one custom physical key 01 Kick only**, 15 unchanged
  original ROM drums, embedded BBD1 SHA-256
  \`93aa1902440805e70aeb40d41ceec128175833ecaae325c05bc3958daa4f54db\`.

### NEW exact-copy staging utility — no hardware changes

\`scripts/beta124_fm813_prepare_manual_trial.py\` does **NOT**
run M-UPGRADE. The utility revalidates the original FM812
rollback, FM813 candidate and its BBD1 content through the
independent review; the original custom kick and all four freshly
verified physical sound backup hashes; and the installed complete
FM813 recovery Companion. Then it creates a **new, no-overwrite
Mac-only directory** with exact byte-identical, SHA-checked
trial and rollback \`.fwsc\` copies, edited \`.bbdk\`, the entire
4-bank restore set and \`TRIAL_FILES_SHA256.json\`.
The original files, original FM812 Companion, source repository
build products and device are untouched.

**GitHub CI:** \`42364935246\` **50/50 host tests PASS**,
including five new exact SHA/no-overwrite/tampering tests for
this *manual staging* tool. No host test can prove the real
hardware will boot or that M-UPGRADE will preserve NOR banks.

On owner's Mac:

\`\`\`bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git pull --ff-only origin feature/beta124-drum-swap

# This is LOCAL FILE STAGING, not a firmware flash.
python3 scripts/beta124_fm813_prepare_manual_trial.py --prepare

# Read-only re-verification of the new trial folder:
python3 scripts/beta124_fm813_prepare_manual_trial.py --verify
\`\`\`

If both report PASS, the new bundle contains:

\`\`\`
~/Documents/FM1 B-Boy/FM813_First_Hardware_Trial/
  FM813_Custom_Kick_MANUAL_TRIAL.fwsc
  FM812_Known_Good_ROLLBACK.fwsc
  FM812_Drums_Pad01_Edited.bbdk
  FM812_PreTrial_Four_Bank_Backup/
      manifest.json, A.ulaw, B.ulaw, C.ulaw, dx7_bass_bank.bin
  TRIAL_FILES_SHA256.json
  TRIAL_AND_ROLLBACK_README.txt
\`\`\`

**Do not regenerate FM813 with a new compiler or repacker now**:
doing so could change its trusted firmware SHA and invalidate
previous tests. The staging script **only copies exact bytes**.

### Manual owner-operated M-UPGRADE and observation protocol

1. Verify the trial folder and copy it, including rollback
   and sound backups, to a separate drive before proceeding.
2. Disconnect any Companion/DAW that holds the FM-1 MIDI port.
   Keep stable device power and USB during the whole update.
3. Open the SAME manufacturer's M-UPGRADE procedure previously
   used successfully for FM812; select **only**
   \`FM813_Custom_Kick_MANUAL_TRIAL.fwsc\` from the prepared
   folder. Do not select \`.bbdk\`, \`.bbd1\`, \`FW812\` or any
   older/superseded candidate. Manufacturer UI steps can vary;
   follow the proven device upgrade process, rather than
   inventing new key combinations or flash utilities.
4. Do not interrupt installation. When the updater reports
   completion, let the hardware reboot normally. If updater
   indicates failure, STOP and preserve its exact message,
   without trying unreviewed flash tools or NOR writers.
5. **First checkpoint: physical boot/display and FM-1_813
   identity.** Check the output with comfortable monitor volume,
   tap physical **pad 01 Kick**, and compare pads 02–16. This
   prototype should sound the single custom kick plus 15
   original drums. Report if Kick is original, silent, clipped,
   changed, or correct.
6. Next test sequencer playback, tempo/transport, project
   SAVE/LOAD and effects. Check all three A/B/C sample tracks,
   DX7 and Bass. If banks are missing after M-UPGRADE, do
   **not** assume the static BBD1 bridge is responsible:
   the earlier FM812 update also invalidated user NOR banks.
   Restore only with the **complete FM813 Companion**, explicit
   one-bank-at-a-time action, the verified snapshot and readback.
7. If FM813 fails to boot / functions regress, avoid further
   changes; use the known previous M-UPGRADE recovery procedure
   (only if accessible) to restore the exact **FM812 rollback
   FWSC**, then restore all four NOR banks and verify twice as
   needed. No firmware is guaranteed recoverable solely from
   successful host checks.

**Record result before any other code change:** M-UPGRADE
status, FM-1_813 identity, custom pad 01 sound, untouched
drums, sample A/B/C, 50 DX7 and 10 Bass bank availability,
and any boot/error details. Do not perform an in-place BBD1
app-tail write: it would invalidate the app and app-area
JLFS CRCs. **This trial cannot establish live sample swapping.**

## M-UPGRADE same-identity refusal: FM814 corrected version — 7 November 2026

### Owner's hardware/updater feedback

After approval of the manual FM813 trial and creation of its
local trial bundle, the user reported **M-UPGRADE refuses the
firmware because it regards version 813 as the same version as the
previous upgrade**. The updater did **not** install the new
image in this attempt. The user also confirmed from previous
firmware installations that **ALL sound banks and patches were
lost and had to be restored** (not just a single bank).

This is a known M-UPGRADE behaviour: it can refuse a package
whose **UFW firmware identity** is identical to the currently
installed/pending identity. Renaming the file cannot fix this.
The AC791N FWSC stores an 8-character identity in the 20
interleaved wrapper name bytes as well as two software identity
strings in the linked program. Both must be consistent.

**Do not assume the device still identifies as FM812.** The
earlier physical 7 Nov 10:15 snapshot established FM812 at that
instant, but the user has subsequently reported an updater
same-version collision with 813. The new read-only device probe
identifies the *current* installed firmware before another
attempt; do not assume or overwrite.

### FM-1_814 identity-only repack (NO new audio code)

`scripts/beta124_fm814_distinct_identity.py` takes ONLY
the previously independently audited **EXACT FM813** firmware
SHA-256
`061d6afb64590ef31a2f05eccaed27f9e2cab9c56476da9e37377e52afc0c162`,
reruns its independent UFW/JLFS/ROM/BBD1 review, then constructs
an FM-1_814 review candidate by changing **only two native
program identity bytes** (`FM-1_813` → `FM-1_814`)
and the 8-character UFW product identity. It recomputes the
two required JLFS CRC16 records and UFW checksums; no firmware
instruction, RAM allocation, 16 drum sounds, original ROM
fallback, OEM/CFG/VM region, or other UFW members change.
Original firmware images are never overwritten or recompiled.

**No trusted FM814 SHA-256 exists yet** until the owner
generates and independently verifies the new package on their
Mac. The new image must not be treated as the previously
audited FM813 FWSC just because the code is otherwise identical.

`scripts/beta124_fm814_independent_preflight.py`
independently decrypts/compares both FWSC files, validates
the exact two app identity byte differences, checks unchanged
BBD1 audio SHA
`93aa1902440805e70aeb40d41ceec128175833ecaae325c05bc3958daa4f54db`,
all 16 original linked ROM samples and **only physical pad
01 Kick** changed in the image, regenerated JLFS CRCs and
original manufacturer/VM, plus the distinct complete UFW
wrapper identity. It prints the new SHA-256 for owner review.

### Full Companion compatibility + files stay inside repo

`scripts/install_beta124_fm814_companion.py` clones the
**installed full FM813 Companion** into its own FM814 native
Mac app, changing ONLY the existing four A/B/C, recovery,
DX7+Bass and integrated Bank Transfer identity gates. It
preserves the original complete Companion, source FM812
and FM813 apps, 16-drum editor and all other tabs. Its
`--check` is read-only and `--install` refuses to
overwrite an existing application.

`scripts/beta124_fm814_prepare_manual_trial.py`
(after both independent FWSC and installed-app gates pass)
prepares the manual trial under **this Git checkout**:

```
hardware/ac791n/build/beta124_fm814_distinct_identity/
  BBOY_Beta_1_2_4_FM-1_814_DRUM_APP_READONLY_REVIEW_ONLY_DO_NOT_FLASH.fwsc
hardware/ac791n/build/beta124_fm814_manual_trial/
  FM814_Custom_Kick_MANUAL_TRIAL.fwsc
  FM812_Known_Good_ROLLBACK.fwsc
  FM812_Drums_Pad01_Edited.bbdk
  FM812_PreTrial_Four_Bank_Backup/
    manifest.json, A.ulaw, B.ulaw, C.ulaw, dx7_bass_bank.bin
  FM814_Trial_SHA256_Manifest.json
  MANUAL_TRIAL_README.txt
```

The repository's **.gitignore already ignores every
`build/` directory**, including the above, to prevent
large firmware and personal sample-bank files entering Git
history. The previous trial folder under
`~/Documents/FM1 B-Boy` was intentionally separated from
version control and remains untouched, but the owner prefers
working files inside their repository. All new FM814 trial
outputs therefore live in the git-ignored repo build folder.
**Keep the independent original physical NOR backups outside
the repo too**; `git clean -fdx`, checkout deletion or
disk cleanup could erase the ignored build copies.

**Automated CI on 7 Nov 2026: GitHub Actions run
`42367180112`, PASS 60/60 host tests**, including complete
synthetic AC791N UFW/JLFS FM813→814 rewrap, separate
independent diff/ROM/BBD1 verification, no-clobber
full Companion cloning and in-repo manual bundle staging.
These tests cannot prove that the manufacturer's Mac
M-UPGRADE accepts the actual FM814 package or that physical
audio works. NO device firmware flash was performed by
these scripts.

### Exact new off-device Mac verification order

Close M-UPGRADE and all Companions holding the MIDI port.

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git pull --ff-only origin feature/beta124-drum-swap

# Single safe read-only ID request: confirms whether physical
# FM-1 currently reports FM-1_812, FM-1_813 or something else.
python3 scripts/beta124_fm814_readonly_identity_probe.py --port Felucca

# Rewrap audited FM813 as distinct FM814 without compiling audio code.
python3 scripts/beta124_fm814_distinct_identity.py --package-review-only

# Completely independent FM814 firmware review and printed new SHA-256.
python3 scripts/beta124_fm814_independent_preflight.py

# Verify separate FULL FM814 recovery app can be cloned.
python3 scripts/install_beta124_fm814_companion.py --check

# Only if above PASS and app does NOT already exist:
python3 scripts/install_beta124_fm814_companion.py --install
python3 scripts/install_beta124_fm814_companion.py --check

# Only after every earlier gate passes:
python3 scripts/beta124_fm814_prepare_manual_trial.py --prepare
python3 scripts/beta124_fm814_prepare_manual_trial.py --verify
```

**STOP and share the FM814 independent-preflight output
(and USB identity result) before selecting anything in
M-UPGRADE.** Do not flash any existing `FM813` file
again. Once identity, review, full Companion and staged
trials all pass, proceed with the separately owner-approved
single manual M-UPGRADE of the **distinct**
`FM814_Custom_Kick_MANUAL_TRIAL.fwsc`, preserving
the independent sound/project backups.

### Restore ALL four sound banks and any separate projects

For this first physical FM814 test, assume successful M-UPGRADE
will clear/disable **all A/B/C sample banks and the entire
shared DX7+Bass patch bank**, based on the user's previous
hardware experience. The pinned 7 Nov double-read archive
has all four: A, B, C (76,800 bytes each) and
DX7+Bass (8,192 bytes, 50+10 voices).
Their hashes matched the 5 Nov backup byte-for-byte.

That four-file snapshot **does not necessarily include
saved project/song structures, non-DX7 device settings or
other external patches**. Before changing firmware, export
those separately through the existing Companion
project/backup controls where supported, or preserve
existing project files. Do not assume a sound-bank restore
also restores projects or settings.

After an owner-performed FM814 upgrade, FIRST check
boot and identity `FM-1_814`, physical Kick pad 01 and
the other 15 ROM drums. If A/B/C or DX7+Bass are missing,
restore deliberately one bank at a time with the
**full FM814 Companion**, check receipts/readback,
power-cycle and re-verify. Preserve FM812 rollback
FWSC (SHA `e62d47cb1456b1bee5dddda90947da79722d046e2bbff423e8d5b971655038aa`)
and the original four files off-device.

**The new FM814 candidate is NOT YET independently reviewed
ON THE OWNER MAC. Do not flash until its Mac audit passes.**

## OWNER MAC FM814 identity / independent firmware preflight PASS — 7 November 2026

The owner's actual USB MIDI identity-only request returned:

```
PASS: PHYSICAL FM-1 FIRMWARE IDENTITY (READ ONLY): FM-1_813
PASS: reviewed FM-1_814 uses a DISTINCT UFW/device identity.
```

**Important change to the hardware assumptions:** the unit currently
reports **FM-1_813**. This does not identify *which* FM813 image is
installed, whether it has the custom drum bank, or which user sounds
survived the installation. Do **not** assume physical FM812 remains
installed just because its four banks matched a previous Nov 7 backup.

On the same owner Mac, `beta124_fm814_distinct_identity.py
--package-review-only` and
`beta124_fm814_independent_preflight.py` **both passed**:

```
PASS: FM814 VERSION-COLLISION REVIEW PACKAGE — NO FLASH
PASS INDEPENDENT FM814 DISTINCT-IDENTITY REVIEW PREFLIGHT
FM813 approved FWSC SHA256: 061d6afb64590ef31a2f05eccaed27f9e2cab9c56476da9e37377e52afc0c162
FM814 verified FWSC SHA256: 33df635e4c71dd8a661a7522165d9541a8081edd08abe0fe042abbfc55c3fad7
BBD1 SHA256: 93aa1902440805e70aeb40d41ceec128175833ecaae325c05bc3958daa4f54db
Two edited compiled app identity byte offsets: 0x4D3B3 and 0x4DE36
Original 16 ROM fallback samples: byte-exact
JLFS app geometry, OEM boot/CFG/VM/UFW members: preserved
NO RECOMPILATION / NO FLASH APPROVED / NO DEVICE ACCESSED
```

The new manual staging script now requires **exact FM814 SHA-256
`33df635e4c71dd8a661a7522165d9541a8081edd08abe0fe042abbfc55c3fad7`**
from the owner's independent Mac check before creating
`hardware/ac791n/build/beta124_fm814_manual_trial/`. This
re-checks the package, the original one-Kick source archive, current
four-bank backed-up hashes, and installed complete FM814 Companion,
with no hardware flash or sound-bank writes.

**Final CI** after pinning: GitHub Actions run `42369360965`
**61/61 tests PASS**. The tests still cannot establish that physical
FM814 audio works or that M-UPGRADE will accept any downgrade.

### Next checks (Mac files only; no updater yet)

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git pull --ff-only origin feature/beta124-drum-swap
python3 scripts/install_beta124_fm814_companion.py --check
# ONLY if the previous check says the new destination is AVAILABLE:
python3 scripts/install_beta124_fm814_companion.py --install
python3 scripts/install_beta124_fm814_companion.py --check
python3 scripts/beta124_fm814_prepare_manual_trial.py --prepare
python3 scripts/beta124_fm814_prepare_manual_trial.py --verify
```

Both trial and rollback packages and the saved four-bank backup will
then reside under the **Git-ignored build directory** while untouched
source backups remain outside the checkout. Save projects/settings
separately where possible. From the owner's previous experience,
expect to restore **all four** sample/synth sound banks after a
successful firmware update.

**Rollback limitation:** M-UPGRADE's rejection of a same-version
image demonstrates an identity restriction, but does NOT prove that
the updater permits downgrading from FM814 to FM812. The exact
FM812 FWSC and four-bank backups are available; a bootloader
recovery/downgrade route is **not yet verified from FM814**. Do not
regard those files alone as a guaranteed boot recovery path.

**The FM814 candidate has been independently verified OFF-DEVICE;
no user action in these steps installs firmware.**

## 7 Nov 2026 FM814 read-only restore-preflight local Python import fix

The owner ran `scripts/beta124_fm814_restore_transport_preflight.py`
after successful FM814 custom Kick01 playback and received:
`STOP FM814 restore preflight: No module named 'bboy_dx7_wire_legacy'`.

This is an **OFF-DEVICE checker import-path error**. The installed
full Companion contains `bboy_dx7_wire_legacy.py` adjacent to
`bboy_dx7_wire.py`, but `runpy.run_path` does not add that
runtime directory to Python's import search path automatically.
The missing module error **does not establish whether the
installed DX7/Bass codec accepts the BBS1 bank**.

A narrow source fix to
`scripts/beta124_fm814_restore_transport_preflight.py`
requires the installed helper file, temporarily includes the
installed CompanionRuntime folder **only while loading and running
its read-only bank validator**, restores the original import path,
and clears a newly imported legacy helper. No installed app,
backup, NOR, MIDI or firmware data are modified.

**GitHub Actions 42384497209 PASS 66/66**, including synthetic
tests exercising a real sibling-module import, BBS1 pass,
legacy-only BBS1 rejection, missing helper and mismatched A/B/C
identity.

Owner Mac next step (read-only, no device connection needed):

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git pull --ff-only origin feature/beta124-drum-swap
python3 scripts/beta124_fm814_restore_transport_preflight.py
```

If a NEW STOP appears, report the complete output before any
DX7/Bass physical transfer. Do **not** replace the combined
50 DX7+10 Bass bank with the legacy DX7-only image.

## FIRST PHYSICAL CUSTOM KICK CONFIRMED — FM-1_814

**7 November 2026: owner reports definitive custom Kick01 playback on
physical FM-1 after manufacturer M-UPGRADE installed FM814.** The
new Kick is noticeably punchier than the original. This confirms the
first static BBD1 app-tail sample change is audible on real hardware,
and physical FM814 firmware boot/audio works. It does NOT establish
live per-pad sample transfers: the 56-sector 224 KiB BBD1 bank remains
embedded in checksum-protected app.bin.

Owner also confirms **sample A/B/C and shared DX7+Bass banks are no
longer available after M-UPGRADE**, consistent with the prior firmware
upgrade behaviour. Do not confuse these independent user NOR banks
with the custom Kick stored inside app.bin. The 7 Nov original
double-read four-bank backup has all files and matching SHA-256:
`A.ulaw` 46e92073fa42a1b2851534b64a6a6a2bda8907e939922cfbf3a52b01093ce4cc;
`B.ulaw` ec9e2b47fc571a18572e7f3610fb02a998932f63003081fdc692c8dff20af91a;
`C.ulaw` eca988e50b53abbcd1864a0ac254fe6f7413c0a4aa855f25e8802296ffa67e14;
`dx7_bass_bank.bin` 094120696ccf1f4d92ba7e6c1dc21ffa84bfdab00153d0dde2a56051030465f0.
The combined shared bank has **50 DX7 + 10 Bass**, BK11+BBS1.

### Important restore-transport compatibility gate

The older checked-in `companion/bboy_dx7_wire.py` treats an entire
post-DX7 region as `FF` padding and **rejects BK11+BBS1**. The
installed FM814 full Companion is a clone of the existing working
FM812 → FM813 app, and may contain its own newer local validator;
the earlier clone checks did not prove its actual installed wire
module would accept a combined 50-DX7 +10-Bass bank.

**New** `scripts/beta124_fm814_restore_transport_preflight.py`
checks the saved exact 7 Nov physical four-bank manifest and all
SHA-256 digests, the installed complete FM814 Companion and
FM-1_814 identity client, then executes **only** the installed
`bboy_dx7_wire.py` file/byte validator on the original
`dx7_bass_bank.bin`. It confirms the existing Bank Transfer DX7
UI routes to the validated wire. It performs NO USB/MIDI traffic,
no flash, no NOR writes, no automatic changes to the Mac app.

GitHub Actions run `42371296993` **65/65 offline host tests PASS**,
including a combined-bank compatible-wire fixture and a fixture
that deliberately rejects legacy non-FF BBS1 padding.

**Run this OFF-DEVICE before any bank restore:**

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git pull --ff-only origin feature/beta124-drum-swap
python3 scripts/beta124_fm814_restore_transport_preflight.py
```

If it returns **`PASS FM814 READ-ONLY FULL FOUR-BANK RESTORE PREFLIGHT`**,
the installed full FM814 Companion's transport is compatible with
the exact saved BK11+BBS1 bank; user may then perform deliberate
per-bank A/B/C + shared DX7/Bass restore from
`hardware/ac791n/build/beta124_fm814_manual_trial/FM812_PreTrial_Four_Bank_Backup/`
with *physical* HOME+SELECT confirmation and a complete readback for
each bank. The original 7 Nov off-repo four-bank backup remains
untouched. Reboot and check playback after each bank as appropriate.

If it returns **STOP**, **do not send the DX7/Bass bank yet**:
inspect the exact reason and repair the full Companion's BBS1
validator and transfer path before any NOR write. A BBS1 bank must
not be replaced with a DX7-only 50-voice image, which would lose
all ten Bass voices. No blind NOR erase, alternate protocol or
bulk automated upload is approved by this gate.

**After recovery:** verify all A/B/C track sounds, DX7 50 voices,
Bass 10 voices and that the new Kick01 remains audible. Log user
results in PR #4. FM814 physical BBD1 playback is confirmed, but
restore status is not yet confirmed.

## FM814 full restored-bank compatibility PASS on actual owner Mac — 7 Nov 2026

After the previous OFF-DEVICE `bboy_dx7_wire_legacy` import-path
fix, the owner pulled `feature/beta124-drum-swap` through
`9f46380` and executed
`python3 scripts/beta124_fm814_restore_transport_preflight.py`.

**Actual Mac result: `PASS FM814 READ-ONLY FULL FOUR-BANK RESTORE PREFLIGHT`.**

All four previously physically double-read backups passed exact
SHA-256 validation. The separately installed complete FM814 Companion
also successfully accepted and byte-reloaded the *actual* combined
8,192-byte `BK11+BBS1` bank with **50 DX7 + 10 Bass** voices.
The supported Bank Transfer UI calls the validated read/write client
and A/B/C firmware identity is pinned to FM-1_814.

**No MIDI/NOR or firmware writes were made.** This proves only
off-device compatibility; **physical restoration is still pending.**
The custom Kick01 BBD1 firmware playback is already confirmed.

### Carefully guarded one-bank-at-a-time manual restoration

Use ONLY the **full FM814 Companion** in
`~/Applications/B-Boy Companion Beta 1.2.4 FM814 Drum Bridge.app`.
The firmware-identification and write modules are verified for
`FM-1_814`; some older descriptive UI text may still mention
`FM811` because the existing full Companion was deliberately
preserved pending a later UI refresh. Trust the actual read-only
firmware probe, not the stale caption.

Original primary backup location (preserve unchanged):

```
~/Documents/FM1 B-Boy/FM812_PostRestore_NOR_Backups/
  FM812_NOR_20261107T101510247758Z/
    manifest.json
    A.ulaw                  76800B, SHA-256 46e92073fa42a1b2851534b64a6a6a2bda8907e939922cfbf3a52b01093ce4cc
    B.ulaw                  76800B, SHA-256 ec9e2b47fc571a18572e7f3610fb02a998932f63003081fdc692c8dff20af91a
    C.ulaw                  76800B, SHA-256 eca988e50b53abbcd1864a0ac254fe6f7413c0a4aa855f25e8802296ffa67e14
    dx7_bass_bank.bin       8192B,  SHA-256 094120696ccf1f4d92ba7e6c1dc21ffa84bfdab00153d0dde2a56051030465f0
```

1. Connect the FM-1 to the Mac, close M-UPGRADE and other programs
   using its MIDI port, open the **complete FM814 Companion →
   Bank Transfer** tab. Select the matching `Felucca` port.
   Click **Read firmware ID**, requiring `FM-1_814` before writes.
2. **FIRST restore only Sample A**, confirming the whole path:
   choose inner tab **Sample A/B/C**, radio target **A**,
   **Choose WAV / µ-law…**, select the **unchanged original**
   `A.ulaw`, click **Validate prepared sample (offline)**,
   and keep the default **Back Up & Replace**, NOT
   **Replace Anyway** or **Recover interrupted sample**.
   Click **Replace selected A/B/C sample on FM-1** and follow
   the GUI prompts, typing **`BACK UP AND REPLACE A`**.
   Stop sequencer/audio; on device show HOME and hold
   **HOME + SELECT** while clicking the on-Mac confirmation.
   Release after device acknowledges BEGIN. Keep power and USB
   stable throughout upload, VERIFY, COMMIT and readback.
3. Require a **PASS** receipt including slot **A**, its exact
   expected SHA-256 and `readback_verified: true`. Only after
   PASS, power-cycle and audition Sample A; check the custom
   Kick01 still plays. If the device refuses BEGIN due to an
   erased/nonblank/invalid bank, STOP; **do not override ownership
   gates, retry in a loop or write raw NOR**.
4. If and only if A succeeds, repeat the same process for
   target **B** with original `B.ulaw`, confirmation
   `BACK UP AND REPLACE B`, and then **C** with original
   `C.ulaw`, confirmation `BACK UP AND REPLACE C`.
   Power-cycle/audition and preserve every receipt.
5. **DX7+Bass is a single 8,192-byte file**, not 50 DX7 alone
   and not 10 Bass alone. Choose the **DX7 bank** subtab →
   **Choose 8 KiB DX7 bank…** → original
   `dx7_bass_bank.bin`. It must pass offline validation.
   Click **Back up existing DX7 bank & send new bank**,
   type exactly `REPLACE DX7 BANK`, and perform physical
   HOME+SELECT during BEGIN. Require a complete byte-exact
   8,192-byte physical readback with SHA-256 matching
   `094120696ccf1f4d92ba7e6c1dc21ffa84bfdab00153d0dde2a56051030465f0`.
   Power-cycle and audition 50 DX7 voices + 10 Bass presets.
6. Final regressions: custom Kick01 remains punchy, all 15
   original drums sound normal, A/B/C audio works,
   sequence transport/FX and project SAVE/LOAD function.
   Separately restore project/settings data if necessary; it
   is **not necessarily contained in the four sound banks**.

All physical writes here are **explicitly owner-confirmed** in
the existing Companion and require a guarded device BEGIN.
No automatic bulk restore or firmware installation is provided.
Backed-up sound files must never be overwritten.

**Await exact user physical A/B/C and DX7+Bass readback receipts.
PR #4 stays draft until hardware restoration is confirmed.**

## FM814 FOUR BANKS RESTORED + one-folder ABC batch feature — owner-confirmed

### Hardware milestone (7 November 2026)

The owner reported: **“All samples and the bank have restored correctly.
Might be nice to be able to select and restore ABC altogether in one
transfer, like the DX7 banks for example but everything else seems
to be working nicely, including the drums.. :)”**.

This **owner-confirms** all A/B/C samples, the full 50 DX7 +
10 Bass shared bank, and the custom Kick01/other drums are
working on physical FM814 after M-UPGRADE and the guarded
four-bank restoration in the complete Companion.
The owner did **not** paste individual physical NOR SHA receipts
or a fresh after-restore double-read archive in that turn:
do not claim independently attested physical SHA parity.

### Beta 1.2.5: one-folder A+B+C restore, INSIDE THE FULL COMPANION

The user wants to avoid four separate UI preparations after each
future firmware update. The existing FM-1 protocol is **one
physical sound slot per transaction**; a safe UX can offer
**one verified archive selection + one Restore A+B+C action**
while retaining **THREE separate protected BEGIN/HOME+SELECT
confirmations and complete per-slot physical NOR readbacks**.
This is **not** a single atomic erase or a new firmware
protocol and does not touch the DX7+Bass bank or the custom Kick.

New implementation:

- `companion/bboy_beta124_abc_batch_restore.py` validates a
  complete **physical double-read four-bank snapshot folder**
  in the existing `BBOY-FM812-POSTRESTORE-NOR-BACKUP-V1` schema,
  bounded manifest, actual A/B/C 76,800-byte content and
  DX7+Bass 8,192-byte content, all four recorded SHA-256
  hashes, 50 DX7 + 10 Bass manifest claims and clean
  read-only physical provenance **before any write**.
  It reruns each file hash immediately before its slot.
  The only live work is delegation to the existing
  `beta100_sample_swap.send` protective client, using
  `backup-replace` for each A/B/C in sequence. That code
  retains read-before-write, physical HOME+SELECT, VERIFY,
  COMMIT and byte-exact NOR readback. The batch requires one
  explicit typed `RESTORE A B C` consent followed by
  **three individually labelled physical confirmations**.
  If a transfer fails, the next slot is NOT touched and
  the error explicitly records which earlier banks passed.
- `scripts/beta124_fm814_abc_ui_patch.py` inserts the
  **Choose verified A/B/C backup folder…** and
  **Restore A + B + C (3 guarded transfers)** controls in the
  **existing full Companion → Bank Transfer → Sample A/B/C**
  panel. Original single-slot A/B/C, DX7+Bass, 16 Drum Kit,
  sampler editor and other Companion features remain present.
- `scripts/install_beta124_fm814_abc_batch_companion.py`
  creates a brand-new **FULL** Beta 1.2.5 FM814 Companion
  from the owner-installed working Beta 1.2.4 FM814
  Companion. It validates the existing full app and all four
  FM814 identity gates, copies the entire native Mac .app,
  applies only the guarded Bank Transfer tab integration
  and adds its one verified helper module, gives the
  new complete app a distinct bundle identity descended
  from the **actual FM814** app and ad-hoc signs it on macOS.
  The previous full FM812, FM813 and working FM814 apps
  are **not overwritten**. No MIDI, NOR, firmware or user
  sample files are touched by `--check` or `--install`.

**Latest offline CI:** GitHub Actions `42419017981`,
**79/79 tests PASS**, including tests of authentic
double-read snapshot metadata, tampering before B,
exactly three consent callbacks, physical readback
receipt requirements, fail-stop B before C, Mac full
Companion inheritance from FM812→FM813→FM814→1.2.5,
and original app no-overwrite. CI is not a physical
batch transfer test.

The original backup to SELECT as a folder in the new
complete Companion:

```
~/Documents/FM1 B-Boy/FM812_PostRestore_NOR_Backups/
  FM812_NOR_20261107T101510247758Z
```

### Owner Mac install / verification (OPTIONAL; no device action)

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git pull --ff-only origin feature/beta124-drum-swap

# Read-only compatibility check against actual installed full FM814 app:
python3 scripts/install_beta124_fm814_abc_batch_companion.py --check

# If and ONLY if first check says destination AVAILABLE:
python3 scripts/install_beta124_fm814_abc_batch_companion.py --install
python3 scripts/install_beta124_fm814_abc_batch_companion.py --check
```

Installed complete app, without overwriting the existing full FM814:

```
~/Applications/B-Boy Companion Beta 1.2.5 FM814 ABC Batch Restore.app
```

**There is NO need to repeat physical A/B/C transfers right now**:
owner confirms the four banks and drum playback are already restored
and working. The new GUI can be opened and the original four-bank
folder selected for **offline validation only**. Leave its destructive
Restore A+B+C button alone until a subsequent firmware update
actually leaves the sample slots missing. If/when used, require
`FM-1_814` identity, three independent HOME+SELECT prompts
and three byte-exact SHA receipts, with stop-at-first-failure.
Never apply the Beta 1.2.5 FM814 client to a future new firmware
identity without reviewing the protocol and updating identity gates.

## Exactly what to try next on the owner Mac

These commands are entirely **off-device**; they neither use M-UPGRADE
nor send any NOR commands:

\`\`\`bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git pull --ff-only origin feature/beta124-drum-swap

python3 -m unittest discover -s tests/beta124 -v

# Source-only proof against the exact local FM812 C that was already
# successfully linked and installed.
python3 scripts/beta124_fm813_readonly_drum_bridge.py --source-only

# ACTUAL Mac JieLi linker proof. STOP if missing 8KiB margin,
# if BBD1 hook is not linked, or if free RAM falls below 3KiB.
python3 scripts/beta124_fm813_readonly_drum_bridge.py --link-review
\`\`\`

**Only if the native link passes**, build a strictly review-only
static-asset package using the existing edited kick kit:

\`\`\`bash
python3 scripts/beta124_fm813_readonly_drum_bridge.py \
  --package-review-only \
  --kit "$HOME/Documents/FM1 B-Boy/Drum Kits/FM812_Drums_Pad01_Edited.bbdk"

python3 scripts/beta124_fm813_independent_preflight.py
\`\`\`

The candidate will be under
\`hardware/ac791n/build/beta124_fm813_readonly_drum_bridge/\`
with \`REVIEW_ONLY_DO_NOT_FLASH.fwsc\` in its name.

**DO NOT flash it automatically**. Link and integrity success does
not prove physical boot/playback. First agree an exact recovery plan
including verified FM812 rollback, current complete 4-bank
NOR backup, the likely M-UPGRADE NOR wipe and required A/B/C +
DX7+Bass re-provisioning. A physical FM813 install requires
specific, fresh owner approval after independent review.

### What to test on hardware ONLY after separate approval

1. Before flashing: reverify saved working FM812 FWSC and all 4
   on-Mac NOR bank hashes, preserve the original BBD1 kit.
2. Controlled FM813 installation through owner-operated M-UPGRADE,
   with verified FM812 recovery ready.
3. After initial boot, check the custom **pad 01 KICK** audible
   and unchanged other 15 drums, plus timing/tempo/FX/seq.
4. Confirm sampler A/B/C and 50 DX7 + 10 Bass bank behaviour;
   if user NOR was wiped as during FM812, restore separately
   through the authorised Companion, one guarded bank at a time,
   with readback and power-cycle verification.
5. Only then consider the separate live-swap storage protocol;
   never add an app-tail in-place writer to this firmware.

**Bottom line:** FM813 app-tail mounting is a concrete,
natively-compilable-in-principle **read-only playback bridge**, not
a live drum editing write service. Safety and independent audit
remain the release gates.
