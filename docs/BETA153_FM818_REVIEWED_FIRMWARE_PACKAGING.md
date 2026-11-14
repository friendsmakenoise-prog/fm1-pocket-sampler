# Beta153 — FM818 native-success successor: authenticated offline FWSC

Owner hardware baseline: FM817 Beta148 boots, LEDs hold steady without
flicker, and complete Companion 1.3.7 restored sound profiles with **all
changed components passing physical readback**. Preserve all restored
music, existing FM817 firmware, its exact 699,956-byte manual trial
package and historical FM816/FM817 sound archives.

## The new hard evidence: B152 native link passed on owner Mac

14/14 B152 focused tests PASS, source-only review PASS; native JieLi
link PASS after eliminating the RAM scanner's out-of-line `fm1_ticks`
call. The actual read-only report printed:

| Native measure | Prior B147 combined | B152 FM818 | Delta |
|---|---:|---:|---:|
| App bytes | 345,864 | 345,920 | +56 |
| Free static RAM | 10,928 | 10,896 | -32 |
| BBD1 application gap | 6,104 | 6,048 | -56 |

B152 generated C source SHA-256:
`907e1a2f837506766b9ee709693666407b9f26213a0790aa5ffa9763c9758080`.

The source/native/ELF report is located in:
`hardware/ac791n/build/beta152_fm818_seq_led_dim_review/source-907e1a2f837506766b9ee709693666407b9f26213a0790aa5ffa9763c9758080/`.

The new app's **actual native SHA** is not invented here. B153 reads
and verifies the hash from the native-link report and the binary bytes
on the owner's Mac.

## B153 package lineage and write bounds

New `scripts/beta153_fm818_reviewed_package.py`, separate branch
`feature/fm818-b153-provenance-package-review`.

**Only authenticated existing inputs:**
1. Exact *already working on-device* B148 `FM-1_817` owner firmware
   (699,956 bytes, SHA
   `d6b9f2ea38d4061d6c703129841b036af50c7f70017f826018e48864dcbd1b19`).
2. Independent B147 native-linked original app SHA
   `fdfe12a7946fc50a6973408b009f26c4a9badf86cbf3d34bb02993071e6b628c`,
   used to verify that the packaged B148 predecessor really contains
   the proven owner-linked application, retagged `FM-1_817`.
3. Exact B152 native linked application from Mac, source fingerprint,
   ELF/RAM/flash report status and full protected service markers.
4. Exact original BBD1 drum-bank SHA from FM814 review.

The transform applies exactly the previous proven B148 firmware
wrapper and JLFS CRC procedure:

- In decoded plaintext flash, replace only offsets
  `[APP=0x4120, BASE=0x5A000)`, with the B152 native app
  retagged from exactly two `FM-1_994` placeholders to `FM-1_818`,
  followed by `0xFF` padding. Require >=4KiB BBD1 separation.
- **Reject** if old B148 native contents or free `0xFF` space differ;
  no blindly splicing into a modified unknown owner firmware.
- Preserve `[0, APP)` until recalculating only the two expected JLFS
  CRC headers. Preserve `[BASE, FLASH_END)` unchanged byte-for-byte:
  BBD1 bank (16 custom drum slots), rest of application,
  CFG/VM/etc and all NOR sectors.
- Independently re-parse the new `FM-1_818` UFW member table,
  decrypt/recheck plaintext, validate app/area JLFS CRC and original
  protected members byte-for-byte.
- Output a SHA-addressed `.../fwsc-<actual SHA>/` candidate and
  JSON receipt. Name:
  `FM818_Beta153_Seq_Text_LED_Dim_MANUAL_TRIAL_CANDIDATE.fwsc`.
- The report explicitly requires a **matching complete FM818
  Companion** before any real hardware trial. The existing complete
  1.3.7 Companion is pinned to `FM-1_817` and B148 exact firmware
  SHA. Flashing FM818 first would repeat the previous restore outage.

No stage accesses any device, USB port, MIDI port, NOR, M-UPGRADE
updater or firmware-flashing tool. This is an offline package and
integrity report only. Full Companion deployment and owner trial are
separate future steps.

## Owner Mac: package native-reviewed source, not a firmware flash

After B152 source and native reviews succeeded (as in owner's output),
and assuming current branch is B152:

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git fetch origin
git switch --track origin/feature/fm818-b153-provenance-package-review

python3 -m unittest discover -s tests/beta124 -p 'test_beta153_fm818_reviewed_package.py' -q && \
python3 scripts/beta153_fm818_reviewed_package.py --package
```

If branch already exists locally, use `git switch
feature/fm818-b153-provenance-package-review` and `git pull
--ff-only origin feature/fm818-b153-provenance-package-review`.
Do not reset local files.

Expect ten **offline unit tests** and a `PASS B153 FM818 OFFLINE PACKAGE`
message with the *actual generated* candidate FWSC SHA-256. If any
gate fails, report the first STOP; **do not install the candidate**
until package provenance and Companion are both verified.

Next exact task: build and audit a new **complete** Mac Companion
based on installed 1.3.7, inheriting the full functioning waveform
editor, all A/B/C/DX7/Bass/16-drum transfers, profile library and
restore, portable profiles, Projects, MIDI stability and boot
rollback. Pin the newly produced FM818 candidate SHA while continuing
to read historic FM816/FM817 archive formats. Never claim live FM818
physical sound restoration until owner confirms it.

Owner deliberately defers extreme power-cut-fault tests for development
trials. Normal audio, notes, inputs, LCD and LED brightness should
still be tested briefly when a matching full Companion is ready.

**Status:** B152 native-link evidence is owner verified.
B153 offline packaging tests and FWSC preparation are committed but
**not yet executed on the owner's Mac**. No new firmware has been
flashed or installed on any FM-1.
