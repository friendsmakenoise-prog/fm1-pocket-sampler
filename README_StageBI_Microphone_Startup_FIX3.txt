STAGE BI — FM-1_805 COMPANION NATIVE MICROPHONE STARTUP FIX 3
============================================================

What failed in FIX2:
  The previous installer required Contents/Resources/BBoyNativeHost.m inside the
  installed 0.14.42 .app. Some installed apps have the compiled launcher but
  omit its original source. The old check incorrectly treated this as corruption.

What FIX3 does:
  - Clones the installed B-Boy Companion FM805 Provisioner Lab.app into a
    SEPARATE B-Boy Companion FM805 Mic-Safe Lab.app.
  - Verifies the exact three published FM805 Python modules (SHA-256 pinned).
  - Uses the app's native host source if it is actually bundled, otherwise
    takes the GitHub-tracked, architecture-aware BBoyNativeHost.m from the
    prior working FM784 Stage M ancestor, with exact pinned Git blob SHA-1:
       507dc9239a6b3ba3348faa842b45ff3daade0c6e
    That source must already exist in the user's local fm1-pocket-sampler repo.
    This installer never downloads arbitrary code at run time.
  - Removes the native startup requirement that microphone access be granted
    just to open MIDI/sample/project/backup workflows. It does not grant or
    change microphone permissions. Audio capture still respects macOS TCC.
  - Supports Contents/Resources/CompanionRuntime OR top-level Resources.
  - Recompiles the native launcher with the original executable's CPU archs,
    signs and verifies the NEW app; the old apps and firmware are untouched.

Mac commands (from the repo root):
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_StageBI_Companion_Microphone_Startup_FIX3.zip
  python3 scripts/install-companion-fm805-micsafe.py --check
  python3 scripts/install-companion-fm805-micsafe.py --install && open "$HOME/Applications/B-Boy Companion FM805 Mic-Safe Lab.app"

Expected --check:
  PASS: exact 0.14.42 FM805 Python modules verified
  NATIVE SOURCE: pinned archived native host
  PASS: native launcher mic startup gate identified and removed in proposed source

If the check stops because pinned archived source is absent, do not bypass it or
rename an unrelated native host. Share the STOP output. The recorded GitHub
path is:
  FM1_BBoy_Companion_v1431_FM784_StageM_FIX2/
  Install B-Boy Companion FM784 Stage M.app/Contents/Resources/BBoyNativeHost.m

Note: The exact 0.14.42 launcher source wasn't bundled on this Mac, so FIX3
rebuilds from the pinned historic architecture-aware native host. It retains
its MIDI/Audio interpreter checks and uses the current app's identical Python
feature modules, but runtime startup MUST still be confirmed on macOS.

No changes to FM-1_805 hardware, sample audio, NOR access, project SAVE/LOAD,
existing Companion apps, macOS TCC database or EVO interface configuration.
