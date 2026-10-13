FM-1 B-Boy Edition — Beta 6.9.7 physical USB diagnostic HOST ONLY
==================================================================

This is a temporary stand-alone helper alongside Companion v0.9. It does NOT
modify the Companion UI or FM-1 firmware, and it does NOT grant write access.

FIRST: On the FM-1, verify FM-1_992 boots and sampler/synth/sequencer still play.
With Companion v0.9, check identity 3/3 and successful GET_CAPS response.
Close Companion before launching this diagnostic (to avoid MIDI port conflicts).

In Terminal (four commands):
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_Beta697_ReadOnly_USB_Diagnostic_Mac.zip -d .
  python3 -m unittest discover -s tests -p 'test_beta697_host_probe*.py' -v
  bash ./scripts/run-beta697-readonly-probe-macos.sh

The host tool should find 'Felucca' MIDI IN and OUT automatically. It prints
and waits for explicit YES confirmation before sending any messages. No USB
messages are sent without confirmation. Keep the instrument idle for the test.

Output: hardware/ac791n/build/Beta697_Physical_Flash_Probe.txt
Upload that report to ChatGPT. If there are multiple Felucca ports, the tool
stops and lists them; rerun with --input 'exact in name' --output 'exact out name'.

THE HARDWARE READS UP TO 96 BYTES TOTAL across three VM addresses: 0xA0000,
0xB4000, and 0xC8000. The host receives only status, 0xFF/0x00 counts and an
FNV-1a fingerprint for each 32-byte sample. It does not receive raw storage.

These 32-byte observations DO NOT establish that a sector is blank, safe to
write, unallocated, or wear-appropriate. Persistent writable capacity is still
zero authorised bytes. Do not run the firmware installer during USB probing.

If the device misbehaves or the diagnostic reports STOP, do not repeat probes;
share the report and results first. Keep the known-good 6.9.4 rollback firmware.
