# Feature acceptance / release gates — FM-1 B-Boy Edition

This is a practical definition of done. Keep status labels accurate: **STAGED OFFLINE**, **HOST TESTED**, **JIELI LINKED**, **PACKAGED REVIEW ONLY**, **HARDWARE TEST APPROVED**, **HARDWARE VERIFIED**.

## 0 — Safety and firmware boot compatibility (mandatory)

- [ ] Preserve intact and verifiable official V15, FM-1_793 recovery image and prior full-flash dumps off-repo/on owner's machine. Verify existence; never assume from old chat reports alone.
- [ ] Reproduce/determine exact FM-1_795 boot failure cause by evidence (not just checksum integrity). Compare known-working `cfg_tool.bin`/app JLFS layout and new app, SFC/XIP source addresses and startup CRC. Keep hardware untouched until owner authorises a narrowly scoped test.
- [ ] Build actual local JieLi ELF and `.fwsc`, verify resource/stack/heap/audio headroom, bootloader/updater and protected partitions byte-identical where required, no unexpected ELF/identity changes.
- [ ] Confirm no overlapping app/resources/writable slots/VM/vendor/reserved sectors, or stop destructive support. Never use `0x80000..0x92FFF` on current FM-1_793 as free space.
- [ ] Mark every new candidate **REVIEW_ONLY / NOT FOR FLASH** until separate user approval. Approval is not inferred from any test report.

## 1 — Sample A/B/C hot swaps

- [ ] Existing Companion UI selects A/B/C, imports standard PCM WAV and preview/trim, shows length and size, makes exact 76,800-B μ-law source. Existing code Stage AS supports WAV staging offline; wire without redesign.
- [ ] Validate all backup assets on host, including actual A/B/C audio (not merely filenames), sequences, chops and FX. Clearly surface **Back Up & Replace / Replace Anyway / Cancel**, with initial hardware permissions conservative and no authority granted by a local archive alone.
- [ ] Device CAPS/read-only status verifies actual firmware feature availability and slot state before allowing Begin.
- [ ] Transfer uses verified BBX1 sequence (CAPS, BEGIN, DATA ×2400, VERIFY, ACTIVATE), correct nonce/checksum/timeouts; wrong firmware/slot/session rejected.
- [ ] Region/transport/project locks validated by device; playback ineligible before destructive erase; after CRC/commit and verified readback, playback regains eligibility, including after reboot.
- [ ] Robust interrupted transfer behaviour: do not expose corrupt audio, explicitly document whether last sound survives given single-copy erase design, provide validated backup/recovery path.
- [ ] Preserve chops, sequencer events and FX where applicable; no effect on other phrase banks or OEM data.
- [ ] Hardware test only with human approval: heard correct sound after swap, then after power cycle; check clicks/stability, verify on-device CRC.

## 2 — Drum kit swapping

- [ ] Per-pad 1–16 file import, previews/mapping in existing Companion; independent overwrite/restoration.
- [ ] Prove NOR ownership and storage serialization for drum bytes; distinguish offline source WAV archive from actual firmware-usable audio.
- [ ] Do not alter pad note numbers/sequence/mutes/volume or other pad sounds when replacing one.
- [ ] Device upload/CRC/readback and power-cycle retention, once specifically hardware approved.

## 3 — FM DX7 `.syx` banks / Lean50

- [ ] Yamaha DX7 VMEM bulk parsing, file/chunk validations and checksums; existing Stage AS parser only archives/validates offline.
- [ ] Selectable 50-preset library from one or more 32-voice banks, meaningful name and slot mapping, full editable voice parameters and reimport/restore.
- [ ] Document 128→50 migration and ensure existing project patch references have a preservation/mapping strategy; optional original M-VAVE bank if technically and legally available.
- [ ] Runtime bank transfer/persistence only after verified device-owned storage, protocol and hardware testing.

## 4 — Bass bank and project continuity

- [ ] Import/export editable bass preset data with complete parameter schema, bank enable/switch, no loss of current project voices.
- [ ] Project ZIP includes actual phrase and drum audio, `.syx`, bass presets, device chops/steps/mutes/FX/tempo settings as applicable. Restore round-trip checked byte-for-byte and semantically.
- [ ] Replace unsafe journal persistence in OEM VM with verified-owned location/mechanism; migration and rollback plan before any write.

## 5 — Engineering hygiene and release

- [ ] Fast host unit/integration tests in one command; actual JieLi link/package and size report reproducible on Mac.
- [ ] Test no audio performance regression, UI/LED timing, sequencers, FM six-voice and bass functionality against current physical baseline when owner performs authorised hardware checks.
- [ ] Separate generated build products, reference fixtures, patches and authoritative source; don't bloat repo with copies of every full `.fwsc`.
- [ ] Produce one release manifest: Git commit, source/ELF/.fwsc SHA-256, test results, geometry, flags, known hazards, precise instructions and status. **Never describe an unapproved binary as installable.**
- [ ] Historical cleanup only after dependency inventory and staged, reversible archive plan.

## Existing evidence to reuse, NOT rerun endlessly

- Stage AP: 18/18 host BBX1 packet → Stage AM storage simulation, including 2,400 DATA packets and interruption tests.
- Stage AR: 22/22 reported offline package checks for `_796`; actual hardware boot not proved.
- Stage AS: 29/29 offline Companion asset/staging tests; Stage AS boot-layout differential does not explain the `_795` failure.
- Hardware user reports: `_793` boots and plays; `_795` failed to boot; M-UPGRADE restored `_793`. BBX1 RAM receipt in earlier build, successful historic project-save demonstration on `_790` with unsafe VM ownership.
