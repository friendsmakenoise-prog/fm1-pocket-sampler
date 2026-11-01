B-BOY BETA 6.4 FIX2 -- IMPORT SMOKE + BETA4.4 NAVIGATION ANCHOR
================================================================
Firmware target FM-1_971. SOURCE PATCH, not a flashable firmware image.

WHY THE FIX1 BUILD STOPPED
1) The unittest builder-import smoke used importlib without adding
   hardware/ac791n/tools to sys.path. The older build_beta35.py expects a
   sibling module named build_beta01, so that isolated smoke test failed.
   This was a TEST harness path error; it did not prove the firmware failed.
2) The bass patch expected bb430_open_seq() to start directly with the SEQ
   page check. Beta4.4 added an `old_track` declaration and a HOME/MIXER
   guard at that exact location. The source replacement therefore failed.

FIX2
- Explicitly add the repository's hardware/ac791n/tools directory to the
  fresh subprocess's module search path for the real builder-import test.
- Insert bass-page routing at the start of the brace-balanced inherited
  bb430_open_seq() definition, preserving Beta4.4's original function body.
  Fail closed if its old_track declaration, original SEQ path, note-edge
  silencing or page redraw are missing or duplicated.
- Add test_beta64_open_seq_regression.py, exercising the patched function
  against a Beta4.4-style prologue in C and testing both bass navigation and
  the original SEQ navigation, plus unexpected-source rejection.
- No change to bass audio DSP, presets, sample engine, stock boot resources,
  firmware identity, source bank or intended user-visible behaviour.

LOCAL TEST STATUS
71 tests run: 66 passes, 5 environment-dependent skips, zero failures.
The full inherited source tree, stock firmware and pinned pi32v2 JieLi
compiler are on the user's Mac, not in the isolated local test environment.
A completed .fwsc build and an independent binary audit remain mandatory.

MAC INSTALL / BUILD
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_Beta64_Mono_Bass_FIX2_Source_Patch.zip -d .
  python3 -m unittest discover -s tests -p 'test_beta64*.py' -v
  bash ./scripts/build-hardware-beta64-macos.sh

IMPORTANT
- Do not flash until the .fwsc, build report and preflight have been
  uploaded and independently audited.
- Keep physically working Beta 6.3.1 FM-1_970 available as recovery.
