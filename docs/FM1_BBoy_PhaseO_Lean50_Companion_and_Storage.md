# FM-1 B-Boy: Phase O — Lean50 Companion and persistent-save readiness

## Confirmed hardware baseline

The owner installed **FM-1_785 Lean50** (firmware SHA-256 `52e47ba37342687087be822f2807794412bc3022848a4eb202df4e1fca1588f3`) and reports no usability regressions from the 50-voice factory-bank cut. This is a user hardware observation, **not** an independent prolonged audio/endurance test. FM-1_785 remains **RAM-only** for HOME SAVE and long SAVE LOAD.

Factory preset IDs retained (zero-based) are:

`0–15, 32–47, 64–71, 98, 100, 105, 106, 109, 110, 113, 114, 115, 117`

Original IDs are preserved. Bass presets (10) remain separate. MIDI project upload to FM-1_785 must reject projects selecting one of the 78 omitted factory IDs **before sending the destructive BEGIN command**. This is what the Companion patch implements.

## This package: what works now

- Produces a **separate signed copy** of the recognised Companion v0.14.31 Mac `.app`, labelled **v0.14.32 Lean50 FM785**. Never overwrites the working Companion. The source must match four exact v0.14.31 fingerprints plus original UI fingerprint.
- Explicitly recognises `FM-1_785` as compatible with existing BBP1 v1 RAM project transfer and 78-byte FX section; does not blindly authorise later identities.
- Reads the currently selected original FM factory ID **at byte offset 330 of the 342-byte synth payload** (Stage D: 26 + 10×26 + 4 + 10×4). Never changes BBP1 record data.
- Blocks incompatible old songs before USB-MIDI project upload. For now, remap an older project on a compatible firmware/version or keep it archived; this package does **not** silently substitute sounds or rewrite project CRCs.
- Preserves all existing sample SHA checks, project CRC32, chunk acknowledgements, USB busy/idle checks, and 7/8-section project support.
- Keeps existing Mac `.bboyproj` save/open as the **safe power-off recovery workflow**; it does not claim standalone onboard flash saving.

## Stage N journal prepared for next firmware (proposed FM-1_786)

Included source: `hardware/ac791n/project/bbn_journal.[ch]`, using the JieLi-compatible freestanding byte operations (no standard `string.h`). The journal passes 19 host test checks, including two-copy rollback on power interruption, corrupt records and bank SHA mismatch. It reserves four 256-byte guard pages within a synthetic **16 KiB** allocation, supports BBP1 records up to **7,616 bytes**, and retains only one RAM project record.

The journal source is **not linked to installed FM-1_785** and has **NO AC791N flash read/erase/program adapter**. A host-test memory base is not a real hardware storage allocation.

### The unresolved ownership gate

The two exact 1 MiB device readbacks of installed FM-1_784 matched. They showed:

| Region | Observation | Decision |
|---|---|---|
| `0x93000..0x97000` | currently erased | Potential manufacturer settings area; NOT available |
| `0x97000..0xE0000` | currently erased | **Manufacturer VM allocation**; NOT available |
| `0xE0000..0xE5000` | currently erased | OTA-specific write gate; **not** established as persistent app store |
| `0xE5000..0x100000` | manufacturer data present | Protected |

**An erased sector is not an owned sector.** Power-off saving requires evidence establishing a device-owned 16 KiB project namespace, stock/updater retention, recovery/migration, concurrent vendor VM use, and erase/program behaviour under power cuts. None of those are demonstrated by an all-FF readback. No physical project NOR write is enabled or requested in this phase.

### Next firmware integration checkpoint

When a safe sector allocator/namespace is proven, integrate `bbn_save`/`bbn_load` behind the existing HOME SAVE/LONG SAVE gesture; reuse the existing 8,192-byte RAM buffer (do not duplicate), preserve 50-bank project mapping and song/FX controls, implement exact failed/complete save indicator, link under the existing 16 KiB app tail and 96 KiB RAM gates, and perform a real hardware save→power-down→restore + aborted-write/recovery test. The next installed identifier must be **FM-1_786** or higher; never recycle FM-1_785.

## Four Mac Terminal commands

```sh
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_PhaseO_Lean50_Companion_Journal_READY.zip
python3 scripts/install-companion-lean50-fm785.py --check
python3 scripts/install-companion-lean50-fm785.py --install
```

If multiple old copies are installed, add `--source-app "/full/path/to/existing B-Boy Companion.app"` to the last two commands. The script refuses to patch an unrecognised source or overwrite an existing destination. Open the new copy from `~/Applications/B-Boy Companion Lean50 FM785.app` while leaving the previous app untouched.

On the FM-1: stop transport, release keys, go HOME, tap SAVE, then use **Save FM-1 song to Mac**. Save `.bboyproj` before switching off. After power-on, use **Send project to FM-1**. This is RAM restoration from the Mac, not automatic onboard retention.
