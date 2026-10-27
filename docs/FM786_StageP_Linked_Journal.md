# FM-1_786 Stage P — on-device project journal firmware integration

## Baseline and scope

User reports **FM-1_785 Lean50** installed and playing normally after removing 78
of the 128 factory FM patches. Source/firmware review SHA-256:

- Actual FM785 firmware: `52e47ba37342687087be822f2807794412bc3022848a4eb202df4e1fca1588f3`
- Actual generated FM785 C: `d32561cce12e1022ac81f7a3b1137a3d0a837b1e18ba500dc4e904bd234b6ba3`
- Presets: 50 original factory IDs; the separate 10 bass presets are unchanged.
- Sample bank A/B/C: full 230,400-byte pinned original custom bank retained.
- Installed FM785 resource report: 27,156 bytes free app, 93,504/98,304 bytes RAM, 2,784/24,576 bytes fast code.

**This is a source package and review-only FM786 compiler. There is no FM786 FWSC
in the ZIP; the Mac JieLi linker must produce one and pass its existing guards.**

## Real firmware integration

Unlike the previous FM785 no-op bridge, the Stage P C source includes the complete
BBJ2 journal in the linked main translation unit:

- Tap HOME SAVE -> Stage D snapshots full sequencer/drums/A/B/C chop state/
  synth + bass/FM edits/ARP/FX -> `bbn_save()` for the same BBP1 bytes.
- Hold HOME SAVE -> `bbn_load()` if no project is in RAM -> Stage D validated
  project recall. Restored snapshot generation is propagated for monotonic saves.
- Reads, validates and commits through a two-copy journal, with sector guard
  pages, CRC, SHA bound to current samples, validation of 50-bank preset IDs,
  fully verified 8-section payload, and prior-copy fallback on corrupt commit.
- No additional full-song RAM allocation: reuses `bb71_record[8192]`.
- Retains the existing USB/Companion project sync and previous RAM HOME workflow.
- Deliberately preserves all firmware headers, boot/OTA and factory owners.

### Physical write gate — remains disabled

The actual AC791N `bb786_io` is `const` and explicitly unassigned:
`{0, BBN_BASE_UNASSIGNED, 0, 0, 0}`. Any compile attempt to set
`BBN_FM786_AUTHORISE_NOR=1` hard-fails. The C engine can run against synthetic
NOR in tests, **but this firmware cannot persist a project across power-off**.
HOME SAVE still says RAM saved, correctly. The journal is now *firmware code*;
there is intentionally no physical `read/erase/program` adapter yet.

This isn't a reluctance to implement an obvious flash write: the physical dump
shows `0x93000..0xE0000` is manufacturer VM space, `0xE0000..0xE5000` is
OTA-gated storage, and later physical flash contains manufacturer settings.
FF-filled sectors do not prove ownership. Random project erases could break
factory data, UBOOT or updates. **Do not change the NOR base or write flags**.

The remaining *external evidence* needed is 16 KiB of explicit app-owned
storage with a vendor-supported erase/program/read contract and proof that
normal M-UPGRADE installation preserves it. A vendor-sanctioned VM keyspace
is preferable to blindly using an apparently blank offset. Once allocated,
connect an AC791N adapter only after an independent review of interruption,
erase granularity, settings collision, and recovery behaviour.

## Actual Stage P tests

- Eight FM785->786 source/guard regression tests pass; there are no skips.
- The C journal passes 19 native host tests for two-sector commit, power-cut,
  CRC fallback, bank SHA, exact 7,616-byte capacity and protected guard pages.
- Host clang -Os freestanding object is approximately 3.1 KiB text. **This is
  not the JieLi linked size**; the Mac cross-linker report is decisive.
- Inherited source hash, protected 16-KiB app reserve, 96-KiB static RAM limit,
  original-bank hash, exact custom A/B/C data and preflight gates remain active.
- The old 4-KiB sample relocation limit is replaced ONLY for this verified
  FM786 compile and only after whole-sample-bank SHA and unique signature
  verification; original carry procedure and all other checks remain unchanged.

## On the user's Mac (four lines)

```sh
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_FM786_StageP_Linked_Journal_SOURCE.zip
bash ./scripts/run-stageP-fm786-macos.sh
bash ./scripts/build-beta898-fm786-macos.sh
```

If successful, upload:
`hardware/ac791n/build/Beta898_FM786_Journal_Link_Review_Bundle.zip`

**Do not install FM786** from an unreviewed build. It is not a project
power-off-save release. Retain installed FM785, Mac `.bboyproj` projects,
factory recovery image and matching companion v0.14.32 app.

The next work is a *physical storage namespace*, not more song-format tests:
request AC791N/M-VAVE vendor ownership/VM docs, prove retention and provide
an owned 16-KiB location. Do not treat read-only flash backup as permission.
