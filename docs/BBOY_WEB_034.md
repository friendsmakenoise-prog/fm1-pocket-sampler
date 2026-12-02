# Web 0.3.4 — local audio drag-and-drop

Both waveform editors accept a single local file via drop or original file picker, same decode path and limits (drum editor now also caps decoded audio at 120s/6M frames). No URL fetches, no import while busy/recovery locked, document prevents accidental file-drop navigation. No device or archive protocol changes. Browser recording is a separate roadmap item, not implemented. Host tests cover file-drop routing and lock, real browser acceptance pending.
