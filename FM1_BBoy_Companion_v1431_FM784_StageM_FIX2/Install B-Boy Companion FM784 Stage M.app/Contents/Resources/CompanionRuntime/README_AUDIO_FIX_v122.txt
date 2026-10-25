B-BOY COMPANION v0.12.2 — REPAIRED AUDIO BACKEND
================================================

Root issue in v0.12.1:
A successful `pip install --user sounddevice` exit status was shown as
"installed" even if the actual Finder-launched Python could not import
or load the audio backend. Nested ImportErrors were incorrectly reported
as sounddevice missing. A Python installation may also disable user-site.

What changes:
- Use an explicit per-user, per-Python, per-architecture audio package folder:
  ~/Library/Application Support/B-Boy Companion/Audio Support/pythonX.Y-arch/site-packages
- Set Up Audio Support installs sounddevice and cffi via pip --target;
  no administrator privileges, system changes or bundle modifications.
- Verify actual import AND CoreAudio enumeration before reporting success.
- Identify missing nested native dependencies and show the original error.
- Finder launcher probes the exact same dependency path as the running app.
- Preserve loopback capture, waveform, A/B/C banks, bank library, read-only USB.

TO TEST ON MAC:
1. Unzip this update to Downloads, open FM1_BBoy_Companion_v122 folder.
2. Double-click B-Boy Companion.app (the new separate version).
3. Record Input / Loopback > Set Up Audio Support; approve and let it finish.
4. It must display 'Audio Support Verified', NOT merely 'installed'.
5. Click Refresh inputs. Audient EVO 4 should appear if macOS sees it.
6. If no inputs appear, click Copy Diagnostics and paste the text into ChatGPT.
   This version reveals the original import/load/PortAudio error.
7. If no CoreAudio devices appear despite a healthy backend, check Apple
   Audio MIDI Setup / USB connection and microphone permission.

This app still uses Python.org Python for Tk; it does NOT claim to be fully
self-contained or Apple-signed. No FM-1 firmware update required.
