B-BOY COMPANION v0.14.2 — MIDI PORT SELECTION HOTFIX

This update replaces ONLY the Mac native app startup/port autodetection and
version display. Project Sync protocol, .bboyproj files, A/B/C banks, audio
recording code and FM-1 firmware are unchanged.

The earlier v0.14.1 launcher preferred a candidate which imported the MIDI
libraries, without requiring any available device ports. It also omitted
common Homebrew/python.org 3.13 executable locations. As a result, Finder
could run a different Python from your working Terminal Python.

The new launcher checks the actual CoreMIDI ports for every runnable Python,
prioritises a visible FM-1/Felucca input AND output, and records candidates and
selected interpreter in:
  ~/Library/Logs/B-Boy Companion/Companion.log

Mic permission and signed native audio host remain in use. If no MIDI-capable
interpreter is found, the app still starts and logs the exact reasons.

Installation: unzip and double-click Install B-Boy Companion.app. The old app
is backed up as usual. If ports still fail, quit Companion, reopen from
~/Applications, press Refresh MIDI ports and send the last lines of the log.
