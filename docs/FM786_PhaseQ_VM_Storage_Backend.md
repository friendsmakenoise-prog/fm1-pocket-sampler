# Stage Q — FM-1_786 project persistence using vendor-managed VM keys

**Status:** implemented and host-tested logical VM two-copy journal; **no device backend is enabled**. Existing FM-1_785 runs unchanged. Do not flash Stage P (_786) expecting project persistence.

## What actually changed

We derived the exact JLFS geometry from the user-built FM-1_786 FWSC (not the older V13 reverse-engineering layout): app/PRCT through `0x93000`, VM `0x93000..0xE9000` (length `0x56000`), BTIF `0xE9000..0xEA000`, USR `0xEA000..0xFC000`, and the reserved tail above. The previously tempting `0x99000..0x9D000` region and inherited `0xE0000..0xE5000` OTA gate fall **inside manufacturer VM**. Both remain strictly unwritable by the B-Boy raw NOR journal.

The JieLi **AC79-specific** syscfg documentation identifies user-defined VM keys between `CFG_USER_DEFINE_BEGIN` and `CFG_USER_DEFINE_END` (59 IDs) and a **4,095-byte maximum value**. Capacity is SDK-version-dependent (up to 32 KiB without VM size optimisations in published AC79 documentation, up to 64 KiB with newer support). **Separate FM-1 V13 reverse-engineering describes an actively managed VM key-value store of only 8 or 16 KiB; if the actual FM-1_785 uses that small layout, two maximum-sized copies plus overhead will NOT fit even though the JLFS partition is 352 KiB.** The audit must establish the active store size; this is a feasibility test, not an assumed solution. Changing `VM_LEN` and assuming the FM-1 stock updater preserves newly created values would be unsafe. This is a *candidate API*, not demonstrated user allocation on this FM-1.

Sources:
- AC79-specific SDK: https://doc.zh-jieli.com/AC79/zh-cn/release_v1.1.0/module_example/peripherals/flash_syscfg.html
- FM-1 stock reverse engineering (V13; V15 needs independent check): https://github.com/AL-255/FM-1-RE/blob/main/docs/io/09-storage.md

The inspected FM-1_786 `.fwsc` contains a **73,226-byte USR update-package member**, so project files in manufacturer USR space would also need an explicit OTA retention/migration policy; do not assume USR data survives an update.

## New `bbvm_store` engine

A separate VM-key journaling alternative to the existing **raw** `bbn_journal` (do not link both into the final small firmware):

- Each of two copies uses eight independently versioned VM logical keys (16 keys total), deliberately **not assigned** in the embedded firmware.
- Each item carries a 64-byte envelope and at most 952 BBP1 bytes: **1,016 bytes/item** (under the 4,095-byte vendor maximum).
- All eight items must match generation, full-record checksum, actual sample-bank SHA-256, copy index and part index. Only after all eight are written and independently reread is an update acknowledged.
- A failed write to inactive copy cannot select that incomplete generation during recovery. The previously complete copy stays untouched **at the application logical-ID level**. Whether a vendor VM garbage collection operation can disrupt both copies still needs actual-platform verification. **The simulated callback contract assumes each logical key read returns a byte count and each successful write returns the number of bytes stored; an adapter must translate the actual SDK return conventions accurately.**
- Reuses existing 7,616-byte BBP1 record. No new 7.6 KiB second song allocation. The on-stack working item is ~1 KiB; final firmware RAM/stack measurements are pending. Host `clang -Os` reports ~3.1 KiB `.text` for this standalone module, but that is **not a JieLi linker measurement**.
- Explicitly distinguishes **legacy BBP1 bank digest** (`d8ed3e70...`) for older Companion projects from the **actual installed A/B/C bank digest** (`98ca2c82...`) in the outer journal envelope, to prevent stale songs silently recalling against a different sample bank.
- Foreign/occupied keys are NEVER overwritten, even if their contents look malformed. `bbvm_io` has no hard-coded IDs, callbacks or runtime approval on device.

## Remaining gates before live writes

1. Audit the pinned pair of 1 MiB Stage M readbacks with `audit-fm1-stageQ-storage.py`. **No raw flash files leave the Mac.** An occupancy scan cannot prove VM IDs are free.
2. Inspect *exact FM-1 stock firmware* for user-defined VM ID consumption (an occupied-sector scan alone cannot prove free keys). Do not assume the general-purpose SDK's IDs are free on the FM-1.
3. Independently establish the VM size/configuration and reserve enough allocation to contain 16 fully stored 1,016-byte items, plus existing vendor data, GC and write amplification. The outer JLFS VM partition length `0x56000` is NOT the active KV allocation size.
4. Verify safe `syscfg_read` / `syscfg_write` symbols, maximum length and return/error semantics with the Mac's **actual** AC791N build environment; don't call stock absolute addresses from the third-party reverse-engineering notes.
5. Back up a saved `.bboyproj` via Companion; establish VM retention across stock-style updates and power-cut/GC recovery using an isolated test. Never claim write permission from an all-FF sector.
6. Only if these checks pass prepare **FM-1_786 or later**, plugging audited logical ID callbacks into `bbvm_store` and dropping unneeded raw `bbn_journal` code to avoid consuming both engines' flash footprint. Retain 50-preset bank, SAVE, FX, A/B/C and boot/recovery gates. **If the active VM is too small**, abandon this implementation on-device and use a vendor-supported filesystem allocation only after its free-space, atomicity and update retention can be established; never repurpose blank raw sectors as a shortcut.

## Commands (Mac, no device communication)

```
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_StageQ_VM_Storage_Work.zip
bash ./scripts/run-stageQ-vm-host-macos.sh
python3 ./scripts/audit-fm1-stageQ-storage.py
```

Upload **only** `hardware/ac791n/build/StageQ_Physical_VM_ReadOnly_Audit.txt` (not either `flash-read-*.bin`). No firmware installation for this phase.
