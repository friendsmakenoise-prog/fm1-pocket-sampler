# FM-1 B-Boy Beta 8.9.1 / FM-1_783 — HOME SAVE control reassignment

**REVIEW SOURCE ONLY. DO NOT FLASH UNTIL INDEPENDENT FIRMWARE AND FINAL-LINKED MEMORY AUDITS PASS.**

## What changes

The instrument has a physical SAVE button (input bit 9, mask `0x200`), while
REC is input bit 13. The original Stage C snapshot prototype put project
capture/recall on REC while on HOME, and retained it through FM-1_782.

This narrowly scoped patch makes the behaviour more intuitive:

| Location | Control | Operation |
| --- | --- | --- |
| HOME | tap SAVE | Capture project **to RAM**; `RAM SAVED` on success |
| HOME | hold SAVE for >=900ms | Recall captured RAM project; release does **not** re-save |
| HOME | REC | Does not snapshot/recall |
| SEQ / DRUM / SAMPLER / BASS | REC | Existing musical recording behaviour preserved |

HOME footer now says `SAVE / HOLD LOAD`, and SAVE is included in the existing
on/off HOME page indicator scheme. This **does not yet** implement a Save/Load
menu or power-off persistent storage. The existing Companion project transport
remains a separate, not-yet-approved compatibility step for FM-1_783.

## Frozen inheritance

- **Correct exact main-source SHA-256:** `610b515305939ccfb39df7004e9e9a8a07d9bb89ab8811ed624f61e467f02e2f`.
- New generated main SHA-256: `c978a47a2a76aa5ab465be2b121aa3d275461388c27d47c30b884e627b9c546c`.
- FX-complete Stage D include unchanged, SHA-256 `cbbe59c1deed6577f6702023cb57b09eb8a06c75d35f54978f78d06cbf028d95`.
- RAM snapshot wire format unchanged from FM-1_782 (BBP1 version 1, 8 sections, 78-byte mixer/FX field).
- No FX, delay, compressor, sequencer, sample bank, USB or protected flash changes.
- All inherited stock/recovery source gates are still enforced. The new builder checks source and linked binary markers separately and deletes incomplete candidates.
- Static RAM and compiled app size **cannot be established offline**. The Mac build must confirm memory reserve, and its resulting FWSC requires an independent binary audit.

## Install build patch on Mac

This requires the **FM-1_782 Beta 8.9 FIX1 builder** installed in the repo (as used for your successful 782 build). It uses the same environment variables and three pinned stock/reference images as the 782 build.

```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta891_FM783_HomeSave_Source_Patch.zip
python3 -m unittest discover -s tests -p 'test_beta891_*.py' -v
bash ./scripts/build-beta891-home-save-macos.sh
```

If successful, upload:

`hardware/ac791n/build/Beta891_HomeSave_Review_Bundle.zip`

**Do not install the new firmware yet.** Keep the hardware-tested FM-1_781
and independently audited FM-1_782 for comparison/recovery. Firmware rollout
only after the linked ELF RAM and independent byte audit passes.

## Test limitations

The tests include an exact-pinned/fully reversible C-source edit, native C
simulation of short/long SAVE and REC on HOME, LED/footer/REC route assertions,
and an inherited-builder hand-off simulation. They do not execute real JieLi
firmware, flash the device, test USB or prove physical SAVE-switch behaviour.
