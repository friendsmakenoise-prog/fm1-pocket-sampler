B-BOY BETA 6.4 FIX1 — BUILDER IMPORT CHAIN REPAIR
================================================
Firmware target FM-1_971. This is a SOURCE PATCH, not a flashable firmware.

FIXES (no C bass engine / FM DSP / stock-package changes):
- FM_RENDER now uses the existing Beta631 SAMPLER_MIX signature.
- Normal loop signature correctly comes from Beta63, not Beta631.
- Six-voice allocator / DSP-audio-service checks now resolve through
  Beta631 -> Beta63 -> Beta58 and Beta631 -> Beta63.
- Linked legacy caption guard is called from the Beta62 ancestor.
- Updated old test assertion which erroneously expected the broken reference.
- Added tests/test_beta64_builder_import.py: verifies ancestor names with
  Python AST; also imports the full builder in a clean subprocess on a
  complete local repository before attempting a JieLi build.

INSTALL: in ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_Beta64_Mono_Bass_FIX1_Source_Patch.zip -d .
  python3 -m unittest discover -s tests -p 'test_beta64*.py' -v
  bash ./scripts/build-hardware-beta64-macos.sh

A full JieLi build has NOT been completed in this environment: its pinned
compiler and the full earlier build chain are installed on your Mac.
Do not flash Beta64 until its compiled .fwsc, build report and preflight
have been uploaded and independently audited. Keep working Beta631 available.
