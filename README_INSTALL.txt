FM-1 B-BOY EDITION — HARDWARE BETA 5.1 (DRUM U-LAW PILOT)
=========================================================
Candidate identity: FM-1_953 (eight characters; distinct from Beta 5.0 FM-1_952).

This ZIP is an UPDATE/OVERLAY for your existing Mac fm1-pocket-sampler
checkout with the Beta 5.0 and previous overlays already installed.
Do not unzip it into a new/empty folder expecting a standalone build.

FIX2 — OPTIMISED STATIC MIXER SYMBOL CHECK
---------------------------
FIX1 repaired the source identity count; FIX2 recognises that a static drum
mixer may be inlined into the real-time audio service and legitimately have
no separate ELF symbol. Strict source checks for mixer routing and both u-law
reads replace that one symbol check; all other linked checks remain.
No drum data or DSP logic has changed.

THE FOUR-COMMAND MAC WORKFLOW
-----------------------------
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta51_Source_Patch_FIX2.zip -d .
python3 -m unittest discover -s tests -p 'test_beta51_*.py' -v
bash ./scripts/build-hardware-beta51-macos.sh

A successful Mac build creates THREE CANDIDATE files:
  hardware/ac791n/build/FM1_BBoy_Hardware_Beta51.fwsc
  hardware/ac791n/build/Beta51_Build_Report.txt
  hardware/ac791n/build/Beta51_Preflight.txt

Upload ALL THREE for independent verification BEFORE flashing hardware.
A successful Python test run alone is not proof of a safe flash image.
Keep the hardware-proven Beta 5.0 FM-1_952 firmware for rollback.

WHAT CHANGES
------------
* The eight original, checksum-locked 44.1 kHz drum PCM16 assets (kick,
  snare, closed/open hat, conga, clap, shaker, rim) are encoded to
  8-bit G.711 u-law at compile time.
* The exact same u-law encoder is used as in the listening previews.
* Two PCM16 sample reads in the established mixer use the already-
  existing 256-entry u-law decoder table; no second decoder table.
* The eight existing pad voices, playback phase, pitch/tune steps,
  interpolation, fade, retrigger and ordering logic stay in place.
* Existing FM, chord/arp, sequencer, A/B/C sampler banks, factory patches,
  UI and control routes are not modified (apart from build identity).
* Old PCM16 diagnostic strings remain solely for compatibility with
  inherited linked safety checks; the new "DRUM ULAW8 953" marker states
  the actual drum audio payload format.
* Original WAVs stay untouched on disk for later desktop parity work.

SAFETY NOTES
------------
- The format is LOSSY and was approved by ear in macOS preview form,
  NOT yet on the physical FM-1. It needs hardware listening and CPU stress.
- We preserve ALL eight active hardware drum hits, not all sixteen
  dormant prototype WAVs nor the entirety of the desktop drum-kit features.
- All inherited baseline source materialisation and WAV provenance checks
  run before compression. Fresh independent linked-image validation follows.
- This overlay has not been cross-compiled against the JieLi toolchain here;
  the Mac build and subsequent binary audit are mandatory.
- If any STOP appears, do not flash; send the exact Terminal message.
