STAGE BG -- FM-1 B-Boy Edition -- One-Copy A/B/C USB Transaction Core
====================================================================
SOURCE-ONLY. NO FLASHABLE FWSC. NO LIVE MIDI TRANSMISSIONS.

Ground truth: user-supplied StageBF_Link_Report.json confirmed FM805 one-copy
source *linked* on their Mac: app 334240 bytes; remaining original app tail
247324; RAM 93536; fast RAM 4460. It did not approve hardware installation.

What changed in this stage:
  - stagebg_wire.c/.h: NEW BBX2 prefix 7D 42 42 03, not the existing receipt
    prefix 7D 42 42 02. No old receipt button can silently write samples.
  - Each of A/B/C supports ERASE/BEGIN, 2400 x 32-byte DATA, VERIFY, COMMIT;
    plus READ_BEGIN/2400 READ/READ_END for exact audio readback.
  - Packet acknowledgements checked per nonce, slot and packet index; the
    immediately prior packet may be retried without writing it a second time.
  - BEGIN needs a blank project, stopped transport, explicit Mac confirmation,
    physical device confirmation, and verified backup OR Replace Anyway.
    The physical confirmation hook has NOT been implemented in actual FM-1 UI.
  - Added bounds to StageBF read/write/erase operations for 0xA0000..0xD8FFF.
  - Companion bboy_onecopy_wire.py provides OFFLINE packet planning,
    acknowledgement checks, and exact sample-readback verification.
  - Existing FM-1_804 SAVE/LOAD, legacy BBX1 receipt, other instruments,
    Companion 0.14.41 and recovery firmware are not patched or replaced.

DO NOT FLASH: this is an offline protocol/storage implementation, NOT a NOR
adapter, firmware service, Companion USB send or a fully integrated hot swap.
Next integrated firmware needs a verified AC791N NOR adapter, hardware physical
confirmation, OTA FIFO service hook, plaintext XIP validation and a controlled
provisioning bridge. Final one-copy firmware must REMOVE original embedded A/B/C.
Any temporary factory fallback during migration must be retired, not permanent.

Known product tradeoffs:
  - Fixed slots at 76,800 bytes / 5.33 seconds each at 14,400 Hz for now.
  - In-place write: interrupted update destroys only the selected sound.
    Companion backup-before-replace or owner override must be explicit.
  - The freed original embedded audio occupies space in fixed app geometry;
    it is not automatically new filesystem space until flash geometry is changed.
  - Validated Mac cross-link does not establish plain-XIP safety on hardware.

Mac commands (after placing ZIP in Downloads):
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_StageBG_OneCopy_USB_Core_SOURCE.zip
  bash scripts/run-stagebg-macos.sh
  cat hardware/ac791n/build/stagebg_wire/StageBG_Protocol_Report.json

The single build/check script compiles native tests with system cc and runs six
Python protocol checks; it does not require JieLi SDK or a connected FM-1.
