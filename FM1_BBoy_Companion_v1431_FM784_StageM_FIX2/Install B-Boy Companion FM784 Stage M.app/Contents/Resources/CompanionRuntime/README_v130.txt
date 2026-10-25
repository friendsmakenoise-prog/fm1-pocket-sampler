B-BOY COMPANION v0.13 — VERIFIED FIRMWARE PREPARATION (MAC)

First user-tested firmware-to-Companion integration.
Current firmware source: hardware-confirmed FM-1_996, pinned SHA256
8311e231acf72f3f4a4ab2301be46c7e9336cb6b9fd0758b9a0bcf785e3689ba.
The base FWSC is bundled inside the app. No terminal, source repository or compiler is
required for firmware building. Initial app installation uses the same tested
Objective-C native installer as v0.12.6, which compiles/signs the small launcher.

USAGE
1. Open B-Boy Companion.app via Finder/Applications, grant microphone access if asked.
2. Record from EVO 4 loopback or drag/open audio. Trim and prepare A, B and C.
3. Click Build & Install... (or the Build & Install tab).
4. Check 'Version installed on FM-1' against the actual unit (defaults to FM-1_996).
5. Click Build A/B/C + Verify Firmware and confirm offline preparation.
6. The app regenerates the 3-slot bank, builds FWSC and independently checks it.
7. Reveal firmware in Finder, then open M-UPGRADE and install the exact .fwsc.
8. Audition all three slots and confirm version on device.
9. ONLY THEN click Mark tested firmware installed to remember device identity.

SAFETY
- NEVER flashes, updates, erases or writes USB / physical FM-1 storage.
- Original FM-1_996 image is pinned and verified before any output.
- Only the 3 G.711 u-law 76800-byte slots and two identity characters change.
- FWSC wrapper identity, JLFS and outer checksums are recalculated.
- Separate independent binary parser verifies the firmware and protected assets.
- Never overwrites prior firmware. Build failures do not publish firmware.
- Next identities: FM-1_997, FM-1_998 and FM-1_999 ONLY.
  3-digit limit is deliberate; DO NOT wrap, truncate or attempt 4 digits.
- Persisted version is based ONLY on the user's explicit hardware confirmation.
- Audio sample swapping still requires M-UPGRADE. This is NOT live USB transfer.
- Project saving and writing manufacturer VM storage remain DISABLED.
- Keep working FM-1_996 available for recovery.

Outputs in ~/Documents/FM1 B-Boy/Firmware Updates
FM1_BBoy_CustomROM_FM-1_997_ABC.fwsc
FM1_BBoy_FM-1_997_Verification.txt

Running test suite (developer only):
cd runtime && python3 -m unittest discover -v
