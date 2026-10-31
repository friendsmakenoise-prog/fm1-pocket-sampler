Stage BI - FM-1_805 Companion 0.14.42 microphone-safe native launcher - FIX4
31 October 2026

WHY THE LAST INSTALL STOPPED
FIX3 found clang, but the active CLT compiler was missing an explicit macOS
SDK root. It attempted to resolve AppKit/AppKit.h against the runtime framework
rather than SDK headers. FIX4 selects a macOS SDK using `xcrun --sdk macosx
--show-sdk-path`, verifies AppKit.h and Foundation.h, and builds with
`-isysroot <selected SDK>`; it does not switch developer tools or change
macOS security settings.

CONTINUITY
- Source app: ~/Applications/B-Boy Companion FM805 Provisioner Lab.app
- Creates: ~/Applications/B-Boy Companion FM805 Mic-Safe Lab.app
- No existing app is overwritten or modified, and no firmware/USB/NOR action.
- The exact 0.14.42 Python feature modules remain byte-identical.
- Denied microphone permission no longer blocks startup of sample/MIDI,
  project backup and restore workflows; microphone recording itself remains
  protected by macOS and may still require approval.
- Archived native host source from GitHub is pinned as in FIX3.
- FIX4 changes only this installer script and its source/SDK regression tests.

INSTALL (requires FIX3 previously extracted as in user's existing setup)
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_StageBI_Companion_Microphone_Startup_FIX4.zip
  python3 scripts/install-companion-fm805-micsafe.py --check
  python3 scripts/install-companion-fm805-micsafe.py --install && open "$HOME/Applications/B-Boy Companion FM805 Mic-Safe Lab.app"

IF SDK CHECK FAILS
  xcrun --sdk macosx --show-sdk-path
  xcode-select -p
The complete macOS SDK headers are part of Xcode Command Line Tools. If
missing, install/update with `xcode-select --install` (user-initiated), or
choose a complete existing Xcode installation. Do not disable SIP, alter TCC,
or overwrite existing signed apps to work around developer-header problems.

HOST TESTS
  python3 -m unittest discover -s tests -p 'test_mic_safe*.py' -v
20 host tests PASS in preparation environment. Mac clang/link/sign/launch not
available here; physical app opening remains to be verified on the user's Mac.
