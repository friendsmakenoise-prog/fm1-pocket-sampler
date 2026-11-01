B-BOY STAGE AA — Companion v0.14.35 / THE CRATE DEVICE LINK
===========================================================

RESULT: Real FM-1_790 read-only connectivity, no new device firmware.

The FM-1_790 already supports BB694 USB-MIDI capability request
F0 7D 42 42 01 01 nonceLo nonceHi F7. We use that existing endpoint
rather than flashing the working FM-1_790 just to add a second handshake.

Read-only device link verifies:
- Exact FM-1_790 identity via the existing SLOOP OTA identity service.
- Exact CoreMIDI input and output selected in Projects / Sync.
- BB694 capability reply with nonce, length, checksum and exact layout checks.
- Fixed A/B/C sample capacity, G.711 u-law 14,400 Hz mono.
- Explicitly ZERO advertised writable sample bytes. This does NOT mean
  sample hot-swap now works. No BBX1 upload command is ever sent.

Installer copies the pinned v0.14.34 Crate application to a new
~/Applications/B-Boy Companion Crate Link FM790.app
It does not replace or edit your installed 0.14.34 Crate, v0.14.33
Companion or proven FM-1_790 firmware.

FOUR MAC COMMANDS:
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_StageAA_Crate_DeviceLink_v01435.zip
  bash scripts/run-stageAA-device-link-macos.sh
  python3 scripts/install-companion-crate-link-v1435.py --install

OPEN THE NEW APP:
1. Open Projects / Sync > Refresh USB ports and check both FM-1 input/output.
2. Return to THE CRATE and click CHECK LIVE USB LINK.
3. Expected: CONNECTED, FM-1_790 and writable sample bytes 0 / LOCKED.
4. Send the exact status text if the reply isn't accepted.

The upload/save system remains FM-1_790's proven design. The next
firmware milestone is a read-only asset capability plus an independently
verified, reserved sample-storage allocation; then a disposable one-slot
transfer with full CRC/readback and recovery, NOT a blind 230 KB flash write.
