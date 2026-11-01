FM-1 B-BOY BETA 6.9.7 — BOUNDED READ-ONLY VM FINGERPRINT CANDIDATE
======================================================================

Status: SOURCE PATCH FIX 1, NOT CLEARED FOR FLASHING.
This ZIP supersedes the earlier Beta697 source patch; reapply over it.
Fix: use B-Boy bb40_audio_idle() instead of absent SLOOP project.c;
     insert probe only after B-Boy state/functions are declared;
     disable IRQs during 32-byte NOR read and restore afterwards;
     preserve full inherited Beta694 linked validation via check-only
     restoration of the original dispatch line, not firmware changes.

The hardware-tested recovery point remains Beta 6.9.4 (FM-1_991).
The 6.9.5/6.9.6 offline investigations demonstrated that SLOOP has a
3x80 KiB sample-storage design INSIDE stock-declared VM. They did NOT prove
those sectors are vacant or that any persistent writes would be safe.

Beta 6.9.7 proposes a minimal diagnostic physical READ via the EXISTING
OTA flash-read helper, with new firmware identity FM-1_992. It will ONLY:
 - answer a distinct noncommercial SysEx command (0x7D, 42, 42, 01, 02);
 - read exactly 32 bytes at ONE of 3 fixed VM addresses per valid request:
     site 0: 0xA0000, site 1: 0xB4000, site 2: 0xC8000;
 - refuse while note/preview/sequencer activity or any existing active audio voice is detected, or flash ID fails;
 - return a fingerprint / count of FF and 00 bytes (never raw device data).

No host-selected flash addresses. No new erase/program routines. No expansion
of the OTA write gate. The stock OTA, recovery, 6.9.4 GET_CAPS command,
three sample banks and DSP remain unchanged. Recovery/flash safety still
requires INDEPENDENT audit of the compiled candidate before flashing.

Even if all 32 probe bytes at a site are 0xFF, it DOES NOT mean a 4 KiB sector
(or any part of the VM reservation) is available for writing.

The USB Companion currently does not have a button for this NEW probe command.
Do not flash until the binary audit AND a suitable host test path are ready.

FOUR MAC TERMINAL COMMANDS (ZIP saved in ~/Downloads):

cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta697_ReadOnly_Probe_Fix1_Source_Patch.zip -d .
python3 -m unittest discover -s tests -p 'test_beta697*.py' -v
bash ./scripts/build-hardware-beta697-macos.sh

THREE BUILD ARTIFACTS TO UPLOAD FOR INDEPENDENT REVIEW:
  hardware/ac791n/build/FM1_BBoy_Hardware_Beta697.fwsc
  hardware/ac791n/build/Beta697_Build_Report.txt
  hardware/ac791n/build/Beta697_Preflight.txt

Do not run an installer based solely on Mac preflight success.
