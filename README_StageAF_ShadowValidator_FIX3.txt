FM-1 B-BOY — STAGE AF / FM-1_792 LINKED VOICE SHADOW VALIDATOR FIX 3
=============================================================================

Problem
-------
The last Mac compile recovered 1,232 real app bytes (free 17,628 B against
16,384 B reserve), then stopped when the new voice validator attempted to
reverse the final FM-1_792 source from an inherited Beta691 identity shadow.
That shadow has already had historical source names/identities rewritten, so
its source bytes cannot equal the final audited FM-1_792 C. This was a harness
error, not evidence of a changed sound or a bad compiler/linker.

Fix
---
* Independently verify the REAL generated FM-1_792 source against the exact,
  previously reviewed FM-1_791 source; all eight 155-byte original voices must
  decode byte-identically from the exact 6,400-byte linked 50-voice bank.
* Confirm none of the 1,240 redundant original voice bytes remain in the
  linked app. Corruption and duplicate rejection are still mandatory.
* Call the ORIGINAL historical Beta691 check_linked() UNCHANGED with a
  TEMPORARY IN-MEMORY verification view of the compiled app, containing only
  the eight already-proven 155-byte voices appended for its old representation
  assertion. The temporary bytes never enter the firmware, ELF, or ZIP.
* All original Beta691 unrelated checks still run and can stop the build.
  The previous older-identity source-shadow remains passed to the unmodified
  checker exactly as the historical build designed.
* Verify the original checker is restored after nested build, and verify that
  it ran at least once. Do NOT relax app tail (16 KiB), RAM, OTA or sample guards.

Changes in this patch
---------------------
hardware/ac791n/tools/beta904_stageaf_controls.py
hardware/ac791n/tools/build_beta904_stageaf.py
tests/stageAF/test_link_equivalence_gate.py

No runtime firmware source, USB receiver, ROM sample, project journal, drum
kit, FM preset values, bootloader, recovery tool, or write permission changed.

Four Mac commands
-----------------
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_StageAF_FM792_InheritedShadow_FIX3.zip
bash scripts/run-stageAF-voice-dedup-macos.sh
bash scripts/build-beta904-fm792-macos.sh

If the final Mac link succeeds, upload
hardware/ac791n/build/Beta904_FM792_Voice_Dedup_Review_Bundle.zip

DO NOT FLASH FM-1_792. FM-1_791 remains the working hardware baseline.
