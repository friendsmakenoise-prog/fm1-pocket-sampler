FM-1_792 / Stage AF — FIX2: original synth voice changed
========================================================

CONFIRMED FROM YOUR MAC BUILD:
  JieLi free application tail 17,628 bytes. Protected reserve 16,384.
  Net free tail improvement versus FM791 (16,396 bytes): 1,232 bytes.
  Build stop: STOP: original synth voice changed

ROOT CAUSE
  Inherited Beta691 check_linked() requires eight full 155-byte VCED
  factory voices in the final executable. Stage AF intentionally removed
  their duplicate 1,240-byte table, keeping byte-identical voices in the
  original curated, 50-entry, 128-byte-per-voice packed VMEM bank.
  A raw-binary presence check must not be mistaken for a sound equivalence check.

FIX2
  Change ONLY the final two-line VCED presence assertion inside a narrowly
  scoped copy of the inherited Beta691 checker. The substitute verifies:
   - exact FM791 source SHA, fully reversible Stage AF patch;
   - all eight original VCED voices match the source-pinned 155-byte values;
   - all eight decode byte-for-byte from the curated bank;
   - the final linked app contains the 6,400-byte pinned packed bank ONCE;
   - none of the eight duplicate raw VCED byte strings remain in the app.
  Every other inherited Beta691 check runs unmodified. The original checker
  is restored in a finally block after the build. Test rejects unexpected
  legacy source changes, unfamiliar voices and corrupted packed bank.

NOTES
  No FM synth voice or sample content is changed by FIX2. No NOR/VM change.
  This patch changes build validation only, not the deduplicated firmware C.
  A passing Mac JieLi link and independent final binary audit are still
  REQUIRED before FM792 is considered for physical installation.

Run your usual four commands:
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_StageAF_FM792_LinkedVoice_Gate_FIX2.zip
  bash scripts/run-stageAF-voice-dedup-macos.sh
  bash scripts/build-beta904-fm792-macos.sh

Upload hardware/ac791n/build/Beta904_FM792_Voice_Dedup_Review_Bundle.zip
DO NOT FLASH. Keep working FM791 installed.
