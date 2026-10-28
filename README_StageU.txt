FM-1_788 / B-BOY STAGE U — TWO-COPY SECTOR JOURNAL, WRITE LOCKED.

This patch overlays the previously installed Stage T source in your Mac repo.
No vendor/stock firmware or device dumps are included.
Run the four commands in docs/FM1_StageU_FM788_Release_Notes.md.

Native journal host tests: 34 injected write/erase interruption points;
full 7616-byte payloads; corruption fallback; foreign sector refusal;
source builds with sanitizers and no heap. Repo-specific linker build must
be completed on your Mac using original pinned stock reference files.

All physical write callbacks are non-operational in review mode.
The proposed flash sectors are in manufacturer VM space and are NOT YET OWNED.
