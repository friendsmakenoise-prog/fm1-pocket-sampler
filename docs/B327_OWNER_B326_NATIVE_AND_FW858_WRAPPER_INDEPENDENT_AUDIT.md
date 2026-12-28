# B327 — independent B326 native acceptance and saved-FM857 FM858 wrapper review

**Evidence date: 28 December 2026. Status: PASS offline only; NO firmware installation or hardware approval.**

## Actual owner B326 ZIP: independently reopened and audited

- Owner uploaded B326 native ZIP: 433,152 bytes, SHA256 327183a2917350d20a0232a621727995735cd14fab2dad7dbe5e310c0fa7c2ec. 27 unique safe members, all ZIP CRCs pass.
- Combined B323 signed32 mixer plus B317 C0HX raw TIMER display PI32v2 APP: 185,128 bytes, SHA256 e84cc0b02ee298da13c80732342ab8336eb02ed63c4482b852362f6ee1b8cc7f. Original FM857 executable occupied 185,180 bytes: exactly 52B below the fixed boundary.
- Original B323 native CPU0/CPU1 parent is byte-identical: 182,360 bytes, SHA256 06e77381ed171827afc81a6c0bc0eb59cadb8416110ab6c186a51431c594dafd. Shared CPU1 mailbox 64B aligned, CPU1 stack 3,072B, transport link 20B, static RAM reserve 5,856B.
- Parsed actual native PI32v2 ELF sections independently: appended AUTO overlay 2,540 bytes and filter overlay 228 bytes, exact byte matches to linked application; neither added new data, BSS or forbidden RAM section.
- Independently computed all nine approved relative PI32 CALLs: seven redirected to AUTO/filter and two original direct FMUS display calls. Exactly 21 bytes changed inside original native parent and all confined to approved CALL windows. 53 old overlay aliases rebased (12 moved); two original B313 diagnostic symbols added to AUTO linkmap.
- Opened every B326 dual-core emulator log and checked each log SHA. 9/9 cases successful without trace exhaustion; all 45 audio/voice/drum/gain/nonzero fields bit-exact to accepted B313, B323 and B308 evidence. Digest fault still fails closed at first_failure=6.
- Independent owner acceptance JSON: B326_INDEPENDENT_NATIVE_EMULATOR_ACCEPTANCE.json, SHA256 25198975659985baaac2351431394356a8477e48fcc16e8af1ee74c68eaadf1f.

## B327 offline FM858 packaging and positive control

- Saved FM857 source exact FWSC SHA256 dbad28f39c761d91a1595b673f323ad6c08b79b64fac119410ba2596c63ea5c2; preserved historical FM854 rollback reference SHA256 6b44f4304ed31d7a8024b2257e977aad52a802a573ef1cafbd2a39fc12142baf.
- Before packaging new code, reconstructed original accepted B317 FM858 FWSC **BYTE-FOR-BYTE** from the saved FM857 firmware envelope and B317 original 185128B native APP; exact old output SHA256 9adec1c0e9fba31ba700a2ec035b5f879e739152c6f2cbfda3e8bef076a45a57. Failure of this positive control would have stopped B327.
- Then rewrapped actual B326 app, replacing exactly two FM-1_994 source placeholders with distinct FM-1_858 product identifiers. B327 output 699,956 bytes, SHA256 038e0745b1d79bd58b29fd1f0613812125fef612e0a16752d6cc11154f7465a4.
- All 20 outer product frames, 8 UFW entries, outer/header/flash CRC, rolling-XOR plaintext SFC flash, 7 JLFS rows, two updated app/area CRCs, and 7 unchanged nonflash UFW members were validated after reopening.
- Compared new B327 decrypted flash against saved original FM857: 165,033 changed decoded bytes total: **165,025 confined inside new 185128B app**, **8 in the two required JLFS CRC/header words**, zero changes elsewhere. The full saved sound-bank/NOR area from 0x5A000 to 0x93000, first 0x4000 bytes, other five JLFS rows and all post-APP data were byte-identical.
- Original FM857 remaining **52-byte occupied executable suffix** was preserved, not treated as blank FF; SHA256 ab682e54e7db9759379177f583e0fe193ffa859fab9080f1c652d84605da0a34.
- The first sound-bank gap remains 166,840 bytes. Compared against old B317 FM858 file, new B327 has 112,131 decoded-flash byte differences, of which 8 are necessary CRC/header bytes. All nonflash entries and saved sound/journal zones match B317.
- B327 review bundle: B327_B326_GAIN_C0HX_FM858_FWSC_REVIEW_ONLY.zip, 529,521 bytes, SHA256 25025e16e7b4224ca9cc8a6bea5cb4fe735d28b316d5b00360f96fc8aced7f1c. Includes review-only FWSC, receipt, DO_NOT_FLASH README.
- Independent full wrapper audit: B327_REVIEW_ONLY_FM858_PACKAGING_AUDIT.json SHA256 e86ff62a87ac51651e501dbb001d46cb8552191653769bff7ed4b206caffc1d8.

## Limits / unsatisfied hardware gates

**DO NOT FLASH or place B327 FWSC into M-UPGRADE.** The wrapper preserves bytes against the SAVED FM857 FWSC, NOT a fresh physical readback of the user's custom A/B/C, DX7/Bass, drum NOR or project journal. Manufacturer VM overlaps custom journal. Real hardware restore and rollback remain untested.

The two independently consistent Complete Project backups and B319 offline no-FWSC recovery rehearsal are accepted evidence only. The running Companion 0.3.35 was not updated; existing Web Companion 0.3.36 source allows FM858 but original macOS CI was cancelled and live physical FM858 restore untested.

C0HX measures raw first FM CPU0 voice TIMER peak, not calibrated microseconds, CPU1 remaining WCET, join-wait or Sample C post-join MIX time. B324 adaptive CPU symbiosis still DENIES extra overlap without real hardware calibration. Nine musical emulator cases do not establish real Sample C timing improvement or glitch elimination.

Next: verify Companion Mac/source support where feasible; plan a separately consented, reversible hardware diagnostic with explicit physical NOR/rollback protection and matched Sample C audible and TOT/MIX/LATE/FLIP benchmarks. No automatic flashing, no change to installed FM857.
