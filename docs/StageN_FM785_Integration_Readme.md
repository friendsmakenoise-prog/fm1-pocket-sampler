# FM-1_785 — Stage N persistence bridge, performance build candidate

This is SOURCE for a REVIEW build on the Mac JieLi AC791N toolchain, not
an installable firmware. It keeps the known working FM-1_783 musical and
FX code as the audited parent and restores the Stage G flash diagnostic to
its **disabled** performance state. It does not use the temporary FM-1_784
full-flash read service. This respects the physical updater's requirement for
an incremented, unique eight-character `FM-1_785` identifier.

## Functional integration

- Existing HOME tap SAVE takes the full 8-section BBP1 RAM snapshot and calls
  `bb785_save_after_snapshot()`. With the unassigned backend that secondary
  persistence attempt fails closed; the RAM snapshot remains valid.
- Existing HOME hold SAVE recalls RAM. If no RAM snapshot is present (such as
  after power-off), it asks the journal to supply an authenticated BBP1 record;
  without an authorised driver the journal reports unavailable and the normal
  no-snapshot message appears.
- BBP1 format, 78-byte FX mixer tag, USB MIDI exchange, samples A/B/C and
  all timing/ARP/sequencer logic are not changed by this patch.
- The journal uses the existing `bb71_record` buffer for restore; no extra
  7,616-byte static project buffer is allocated.
- UI footer says RAM SAVE / LOAD. This explicitly reflects that saving does
  not yet survive power cycling.

## Non-negotiable hardware boundary

No physical NOR base is set; read/erase/program callbacks are NULL. A separate
compile-time `#error` blocks simply enabling real writes by changing a flag.
This source can neither erase factory settings nor write a project to NOR.
Current backed-up flash regions at 0x93000..0x97000 and 0x99000..0x9D000
read all-FF but are not owned by our application. Their allocation must be
settled before a new, separately reviewed physical adapter is wired up.

## Four Terminal commands (REVIEW build only)

```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_FM785_StageN_Integrated_Source.zip
bash ./scripts/build-beta896-fm785-macos.sh
ls -lh hardware/ac791n/build/Beta896_FM785_SafeBridge_Review_Bundle.zip
```

Send back the ZIP produced by the Mac builder if successful. If it STOPs,
return just the STOP/error text. Do not attempt to install an unaudited firmware.
Existing FM-1_784 and Mac full-flash backups are preserved.

The Mac builder must confirm source SHA lineage, recovered boot/OTA/JLFS,
linked new product identity, bounded app tail >=16 KiB, and available RAM via
linked-resource review. If space is insufficient, this candidate STOPs: it
never relaxes the known guard. Future candidate identifiers must change again
if a candidate with the same ID was installed.

One open design choice remains physical storage ownership. No power-off
project saving can be claimed until a vendor-compatible writable allocation
exists and survives normal M-UPGRADE, factory settings and interrupted writes.
