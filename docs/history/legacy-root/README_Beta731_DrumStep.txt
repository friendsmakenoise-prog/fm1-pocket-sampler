FM-1 B-BOY BETA 7.3.1 — DRUM STEP FIRST-PRESS SELECTION, REVIEW ONLY
======================================================================
Target firmware: FM-1_754 (EXPERIMENTAL, no flashing until independent binary audit).
Starting point: exact independently audited Beta7.3 FM-1_753 source and hardware-tested Project Sync FM-1_752 lineage.

Changes ONLY to generated main C:
 * In stopped DRUM STEP, the first pad press selects/auditions and does NOT write a step.
 * Second press on the same selected pad writes at its current edit step.
 * Switching pad resets selection, so the first press on the new pad does not overwrite notes.
 * Entering STEP via REC resets the flag even if the pad remains selected.
 * OFF, WAIT, REC, OVR, sequencer-while-playing, synth, bass and all ARP logic unchanged.
 * Project Sync snapshot and USB protocol unchanged; persistent flash writes remain prohibited.

The source helper refuses to modify any source other than the exact audited 753 SHA256:
ca869377f7b5a4b7b5fa185d3511dca13b99b827e76f1f5ac1609067f8a1b18e
The generated 754 source reverses byte-exactly to audited 753 and 752 source.

Needs files already installed by Beta 7.3 + its validator Fix1, including the Stage D/G/7.2.1 parents.
The Mac builder uses the same pinned stock + FM-1_998 + FM-1_999 references, normal JieLi toolchain and inherited safety checks.
It does NOT overwrite Beta73_Workflow_Review_Bundle.zip or the hardware-tested 753 firmware.

Four Mac Terminal commands:
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta731_DrumStep_Source_Patch.zip
python3 -m unittest discover -s tests -p 'test_beta731_drum_step.py' -v
bash ./scripts/build-beta731-drum-step-macos.sh

If successful, upload hardware/ac791n/build/Beta731_DrumStep_Review_Bundle.zip for an independent binary audit.
DO NOT FLASH a REVIEW_ONLY candidate or overwrite hardware-tested firmware.
