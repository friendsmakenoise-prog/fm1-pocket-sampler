B-BOY COMPANION v0.12.3 — MAC x86_64/arm64 NumPy REPAIR
========================================================

Confirmed user error: Python 3.13 requires x86_64 NumPy but the user's
~/Library/Python/3.13 site has arm64 NumPy 2.5.4. A compiled-extension
architecture mismatch is the direct cause, not an Audient/EVO routing issue.

INSTALL: Unzip, double-click B-Boy Companion.app in FM1_BBoy_Companion_v123.
Go to Record Input / Loopback, choose Set Up Audio Support; allow downloads.
The repair installs architecture-matched NumPy, sounddevice, and cffi wheels
into Companion's private user folder (not the global Python or device), and
verifies the compiled NumPy extension and CoreAudio in a new isolated Python.
After Audio Support Verified, CLOSE and REOPEN Companion, Refresh inputs.
If no EVO 4 appears, use Copy Diagnostics and send the complete text.

No administrator privileges, no global NumPy modification, no FM-1 firmware
write or change. This remains a Finder-launched Python/Tk application with an
internet connection required for optional first-time audio setup, not a
self-contained signed universal macOS binary.
