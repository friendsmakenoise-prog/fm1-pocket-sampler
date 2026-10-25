B-BOY COMPANION v0.12.1 — AUDIO INPUT DETECTION FIX
=================================================

Problem found in v0.12:
The Finder .app launcher favoured python.org Python 3.14 before Python 3.13.
The known-working v0.11 launcher favoured 3.13. Python packages are
interpreter-specific. Consequently a working v0.11 audio device list can
appear empty/unavailable when v0.12 launches with a different Python.

Fix:
- Check available macOS Python installations and prefer the one with
  importable sounddevice AND a working CoreAudio device query.
- Default to Python 3.13 first to match known-working v0.11.
- Keep app usable without recording dependencies; report exact interpreter
  and failure through Record Input / Loopback > Audio Diagnostics.
- Add explicit Set Up Audio Support button: with user confirmation only,
  install sounddevice into that Python via pip --user, no sudo or shell.
- Clear stale device menus on refresh failure.
- Preserve all original five tabs, bank library, recording history,
  existing waveform editor, loopback capture and firmware/USB safety gates.

INSTALL WITHOUT TERMINAL
1. Download ZIP; double-click it in Finder.
2. Open FM1_BBoy_Companion_v121 and double-click B-Boy Companion.app.
3. Click Record Input / Loopback -> Refresh inputs.
4. If empty, click Audio Diagnostics. Only if it says sounddevice missing,
   choose Set Up Audio Support and explicitly confirm installation.
   Restart app and check again. Installing needs an internet connection.
5. macOS microphone permission will be prompted on first recording.
   Check System Settings > Privacy & Security > Microphone if denied.
6. If the interface is connected but input list still empty, verify it in
   Audio MIDI Setup and check cable/hub, then share Audio Diagnostics text.

No FM-1 firmware changes, USB storage writes, nor sample-transfer actions.
