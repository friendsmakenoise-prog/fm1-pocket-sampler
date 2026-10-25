FM-1 B-Boy Stage N — FM-1_785 JIELI STRING.H BUILD FIX 1
========================================================
This minimal correction replaces <string.h> usage in bbn_journal.c
with local byte-copy, fill, and equality-only compare functions.
No change to the journal algorithm, memory map, storage gate, firmware
identifier, BBP1 project format, or HOME SAVE/LOAD behaviour.

FM-1_785 remains available because the previous compilation FAILED.
This is only a safe, unbound-journal REVIEW firmware source build.
No physical project flash writes are enabled; permanent saves do not yet work.

Four Mac commands (repo and original FM785 source package already present):
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_FM785_StageN_JieLi_Header_FIX1.zip
bash ./scripts/build-beta896-fm785-macos.sh
ls -lh hardware/ac791n/build/Beta896_FM785_SafeBridge_Review_Bundle.zip

If compilation succeeds, send only that review bundle for consolidated
linked-resource inspection BEFORE installing. If it stops, return the
exact STOP/error. Leave FM-1_784 installed and keep flash backups private.

Offline validation of this corrected C source:
- 21 native journal scenarios PASS, plus 5 source-integration tests PASS.
- Clang -ffreestanding -O2, -Os, and -Oz produce no unresolved symbols.
- Actual JieLi PI32v2 compilation/link is NOT verified here.

SHA256 corrected bbn_journal.c: 040745dc18e59000481730439c05f337c3cdb56e82bd912f9cb014663dfde5b6
