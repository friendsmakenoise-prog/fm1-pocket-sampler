# FM-1_790 Stage W — explicit flash recall and linker artefacts

This amendment fixes the Stage V HOME hold-SAVE bug: it previously skipped flash whenever a valid RAM snapshot was present. In FM-1_790, hold SAVE explicitly attempts the latest validated flash project. A successful recall reports `FLASH LOADED`; missing, unreadable, incompatible, or invalid flash data reports `LOAD FAILED` rather than silently recalling RAM. Tap SAVE remains the separately guarded save path.

The sole project buffer (`bb71_record`) is reused. It is invalidated before a flash read, and BBP2 is reconstructed into that buffer using the existing Stage D scratch arrays. The full musical state is applied only after Stage D validates the reconstructed BBP1. Consequently a failed recall does not affect the current sequencer, synth, bass, samples or FX that are playing, but **it may invalidate the temporary RAM snapshot** that was in the buffer. Companion backups remain important.

The original Stage V flash backend stays unchanged. The FM-1_790 outer build wraps the full tested FM-1_789 toolchain and adds the final ELF and compiled app BIN to the ZIP. The linked `.ram_text` table is independently checked for the two project NOR routines. The OTA updater's write restrictions and the four-sector project-only bound are unchanged.

The separate Companion 0.14.33 install patch is pinned to the v0.14.32 Lean50 app; it recognises FM-1_790 and FM-1_785, retains FX project validation and rejects any of the 78 removed preset IDs. It never edits the original .app in place.

**Not an install authorisation.** The four sectors are inside the manufacturer's VM partition. Proven blank in the saved flash image does not imply collision freedom with vendor VM, future updates, or recovery software. Flash write timing and retention on real hardware have not been proven.
