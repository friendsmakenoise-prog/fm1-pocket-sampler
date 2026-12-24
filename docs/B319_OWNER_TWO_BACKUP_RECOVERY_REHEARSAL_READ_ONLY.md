# B319 — Two-capture FM857 recovery rehearsal and FM858 hardware safety gate

**Date:** 24 December 2026. **Status:** PASS **OFFLINE RECOVERY DATA RECONSTRUCTION ONLY**. No device writes, no project restoration on hardware, no firmware installation or approval.

## Evidence independently replayed from actual owner-uploaded files

- **FM857 complete capture 1** (`Latesttest1 - Complete - addd041220ad4556.bboyproj`): 891,954 bytes, SHA-256 `1f9f95369611c07470e7fb848817315b221bb80dcdfb183e35539e7047fbad1f`; internal snapshot 2026-12-24 15:59:27 UTC.
- **FM857 complete capture 2** (`Latesttest2 - Complete - 59cb24681ed84e02.bboyproj`): 891,954 bytes, SHA-256 `d2d3398f9cf4c0f696fc789b6d608ab1a91bc0bed65c2dc25fd02200c5c9d3c1`; internal snapshot 2026-12-24 21:23:21 UTC.
- **B317 owner firmware/emulator ZIP** (`B317_HEX_TIMER_COMPACT_FM858_FWSC_REVIEW_ONLY.zip`), SHA-256 `ae46fa6a1023eff0420dd4070ce8709cdb5670175b4363454802526c56124ae5`; 70 CRC-clean entries, B317 receipt states `guards_pass=true`, `emulator_cases_passed=9`, `flash_approved=false`.

Verified each Complete Project ZIP's **eleven exact top-level members**, manifest SHA-256/lengths, physical-backup SHA-256 and CRC32, duplicate/traversal rejection, nested two-member song archive, BBP1 header/sections and record CRC, sound-source identity and physical double-read claims, ABC combined SHA, 50-voice BK11 DX7/Bass 10-voice BBS1 bank's internal SHA/CRCs and fixed map, encrypted/decrypted 229,376-byte BBD1 drum-bank equivalence (independent 32-byte XOR cipher), metadata and 16 fixed pad CRCs, padding, pad names, editable kit and all 16 WAVe audio payload matches.

Both captures independently claim matching pre/post FM857 identity and physical sound double reads. Their **raw BBP1 song records, Sample A, B, C, DX7/Bass, encrypted drums, decrypted drums and editable drum-kit data are byte-identical**, with song generation **40** and FX/slice modes. The outer ZIPs differ only in capture timestamps/derived metadata hashes; this is expected. No subsequent on-device changes are inferred or excluded.

Full independent portable read-only Python audit: `beta319_readonly_recovery.py`, SHA-256 `3572b9998937138abc1c891bc62ebae1a79b9d2eeb408089afca7796b49092fe` (delivered to the owner as a separate source artifact). It checks exact owner file pins; its generated audit JSON SHA-256 is `3d414f6dde15bcfe99979f9dab7608183fbdc6b0cea1ee02d0bc8b8a101c8037`. Independent synthetic negative mutations to the song CRC, DX7 bank contents and encrypted drum-data equivalence were rejected.

## Offline recovery kit (NO FIRMWARE)

`B319_FM857_OFFLINE_RECOVERY_COMPONENTS_NO_FWSC.zip` (647,838 bytes, SHA-256 **`55c4bf8d64e2118cfd45aa83c7493c85273c8c33ffd24406d5a416ae1945e14d`**) contains **only** the verified Backup 2 nested `song.bboyproj`, A/B/C `.ulaw` raw banks, 8,192-byte DX7/Bass bank, encrypted and decrypted 229,376-byte drums, the editable 16-pad `.bbdk`, README and a per-asset SHA-256 manifest. After writing the ZIP, the independent auditor reopened all ten members and byte-compared the rehydrated data with the originals. **No FWSC, UFW, executable or flash updater is in the recovery kit.** Keep both complete archives themselves safe as the canonical backups.

## Firmware references authenticated but NOT physically tested

The *existing* B317 original ZIP (not the recovery kit) has three exactly authenticated 699,956-byte files:

| Identity | SHA-256 | Status |
| --- | --- | --- |
| `FM-1_857`, installed hardware family | `dbad28f39c761d91a1595b673f323ad6c08b79b64fac119410ba2596c63ea5c2` | Exact saved image available for potential rollback; **no recovery flash rehearsal** |
| `FM-1_854`, historical fallback | `6b44f4304ed31d7a8024b2257e977aad52a802a573ef1cafbd2a39fc12142baf` | Alternative rollback only, **not** a current sound/project backup |
| `FM-1_858`, B317 C0HX telemetry | `9adec1c0e9fba31ba700a2ec035b5f879e739152c6f2cbfda3e8bef076a45a57` | Fully inspected **review-only candidate, not flash-approved** |

Saved FM857/FWSC immutable-region equivalence proves the candidate package did not alter those *saved* sound sectors. It is **not a physical readback of the user's later customised NOR banks** or proof of VM/journal preservation after M-UPGRADE. Experimental project journal overlaps manufacturer VM descriptor; this remains a recovery risk.

## B318 Companion source test status

The existing Web Companion was updated on the source branch to **0.3.36** with only exact `FM-1_858` support (FM855/856/857 retained), same local port 8765. Its full synthetic fixtures and existing Web test suite passed **Ubuntu**. A macOS CI job was **cancelled** by infrastructure at the initial run; a **single job rerun was requested** (do not call macOS PASS unless it actually completes successfully). This does not update the owner's running 0.3.35 server, and no MIDI/device test occurred.

## Remaining gates before an actual FM858 hardware trial

1. Copy and retain both original owner Complete Project files in at least two locations; retain B317 original ZIP with the FM857 rollback and this B319 no-FWSC recovery kit. **Do not move recovery references into M-UPGRADE accidentally.**
2. Independently verify the **actual physical rollback procedure**, manufacturer VM/journal consequences, and a known successful restore of current project/sound data where possible. A read-only local rehearsal does not justify assuming the hardware restore succeeded.
3. Check that the B318 Mac Companion tests have passed, and separately validate **live FM858 USB/MIDI identity and all restore pathways** when a separately approved trial is actually carried out. Do not replace or restart the running Companion without planning port 8765.
4. Record current FM857 baseline with the same busy project: Sample C muted/unmuted, original/reduced mix, RewindSynth/Legacy, dry/wet filter; capture **FMUS, TOT, LATE, FLIP and audible crackling**, plus which core was observed. Future FM858 would add **C0HX raw 20-bit TIMER peak**, not calibrated microseconds. Adaptive second-voice scheduling remains disabled; do not claim crackle fixed.
5. Explicitly request the owner's separate authorisation to flash **only the exact immutable FM858 SHA above** once all safety checks pass. No automatic installation, no `M-UPGRADE` from these review artifacts.

**Disposition: two FM857 backup captures and OFFLINE rehydration acceptance complete. Real device recovery, current NOR readback, Companion hardware transfer and FM858 flash approval remain open.**
