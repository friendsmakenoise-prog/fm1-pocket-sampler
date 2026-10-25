B-BOY COMPANION v0.14.3 — ARCHITECTURE-AWARE MIDI LAUNCH FIX

Reported Mac log:
  Python requested x86_64 but installed python-rtmidi extension is arm64.

Fixed: The signed macOS app may itself start under Rosetta. The launch code
now explicitly probes each installed Python interpreter twice when supported:
  /usr/bin/arch -arm64 ...
  /usr/bin/arch -x86_64 ...
It tests Tkinter, real MIDI IN+OUT ports and audio dependencies using the
requested architecture. The app is finally started using the SAME interpreter
and SAME architecture that passed the probe. ARM64 is preferred on Apple
Silicon when both architectures work; Intel-only Macs fall back to x86_64.

A full log appears at:
 ~/Library/Logs/B-Boy Companion/Companion.log

No changes to recorded audio, the project Sync protocol, .bboyproj format,
existing banks or FM-1 firmware. No Python/package reinstall needed.

Install: quit Companion, unzip, double-click Install B-Boy Companion.app,
then check MIDI ports in Projects / Sync. App installer retains older backup.

Installer Objective-C compilation still runs locally on your Mac; the
arm64/x86_64 launch behaviour cannot be validated without your hardware.
