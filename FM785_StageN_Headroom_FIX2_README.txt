FM-1_785 Stage N — Headroom FIX2 (JieLi size STOP)
===================================================

The preceding build compiled successfully but STOPped at the inherited real
resource gate: flash app free tail < 16KiB OR data+bss > 96KiB OR fast RAM > 24KiB.
The two unused-variable warnings do not cause the STOP.

Why the linked code was wasteful:
FM-1_785 had a fully implemented NOR journal compiled into the PERFORMANCE
image despite having no approved flash base and NULL read/program/erase IO.
No project could ever be persisted with that disabled bridge. Paying its
flash footprint served no purpose.

What FIX2 changes:
- Journal .c/.h stay in the repository for the host-tested persistence design.
- The firmware includes only a compact, explicitly RAM-only SAVE/LOAD seam.
- Hardware SAVE retains the existing Stage D RAM project snapshot behaviour.
- No journal functions, flash writer, driver or diagnostic are linked into the
  performance image. No physical NOR writes can be issued by this change.
- Adds a read-only actual JieLi resource measurement (app free tail, RAM,
  fast RAM) emitted at link time, even if the inherited guard subsequently
  STOPs. It does not bypass or weaken any threshold.
- Unique pending updater identity remains FM-1_785 (never installed).
- Samples, synth, bass, sequencer, FX, Companion protocol stay inherited.

Four Mac Terminal commands:
 cd ~/Documents/GitHub/fm1-pocket-sampler
 unzip -o ~/Downloads/FM1_BBoy_FM785_StageN_Headroom_FIX2.zip
 bash ./scripts/build-beta896-fm785-macos.sh
 ls -lh hardware/ac791n/build/Beta896_FM785_SafeBridge_Review_Bundle.zip

If build passes: send only the Review_Bundle.zip for linked audit.
If it still STOPs: send only the three resource measurement lines from the
Terminal or Beta896_FM785_Resource_Measurement.txt. No repeated diagnostics.

IMPORTANT: This remains source/review only and does NOT persist music after a
power cycle. DO NOT FLASH a RAM-only update merely because it now fits. A
meaningful installed update will require authorised physical storage and a
space-budgeted journal implementation, possibly offset by removing lower-value
features. Keep FM-1_784 and the private verified full-flash backups intact.
