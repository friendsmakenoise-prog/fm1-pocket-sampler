# B305 — Independent FM857 offline firmware audit (19 December 2026)

**PASS structural firmware audit. NOT APPROVED FOR FLASHING.**

User-uploaded B304 candidate bundle SHA-256:
`e5882a3896187f5b31af5fa562f99321c61a53298227abaa33dc1e41430afd48`

The independently verified actual FM857 firmware file (699,956 bytes) is
`dbad28f39c761d91a1595b673f323ad6c08b79b64fac119410ba2596c63ea5c2`.
Bundled unmodified FM854 exact rollback SHA-256:
`6b44f4304ed31d7a8024b2257e977aad52a802a573ef1cafbd2a39fc12142baf`.

An independent offline decoder, **not importing** the B304 packaging or Stage AY firmware code, decoded FM854 and FM857 outer 20 marker frames, UFW logical payload, eight UFW rows/CRC, the 0x93000-byte encrypted flash member, per-32-byte JieLi XOR/LFSR SFC blocks, and seven JLFS directory records. Every header, app, app-area and configuration CRC passed.

Byte-for-byte comparisons confirmed:

- All seven nonflash UFW members identical (not merely matching reported checksums).
- UFW non-header/non-table payload segments unchanged outside the flash member.
- Protected pre-application boot area 0..0x4000 unchanged.
- JLFS cfg_tool.bin, VM, PRCT, BTIF and USR directory headers unchanged.
- Existing app suffix after the first 185,180 bytes unchanged: 396,384 bytes.
- Protected sectors from 0x5a000 through the end of the decrypted member unchanged **relative to the supplied FM854 rollback**.
- Exactly 176,485 changed decrypted flash bytes, strictly limited to app code range 0x4120..(0x4120+185180) and the two permitted app-area/JLFS CRC headers.
- FM857 image contains exactly two FM-1_857 identity markers; after restoring these to FM-1_994, its 185,180 program bytes exactly match the independent B301 source archive, SHA `1b9c1fb6d04c81c120b65b4c565903f19b7e5c555c39016c672c3f6b78846ece`.
- Relabelled program SHA `af5761a33b90e69d6eb26734d98b42f46e3e3380edf2af6616c15b5911dd8279`.
- The pinned B303 3/3 host emulator source archive was inspected, including the successful 32-block silent/flash-quiet receipt and B301 application identity.
- Three independently corrupted candidate copies were rejected (outer identity, encrypted UFW header, flash member CRC).

Native app-to-protected-sound-bank gap is 166,788 bytes. Original app slot unchanged. Review ZIP and all original program/source SHAs checked.

**Important unresolved constraints:** This proof compares FM857 with FM854 **backup**, NOT against the current installed FM856's actual sectors. Existing custom drums, ABC samples, DX7 banks and project journal are not proven byte-identical to the FM854 image; preserve and verify the current **complete project** and all custom sound backups before any authorized flash. The manufacturer VM descriptor overlaps the experimental journal ownership zone. No device access, MIDI writes, flash calls, on-device save/readback or CPU cycle measurements were performed. FM857 preserves the FM855 resonant filter code; measured ~300us non-Legacy filter overhead is not yet optimized. Prior host/CPU1 emulator pass cannot prove the live pad crackling eliminated.

The Companion changes on the B304 branch add exact FM857 compatibility to Web 0.3.34 alongside FM855/856 and preserve the complete-project double-read and unsupported-identity gates. The owner's full Node command had fixture and one stale-test corrections before producing the accepted B304 archive; the subsequent chained Mac packaging run indicates those tests completed, but the independent binary audit did not reproduce the live Web MIDI session.

**State:** B304 firmware candidate is structurally verified, available in the user's B304 review archive, but `flash_approved=false`. Only a **controlled owner-approved hardware trial of this exact SHA** may establish real-time improvement. Do not flash just because this audit passed. A new complete-project backup and explicit approval should precede installation. If the owner chooses to test, record FM856 versus FM857 manual drum tapping and Legacy vs non-Legacy filter separately, with matched project/load, CTL/OPS/MIX/TOT/LATE/FLIP and audible clicks. Preserve FM854 rollback and existing project recovery files.

Offline report artifact (not firmware): `B305_FM857_INDEPENDENT_AUDIT_REVIEW_ONLY.zip`.
