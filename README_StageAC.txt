FM-1 B-BOY — STAGE AC / BBX1 REAL USB RECEIVE, NO SAMPLE WRITES
===============================================================

What this update adds
---------------------
- An FM-1_791 firmware REVIEW CANDIDATE that consumes BBX1 SysEx over the
  existing, already-tested USB MIDI driver without replacing the OTA receiver.
- Receipt-only state for sample A: BEGIN, 2400 x DATA (32 bytes each), VERIFY,
  ABORT and CAPABILITIES. Rolling CRC32 of the whole 76800-byte stream.
- One acknowledgement per packet, with nonce, slot, chunk index and status.
- ACTIVATE ALWAYS returns LOCKED. No external-sample read, NOR audio erase,
  NOR audio program, sample switching, firmware upload or write to projects.
- Full-archive JieLi build with original FM790 Stage W, 16KiB app reserve,
  firmware boot/OTA guards, Lean50 50-preset & 3-ROM-bank identity retained.

What it does NOT do
-------------------
- Does NOT replace a sound on FM-1 or retain the sample data: no sample bank
  writes or extra 76800-byte RAM buffer. This is a PHYSICAL USB-TRANSPORT proof.
- Does NOT authorise or claim the proposed 0xA4000..0xCA000 OEM VM sectors.
- Does NOT change the successful FM-1_790 project persistent-save journal.
- Does NOT automatically install firmware, contact USB ports or send packets.

Mac — four commands
-------------------
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_StageAC_FM791_BBX1_Receiver_SOURCE.zip
bash scripts/run-stageAC-bbx1-macos.sh
bash scripts/build-beta903-fm791-macos.sh

If build succeeds upload
-----------------------
hardware/ac791n/build/Beta903_FM791_BBX1_Receiver_Review_Bundle.zip

DO NOT FLASH FM-1_791 YET. Need independent binary/ELF memory and safety audit,
then create the Companion live rehearsal sender for use on a reviewed device.
The normal FM-1_790 firmware remains a hardware-proven recovery baseline.

Protocol — 7-bit SysEx
----------------------
Request body (F0/F7 omitted):
  7D 42 42 02 OP nonceL nonceH slot indexL indexH count (hi4,lo4)*count CRC7
  slot=0 (A only); count=32 for DATA, 27 for BEGIN, 0 for other ops.
  CRC7 = (127 - sum(all preceding bytes) mod 128) mod 128.
  OP=10 CAPS, 11 BEGIN, 12 DATA, 13 VERIFY, 14 ACTIVATE, 15 ABORT.
  BEGIN payload (LE): len:u32=76800, crc32:u32, sha256-prefix:16,
                      rate:u16=14400, codec:u8=1.
  SHA256-prefix is transport metadata, NOT independently SHA-verified by
  this small receiver. CRC32 validates received bytes. Audio never written.

Reply (including F0/F7):
  F0 7D 42 42 02 60 op nonceL nonceH slot indexL indexH status CRC7 F7
  status: 0 CAPS,1 ACCEPT,2 VERIFIED,3 LOCKED,4 BUSY,5 BAD,
          6 SESSION,7 ORDER,8 CRC,9 TIMEOUT.
  Data-bearing commands require stopped transport, no active keys or preview.
  Both command and reply use the existing USB-MIDI SysEx ring, so the host
  should send NEXT DATA packet only after receiving its matching ACK.

CAUTION: Stage AC C code is NO-WRITE by design, but FM-1_791 is derived
from FM-1_790, which contains the separately hardware-tested project-saving
NOR driver at 0xA0000..0xA3FFF. Existing project SAVE still writes there.
This is a build review only, not a device installation approval.
