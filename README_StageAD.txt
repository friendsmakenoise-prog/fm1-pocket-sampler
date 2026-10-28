B-BOY STAGE AD — FM-1_791 LIVE USB RAM RECEIPT
=================================================
Two separate changes; this ZIP does not install firmware or modify current apps:
  * Companion v0.14.37 (separate app cloned from validated v0.14.36)
  * A user-clicked Sample A 2400-packet receipt test (FM-1_791 only).

Uses the independently audited Stage AC BBX1 packet contract. Host tests model the matching C receipt behaviour. It sends only CAPS, BEGIN,
2,400 DATA packets, VERIFY, and failure-only ABORT. It NEVER sends ACTIVATE,
does not create a writable sample bank and will not change audible Sample A.
The receiver stores only running CRC and byte offset in RAM. This is a safe
transport rehearsal, not audio hot-swapping. Stage AC firmware itself still
contains the pre-existing project-save NOR driver, already used on FM-1_790.

SAFETY / EXPERIMENTAL STATUS:
* FM-1_791 requires independent FWSC audit and a deliberate hardware test.
* Always back up the current project before installing firmware.
* OEM manufacturer VM allocations and firmware-update retention remain unproven.
* Keep FM-1_790 firmware and existing Companion available for rollback.
* Device playback, recording, preview and keys must all be idle during transfer.
* If a packet is refused or the link times out, this tool stops and attempts ABORT;
  no permanent sample-write operation exists in Stage AC.

TO TEST AND INSTALL COMPANION (after flashing independently audited FM-1_791):
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_StageAD_Crate_Receipt_v01437.zip
  bash scripts/run-stageAD-fm791-macos.sh
  python3 scripts/install-companion-crate-receipt-v1437.py --install

To test: choose matching USB MIDI ports on Projects / Sync; prepare Sample A,
stop playback, then press LIVE RECEIPT TEST on THE CRATE. Report expected:
REAL USB RAM RECEIPT PASS / 2400 packets / 76800 bytes / CRC32. Playback remains
unchanged. This does not prove any sample has been written or swapped.
