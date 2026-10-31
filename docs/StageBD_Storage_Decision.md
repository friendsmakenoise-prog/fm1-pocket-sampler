# Stage BD — preserve every musical feature; relocate persistent project journal correctly

## Source-of-truth comparison

- **Known booting on device:** FM-1_803 (Stage AZ), SHA-256 `cf224c899a60fd878f75840dc501f8750844787c4b53cd9ed59ea4214fd8137e`. User verified boot, A/B/C audio, all instruments, sequencer and 7,200 USB data packet receipts.
- **Last functional but conflicting on-device SAVE:** FM-1_793. Its Stage V journal (`bbu_sector_journal.c`) uses `0xA0000..0xA3FFF` and its project flash driver was write-capable; button gesture SAVE and hold-SAVE semantics persisted through Stage W. FM-1_803 deliberately replaced write adapter with `stageaz_bbu_flash_locked.c`.
- **Pinned historical source:** FM793 bundle's `bbu_sector_journal.c` SHA-256 `ff71b215040c566ecbd2986f1dd9b69154d177f1ff2c165a7b0483e`; `bbu_sector_journal.h` SHA-256 `8a79b7cf02c7ef4cd61faf9fff5aa81d157a114ff4bd35566839d55b5bc1c7e4`; `bbt_persistence_bridge.c` SHA-256 `b387d2be0eef4783497db804670175bca7b3112dec86d1c0bf34ec72ffa8e33e`.
- **Pinned Sloop dependency:** Stage AK evidence names source `firmware/src/storage.c` SHA-256 `31536828785c19a5811b98264ec2dad4591e351ca1ee45beb6ba443993a30a6f`, with native project pairs `0x97000..0x9EFFF`, user samples `0xA0000..0xDBFFF`, project autosave at `0x9F000 / 0xFE000`, and settings at `0xFC000 / 0xFD000`. Current Sloop upstream retains this high-level map, though its source changes over time. **Native project slots are not automatically B-Boy owned.**

## Concrete reasons for changes

1. `0xA0000` was **the wrong project-save location** because it overlaps Sloop user sample storage. The older feature worked physically but could destroy a user sound in that region.
2. The historical BBU journal has an additional foreign-slot bug: if slot A is committed and slot B is foreign, `bbu_save` selected B and erased it. The replacement `bbbd_project_journal.c` refuses **all** foreign or mismatched slots before any erase.
3. Candidate `0x97000..0x9AFFF` is four 4KiB sectors in Sloop's project0/project1 storage. Dual 8KiB slots retain the existing 7,616B BBP1/BBP2 limit, CRC verification and commit-last scheme **without affecting the main firmware, user-sample, OTA, settings or autosave regions**.
4. Those exact four sectors might already hold Sloop project0/1 data. A full readback inventory is mandatory. **Nothing in this package enables a NOR writer or authorises repurposing those sectors.** The next firmware will need a user-approved migration/ownership plan, current full-flash backup, and the existing read-only *legacy B-Boy* project recall until migration is confirmed.

## Invariants for the actual firmware follow-up

The UI, buttons/LEDs, playable A/B/C audio, drums, bass, synth, FX, sequencer and undo, boot recovery, MIDI and BBX1 receipt for A/B/C, BBP1 RAM snapshot/restore, previously captured legacy flash projects and Companion backup/restore must not regress. SAVE must never report success unless NOR commit is read back and validated. No implicit fallback should misrepresent RAM-only SAVE as persistent SAVE.

Existing production FM-1_803 remains installed. These are **source-only, host-tested project persistence primitives and a read-only flash inventory tool**, not FM-1_804 and not a flashable firmware.
