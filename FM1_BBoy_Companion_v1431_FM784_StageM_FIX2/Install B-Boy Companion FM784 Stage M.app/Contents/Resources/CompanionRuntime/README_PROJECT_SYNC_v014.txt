B-Boy Companion v0.14.0 / USB RAM Project Sync

Beta 7.2 firmware FM-1_751 must pass independent binary audit before flashing.
The Project Sync UI works ONLY after FM-1_751 has been explicitly installed and
its USB protocol verified on real hardware. Stage G FM-1_750 cannot transfer
project files; it remains a known hardware-tested recovery baseline.

To save: stop playback and recording, release all FM-1 keys, HOME and tap REC to
snapshot the song in Stage D RAM. In Companion > Projects / Sync, choose the FM-1
MIDI endpoints and Save FM-1 song to Mac. No device flash writes.

To load: Open desktop project, then Send project to FM-1. A confirmation warns
that your current unsaved RAM snapshot is replaced. Record CRC32, bank SHA-256,
7-section Stage D validation and transfer sequencing must all succeed before
musical state is recalled. The Mac app never sends an update/flash command.

.bboyproj is a portable ZIP containing song.bbp1, manifest.json and, when the
currently prepared bank exactly matches, a copy of A/B/C .ulaw files and its
manifest. Future FX settings belong in the extensible desktop manifest; they
are not yet applied on FM-1. Recording/stereo WAV rendering is NOT implemented.

If power is lost during a project upload, the device has NO saved hardware
project. The Mac .bboyproj remains intact. Keep a copy of any important song.
