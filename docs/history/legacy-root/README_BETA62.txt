B-BOY BETA 6.2 FIX1 -- GLO DRUM CLEAR + SCREEN WORDING
================================================
Firmware identity: FM-1_968 (Mac compile required; NOT a flashable ZIP)
Parent: hardware-tested Beta 6.1B / FM-1_967

INSTALL AT THE CHECKOUT ROOT
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_Beta62_GLO_Clear_UI_FIX1_Source_Patch.zip -d .
  python3 -m unittest discover -s tests -p 'test_beta62*.py' -v
  bash ./scripts/build-hardware-beta62-macos.sh

Expected results, inside hardware/ac791n/build:
  FM1_BBoy_Hardware_Beta62.fwsc
  Beta62_Build_Report.txt
  Beta62_Preflight.txt
Upload all 3 for INDEPENDENT binary, stock-layout, resource and recovery audit.
DO NOT FLASH before approval. Keep tested Beta 6.1B to roll back.

FIX1 BUILD REPAIR
- Corrects a Mac JieLi compiler error in the drum tools renderer: the
  inherited BB50_TOOL_CLEAR macro is declared too late for bb52_render.
- Defines an early UI-only constant for tool index 2 (CLEAR KIT), preserving
  the existing command-routing logic and all audio/sequence code.
- Adds a native-C regression test compiling the exact displayed label
  expression without BB50_TOOL_CLEAR being defined.

WHAT CHANGES
- GLO tools on DRUM SEQ: rotate SELECT to choose HALF, DOUBLE,
  CLEAR KIT, CLEAR PAD. This preserves the original internal clear-track
  command (all drum lanes) and exposes a safer selected-pad clear.
- CLEAR PAD empties only the selected lane, e.g. KICK; other drum lanes stay.
- CLEAR KIT removes events from all 16 drum lanes, but not sample data.
- Destructive CLEAR actions need TWO short SELECT presses; rotating SELECT,
  leaving GLO or changing selected pad cancels the confirmation.
- While playing: a confirmed clear is queued until the next 384-tick bar
  boundary, before drum hits on the downbeat, without stopping transport.
  While stopped: the confirmed action takes effect immediately.
- A queued drum clear supersedes an earlier queued HALF/DOUBLE, and choosing
  another tool cancels a queued clear. STOP cancels pending drum edits.
- The inherited undo snapshot is taken before a clear. To UNDO, stop
  recording if overdubbing, then long-press SELECT (existing behaviour).
- Tidy drum title and tool hints, Synth preset status, FM sequencer caption.
- An explicitly bounded, ONE-ASCII-BYTE post-link rodata caption correction
  changes historic "POLY 2 NOTES" to "POLY 6 NOTES" if that linked legacy
  caption is still present, with exact surrounding text and length checks.
  If compiled code layout differs unexpectedly, build STOPS rather than edits.
- VPEK/HPEK/FMUS, six-voice synthesis, FM extended chord/ARP routing,
  sequencer timing, sample/drum playback, DMA/LCD/USB recovery are preserved.

VALIDATION
- Prior Beta 6.1B validators and the full stock/voice/sample gates run first.
- Source protection compares live DSP, priority, CHORD, ARP, drum REC and
  sequencer functions byte-for-byte. Only clear control + UI are edited.
- Native-C test compiles the actual clear routines and checks clear pad vs
  all kit, double-press confirmation, bar quantisation, undo snapshots.
- Caption test proves exactly one character changes and rejects duplicates.
- Tests are not a substitute for the JieLi compile or physical playback.

CAVEATS
- CLEAR KIT is destructive to the entire 16-pad DRUM TRACK, while CLEAR PAD
  affects only the currently selected drum pad. The distinction is intentional.
- During playback, clearing while recording/overdubbing may immediately
  record new hits into the cleared lane. Stop REC first if you want silence.
- The 6.1B extended-pitch source uses virtual note identities. Its existing
  limitations are unchanged by this UI/control patch.
