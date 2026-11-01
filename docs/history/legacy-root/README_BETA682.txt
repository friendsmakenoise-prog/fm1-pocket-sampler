B-BOY FM-1 HARDWARE BETA 6.8 FIX2C -- DRUM PAD HEADER & FM CAPTION
=================================================================
Firmware ID: FM-1_979. SOURCE PATCH ONLY. NOT A FLASHABLE FIRMWARE FILE.
Parent: Beta 6.8 FIX1 (FM-1_978), physically tested by user.

Why the drum kit was missing BAR/STEP:
The eight independent drum-pad lanes use bb52_render(), not the generic
bb430_render_seq() updated in Beta 6.8. A separate UI overlay is required.

Included changes:
* Individual RIM/SHAKER/CONGA/OHH/CHH/CLAP/SNARE/KICK sequencer screens show
  the pad name, BPM, PLAY/STOP/COUNT, REC mode, BAR current/total, STEP
  current/total and cyan E(edit) number.
* Drum lanes can hold 128 steps (four bars at 1/32); counters use 3 digits
  so STEP 100-128 and edit-step 100-128 do not wrap or truncate.
* Live playhead and edits use the Beta 6.8 FIX1 shared header LCD mask 0x0003.
* Removes the redundant linked POLY 6 NOTES caption which overlaps the new
  display, suppressing ONLY that uniquely identified NUL-terminated text.
  FM six-voice capability, sound/recording and other captions remain intact.
* No changes to drum/ABC/FM/Bass pattern data, buttons, transport, voices,
  audio mixing, sampler, recovery/boot or package layout.

BUILD ON YOUR MAC (four lines):
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_Beta682_FIX2C_Source_Guard_Correction.zip -d .
  python3 -m unittest discover -s tests -p 'test_beta682*.py' -v
  bash ./scripts/build-hardware-beta682-macos.sh

After compile upload ALL THREE to ChatGPT for independent pre-flash audit:
  hardware/ac791n/build/FM1_BBoy_Hardware_Beta682.fwsc
  hardware/ac791n/build/Beta682_Build_Report.txt
  hardware/ac791n/build/Beta682_Preflight.txt

NOT TESTED: the Mac JieLi cross-compile and real FM-1 LCD behaviour.
Keep known-good Beta 6.8 FIX1 and Beta 6.7 firmware for rollback.
DO NOT FLASH this source-only ZIP.

FIX2A SOURCE CHECK CORRECTION (NO CHANGE TO SOUNDS OR SEQUENCE FEATURES)
-------------------------------------------------------------------------
The real inherited C source contains both:
  static void bb52_render(uint16_t *px,uint32_t sy);
and its actual `static void bb52_render(...) { ... }` definition.
The FIX2 source checker wrongly required the signature to occur only once.
FIX2A locates exactly one brace-bearing function definition and preserves
its forward declaration, still STOPping on duplicate definitions or any
unexpected C layout. The validation fixture now includes the forward
prototype and fails on duplicate definitions. The firmware identity remains
FM-1_979. Cross compilation and preflight require your Mac.

FIX2C local regression: 21 FIX2C tests PASS; combined Beta68+FIX2C: 34 PASS.

FIX2B SOURCE CHECK CORRECTION (NO ENGINE CHANGES)
-------------------------------------------------
The Mac generated drum UI differs from our original stub in how it
counts pad step events. FIX2A STOPped on an exact historical source string:
  bb52_count_step(p,step)
That exact text is NOT a required hardware or display invariant, and
checking its spelling incorrectly rejected the inherited renderer.
FIX2B checks the same independent pad identity, step clock, grid loop,
selected-pad pagination, and standard header. It additionally verifies
that the COMPLETE inherited grid/tool-code tail is byte-for-byte
unchanged after adding the navigation display. Tests now cover a
spaced count-call, a different inherited note-count implementation,
and a malformed grid. Exactly one C function definition is still
required, and boot/sound/clock constraints remain untouched.

Local tests must pass, JieLi build requires user's Mac. Don't flash ZIP.

FIX2C SOURCE CHECK CORRECTION (NO ENGINE CHANGES)
-------------------------------------------------
The Mac generated source also does not contain the old Beta 5.2-specific
`start=(edit/64u)*64u` spelling. FIX2B incorrectly required that literal.
FIX2C eliminates source-spelling assumptions for inherited drum lane paging
and note count entirely. It uses an exact inverse-transformation guard:
removing the newly inserted BAR/STEP block and replacing the new header with
the inherited header MUST yield the entire original drum renderer byte-for-
byte. Any change to the original grid, tools, event mapping or control code
is therefore rejected. Additional tests reproduce missing `start=...`,
rewritten note-count calls, and verify the exact reverse comparison.

Local synthetic source tests pass. The generated C on the user's Mac cannot
be reproduced here without the pinned hardware input files/toolchain.
The firmware is still a candidate and needs Mac build/preflight and audit.
