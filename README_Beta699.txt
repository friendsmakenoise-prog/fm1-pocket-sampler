FM-1 B-BOY EDITION — BETA 6.9.9 / FM-1_994
READ-ONLY POSITIVE CONTROLS FOR THE NOR FLASH-READ PATH
=======================================================

WHY THIS STEP IS NEEDED
The installed Beta 6.9.8 / FM-1_993 reported every one of the 960 pages
in the proposed 240 KiB region (0xA0000..0xDC000) as 256 bytes of 0xFF.
An independent text-report analysis confirmed every page address,
FF/zero count, 256-byte FNV1a fingerprint, and all sixty 4 KiB summaries.
However, all-FF readings alone cannot exclude an always-FF read-path fault.
They also cannot establish allocation ownership or make writing safe.

THIS CANDIDATE
Adds SysEx READ-ONLY opcode 0x04 to FM-1_994. It supports ONLY:
  site 0: 0x04000 .. 0x040FF    (existing programmed app/JLFS header)
  site 1: 0x05000 .. 0x050FF    (existing programmed app contents)
Exactly 256 bytes per request, only while the instrument is idle and
flash JEDEC matched. Returns status, FF/zero byte counts and FNV32 only;
no raw content and NO read of private live VM/USR regions.

The host helper calculates EXPECTED counts/FNVs from the flash.bin bytes
of the EXACT built and installed FM-1_994 .fwsc and compares them with
two live responses. A mismatch stops the test rather than making claims.

COMPATIBILITY / SAFETY
All prior B-Boy music, sequencer, sampler, GET_CAPS, Beta697 probe,
Beta698 960-page scan, and original OTA USB fallback remain inherited.
The OTA-only flash-write range remains 0xE0000..0xE5000. No new flash
write or erase calls, no sample allocator, zero writable samples authorised.
The stock UBOOT/config/sidecars and ROM sample bank must survive independent
FWSC comparison before anyone considers flashing FM-1_994.

MAC BUILD STEPS — IN ORDER
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta699_ReadOnly_Flash_Control_Source_Patch.zip -d .
python3 -m unittest discover -s tests -p 'test_beta699*.py' -v
bash ./scripts/build-hardware-beta699-macos.sh

UPLOAD THESE THREE GENERATED ARTIFACTS (DO NOT FLASH YET)
hardware/ac791n/build/FM1_BBoy_Hardware_Beta699.fwsc
hardware/ac791n/build/Beta699_Build_Report.txt
hardware/ac791n/build/Beta699_Preflight.txt

ONLY AFTER APPROVAL, FLASH AND VERIFY MUSIC/USB/RECOVERY FIRST
Then, with transport stopped, keys released and Companion closed:
bash ./scripts/run-beta699-readonly-control-macos.sh
Upload: hardware/ac791n/build/Beta699_Physical_Read_Control.txt

If two known programmed controls match, the physical NOR read path is
much better validated. The 240 KiB still remains 'under investigation',
NOT authorised for persistent writes or erased/allocated by these tests.

SOURCE CHAIN TESTED LOCALLY: 17/17 Python/native-C checks PASSED.
LOCAL MAC TOOLCHAIN FULL LINK AND HARDWARE TEST: STILL PENDING.
