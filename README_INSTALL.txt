FM-1 B-Boy Edition: Beta 4.6 factory voice fidelity comparison
==============================================================

INSTALL PREREQUISITE: the exact working Beta 4.5 FIX3 source from the previous
hardware-proven build, including unmodified Beta 4.4/Beta 4.3.2 builders.
Do not install over an unrelated repository version or remove existing files.

1. Save your known-good Beta 4.5 .fwsc and source archive safely.
2. Unzip this archive at the ROOT of your existing fm1-pocket-sampler repository.
3. On your Mac:
      cd ~/Documents/GitHub/fm1-pocket-sampler
      python3 -m unittest discover -s tests -p 'test_beta46_*.py' -v
      bash ./scripts/build-hardware-beta46-macos.sh
4. ONLY IF THE BUILD SUCCEEDS, upload for independent review:
      hardware/ac791n/build/FM1_BBoy_Hardware_Beta46.fwsc
      hardware/ac791n/build/Beta46_Build_Report.txt
      hardware/ac791n/build/Beta46_Preflight.txt
5. DO NOT FLASH THIS UNREVIEWED CANDIDATE.

BETA 4.6 SCOPE:
 - Eight ORIGINAL FM-1 preset parameters reconstructed from DX7 VMEM as VCED,
   exact reversible 128->155 byte conversion and frozen 1024-byte source hash.
 - HOME > SYNTH, turn PRESETS to select the 8 named factory presets.
 - New patch takes effect on NEXT key note-on, no editing of a sounding voice.
 - Synth sequence lane plays through selected factory patch too.
 - Old five 3.6 engineering voice arrays preserved for regression validation.
 - Other instruments, sequencer clock, FM held-note duration, stock recovery,
   no-VM-write policy and nonblocking LCD not modified by this source overlay.

CRUCIAL HONESTY NOTE:
 - This version targets authentic ORIGINAL PATCH PARAMETER DATA, not guaranteed
   byte-perfect sonic output. Existing core does not yet run DX7 pitch EG or
   amplitude/pitch LFO modulation, and is still monophonic.
 - Do not interpret a silent/quickly fading patch as proof the preset is broken
   until comparing full envelope settings with original DX7 behaviour.
 - CPU and ROM/RAM budget must be measured by your Mac cross-compile reports.

ORIGINAL SOURCE:
 https://github.com/KingParamount/fm1-factory-presets
 banks/FM-1_factory_128voices_packed.bin
 selected zero-based factory slots 0,1,2,3,32,33,34,35
 original full-bank Git blob SHA1: 529ae43435c1766206295ca5fbf69ace55eaeabb
 expected chosen 1024-byte SHA256:
 2509f6feee3397d65ebdcb7835155f31ee93815c1f271eb1389a86d647cadb4a
 VMEM/VCED bit packing crosschecked against Dexed Cartridge::packProgram.
 These patch parameters originated from Yamaha DX7/community sources as
 reconstructed by the original FM-1 factory preset recovery project.

BETA 4.6 FIX1 — LINKED PITCH TEST DIAGNOSTIC RETENTION
----------------------------------------------------
The initial Beta 4.6 source build could stop with:
  STOP: required Beta 4.3.2 markers missing from linked app: ['PITCH TEST']
Because the authentic factory voices replaced the only live C reference to
BB_DX7_VOICE_BANK, the JieLi linker discarded the old five-patch diagnostic
bank and the original PITCH TEST voice name. This is not a malformed preset.

FIX1 retains a live original-bank fallback only for an invalid factory index.
All normal 0..7 factory selections still choose exactly the original factory
VCED voices; the former A-E diagnostic bank is preserved as a binary regression
anchor. This does not change timing, memory writes, audio sample conversion,
firmware patching, recovery, UI navigation or the normal preset behaviour.

Apply this FIX1 archive on top of the existing Beta 4.6 install; its internal
relative paths overwrite the earlier Beta 4.6 builder and tests.
Run `python3 -m unittest discover -s tests -p 'test_beta46_*.py' -v` and then
`bash ./scripts/build-hardware-beta46-macos.sh` as before. Do not flash any
new candidate until its firmware, build report and preflight are reviewed.
