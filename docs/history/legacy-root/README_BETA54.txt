MVAVE FM-1 B-BOY HARDWARE BETA 5.4 — FULL 128 FACTORY FM PRESETS
=============================================================
Candidate firmware uploader identity: FM-1_958 (8 chars)
Working hardware baseline: Beta5.3 FM-1_956, original BB-01 kit.
Inherits Beta5.3.1 FM mono sequencer changes, fixing its C compile order.

NEW
---
* PRESETS encoder on the main SYNTH screen scrolls all 128 original FM-1
  factory DX7-style patches (001..128). LCD displays number + patch name.
* Source reference: https://github.com/KingParamount/fm1-factory-presets
  128-voice packed factory file, 16,384 bytes; exact Git blob SHA1
  529ae43435c1766206295ca5fbf69ace55eaeabb
* Bass voices start at 035 BASS 1 / 036 SYN BASS1; adjacent groups contain
  additional voices. These are the authentic factory-parameter selections.
* Only the selected packed 128-byte voice is expanded into a 155-byte VCED
  buffer on preset change. The legacy original eight fully decoded patches
  remain linked as a safely retained diagnostic fallback.
* Mono sequencer's bb49_mode is now declared before its first C use.
* No blanket FM gain boost/clipping introduced: retain the balanced
  Beta5.3 mixer. Bass-drive/attack shaping can follow listening tests.
* IMPORTANT: We did NOT modify the unit's original on-board SysEx bank;
  the selected presets are included inside the custom application firmware.

PROVENANCE AND RIGHTS
---------------------
The original bank reference publisher grants CC0 to *its own capture and
reassembly work*, but does not claim rights in all underlying voice presets;
they trace to Yamaha and community DX7 sources. Keep the present firmware
for personal testing pending any public distribution review.

REQUIRES THE WORKING 5.3.1 SOURCE PATCH INSTALLED IN YOUR CHECKOUT
-------------------------------------------------------------
The previous 5.3.1 build failed BEFORE making a hardware image. That is fine;
its source patch and the compiled-safe 5.3 build must already be present in
your local Git repository. This update does not require flashing 5.3.1.

INSTALL SOURCE FILES AND BUILD A CANDIDATE ON YOUR MAC
-----------------------------------------------------
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta54_Source_Patch.zip -d .
python3 -m unittest discover -s tests -p 'test_beta54_*.py' -v
bash ./scripts/build-hardware-beta54-macos.sh

The build will reuse hardware/ac791n/build/FM-1_factory_128voices_packed.bin
if it has the EXACT pinned Git SHA1 and original eight reference voices.
Otherwise it downloads it once from the public recovery repository and
checks the COMPLETE 16,384 bytes before any source/firmware generation.
This remote dependency can be pre-fetched manually; put the exact verified
file in hardware/ac791n/build/ (or set FM1_FACTORY128_BIN to a file path).
The builder aborts immediately if the download/byte checks fail.

UPLOAD ALL THREE FILES BEFORE FLASHING
--------------------------------------
hardware/ac791n/build/FM1_BBoy_Hardware_Beta54.fwsc
hardware/ac791n/build/Beta54_Build_Report.txt
hardware/ac791n/build/Beta54_Preflight.txt

NO FLASH until independent package/partition/resource audit. The patch is
not a compiled firmware or proof of hardware readiness. Beta5.3 remains a
safe, tested fallback.

FIRST HARDWARE TESTS (ONLY AFTER APPROVAL)
-----------------------------------------
1. SYNTH page: the original validated eight correspond to full-bank entries
   001-004 and 033-036. Check 035 BASS 1 / 036 SYN BASS1 and other voices.
2. Hold FM notes while stepping preset: only newly triggered notes should
   load the new patch; listen for clicks or missed voices.
3. MONO synth step edit: second note on the same step replaces the first.
   Long held gate should release when new sequenced bass note arrives.
4. POLY/CHORD retains its two-note behaviour. Confirm both FM voice slots
   use the same selected patch.
5. Retest 16 drums, mixer FM 65% default, A/B/C and sequencer LCD.
6. No project/pattern/preset selection persistence across power-off yet.
