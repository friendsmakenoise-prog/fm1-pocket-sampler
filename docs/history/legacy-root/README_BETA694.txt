B-BOY HARDWARE BETA 6.9.4 — READ-ONLY USB CAPS (FM-1_991)
===========================================================

STATUS: SOURCE PATCH ONLY. THIS IS NOT FLASHABLE FIRMWARE.
NEVER FLASH WITHOUT INDEPENDENT BINARY AUDIT.

Changes (only from Beta693 / FM-1_990):
- Adds a 7-byte non-commercial SysEx GET_CAPS request received in the
  existing foreground USB service. Replies with 39 bytes including F0/F7.
- A 2-byte 7-bit nonce echoed in the response and bounded 7-bit checksum.
- Reports boot-time supported flash-JEDEC boolean and *declared* pinned V15
  memory geometry; does not read VM contents or scan flash sectors.
- Compiled application identity moves 990 -> 991 and all inherited feature
  markers follow existing build validation.
- Only the existing OTA staging range remains writable: 0xE0000..0xE5000.
- Unknown/non-B-Boy SysEx messages fall through to the original OTA handler.
- The original 3x76800-byte A/B/C ROM audio stays byte-identical.
- No actual project storage, audio transfer, sample writes or free-space report.

READ-ONLY REPORT:
  Chip ID matches supported JEDEC value at existing startup (boolean)
  Declared pinned stock flash footprint: 0x100000 = 1,048,576 bytes
  Three 14.4kHz mono G.711 u-law embedded samples = 230,400 bytes total
  Declared stock V15 protected VM range: 0x97000 to 0xED000
  Verified writable sample capacity: 0 bytes / UNKNOWN
  Write-enabled flag: 0 (no write commands added)

Critical caution: THE STOCK VM RESERVATION OVERLAPS the provisional SLOOP
Felucca data-sector map (0x97000..0xE0000). It also overlaps the inherited
OTA staging window. No unassigned persistent sample space has been proven.

INSTALL SOURCE PATCH ON THE MAC (requires all inherited Beta693 files already
present in the user's repo, plus pinned JieLi toolchain and stock V15 FWSC):

  cd /Users/frien/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_Beta694_ReadOnly_Caps_Source_Patch.zip -d .
  python3 -m unittest discover -s tests -p 'test_beta694*.py' -v
  bash ./scripts/build-hardware-beta694-macos.sh

The build must generate:
  hardware/ac791n/build/FM1_BBoy_Hardware_Beta694.fwsc
  hardware/ac791n/build/Beta694_Build_Report.txt
  hardware/ac791n/build/Beta694_Preflight.txt

UPLOAD ALL THREE BACK HERE BEFORE FLASH for independent binary audit.
The standalone companion v0.9 is safe to try immediately, but its Beta694
capability button will not receive a reply from an older FM-1_990 firmware.
Do not modify the official stock FWSC, protected loaders, or write range.
Do not push audio-bank assets to a public repository.

Rollback/reference: retain the independently reviewed Beta693 package and
last physically tested known-good fallback separately. Compiler/source
regressions DO NOT demonstrate safe flashing or target runtime performance.
