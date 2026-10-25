B-Boy Companion v0.14.6 — FM-1_755 Project Sync compatibility

Adds FM-1_755 to the explicit USB Project Sync allowlist, including the
8-section BBP1 musical state sent by 7.2.1+ firmware. Continues supporting:
- FM-1_751 legacy 7-section project
- FM-1_752, FM-1_753, FM-1_754 and FM-1_755 7/8-section projects

Project-transfer protocol, checksum verification, bank matching, size caps,
USB handling, microphone/audio capture, sample preparation, native MIDI launcher
and all existing bank/project files are unchanged.

This app does NOT flash firmware or grant persistent flash writes. To transfer,
the instrument must have the matching sample bank and a valid RAM snapshot.

The native Objective-C launcher has only a version string update in its logging.
The macOS bundle identifier (and its microphone permission association) stays
unchanged. The installer backs up an installed prior app before replacement.

Mac-specific native compilation, codesigning, MIDI-port discovery and physical
hardware transfer must be confirmed on the user's Mac before declaring success.
