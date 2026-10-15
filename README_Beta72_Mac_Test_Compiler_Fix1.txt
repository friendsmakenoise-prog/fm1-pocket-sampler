FM-1 B-Boy Beta 7.2 — macOS native C unit-test name-collision repair
=====================================================================

SYMPTOM
macOS /Library/Developer/CommandLineTools/SDKs/MacOSX.sdk/usr/include/_strings.h
already declares POSIX index(const char*,int). Our native HOST TEST defined
static unsigned index(void), causing compilation to fail under Apple's clang.

FIX
Rename the HOST TEST local helper index() to sync_reply_index(). Exactly four
source occurrences are updated: one declaration and three calls.

FILES CHANGED
tests/beta72_usb_sync_host.c ONLY.

HARDWARE / FIRMWARE
No embedded FM-1 source, generated firmware image, sample bank, USB protocol,
or firmware build script is modified. Your existing independently reviewed
FM-1_751 FWSC SHA256 remains:
387385f65aa9d639f92d888cf58baca16ed2f8002124f4e5b1cd6394bc5d3b08

This is a test harness compile fix, not a firmware bug fix. The earlier build
finished but the local Mac test suite reported 7 pass, 1 FAIL. Run all eight
tests on the Mac and confirm they PASS before flashing. Keep the previous
FM-1_750 recovery firmware.

FOUR COMMANDS
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta72_Mac_Test_Compiler_Fix1.zip
python3 -m unittest discover -s tests -p 'test_beta72_projectsync.py' -v
shasum -a 256 hardware/ac791n/build/FM1_BBoy_Beta72_ProjectSync_FM-1_751_REVIEW_ONLY.fwsc

FIRMWARE WRITES AUTHORISED: ZERO; PATCH IS OFFLINE ONLY.
