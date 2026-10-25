B-Boy Companion v0.14.7 — FM-1_756 Project Sync compatibility

A narrow allowlist update on working v0.14.6. Adds FM-1_756 to identity
checks and 8-section BBP1 project upload acceptance. Earlier IDs 751–755
remain supported as before. No hardware flashing, flash erase/write or
change to USB Project Sync framing, checksums or sample-bank matching.

Unchanged: native Mac host logic (except display/log version), installation
behaviour, microphone entitlements, Python audio recording/selection, WAV
editor, bank creation, saved project payloads, MIDI/audio source configuration.

FM-1_756 Beta 7.4.1 changes DUCK UI selection only; these new FX UI values
are NOT yet persisted in BBP1 and NO audible FX is implemented.

After installing, test USB identity with FM-1_755 while still installed,
then after FM-1_756 is approved/flashed test disposable project read/write.
Prior app is backed up by the installer. Physical compatibility is not
verified until tested on the user's Mac and FM-1.
