B-BOY COMPANION v0.14.1 / PROJECT SYNC

Fixed macOS launcher preference: Python with both MIDI and audio; if none,
prefer MIDI-capable Python for Project Sync. The macOS native host is compiled
and locally code-signed during the install; it preserves the previous .app.

USB FM-1_751 accepts the original 7-section BBP1.
USB FM-1_752 accepts both 7-section legacy and 8-section BBP1 containing
synth/bass printed ARP notes, synth per-event MIDI pitches, and captured chords.
The 8-section project is rejected by Companion before trying to send it to 751.
No hardware flash writes, erases, sample changes, or synth engine changes.
FM-1_752 firmware candidate requires independent binary audit before flashing.
Use 'Install B-Boy Companion.app' from the ZIP.
