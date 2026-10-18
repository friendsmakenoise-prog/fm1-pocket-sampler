# Beta 7.6.2 — FM-1_761 Navigation Voice Guard (source review only)

## Why

FM-1_760's `bb430_silence_input_edges()` unconditionally calls
`bb47_poly_all_off(notes)` on HOME, quick FX and SEQ page changes, even when
the sequencer is playing. It leaves `bb48_seq_mask` active, so the next
`bb48_drive(0u)` re-creates a sequenced voice and sounds an extra synth attack.

## Single guarded change

While transport is **running**, `bb430_silence_input_edges()` calls
`bb48_drive(0u)` to remove physical/live key ownership while preserving
sequenced FM note gates and active oscillator envelopes. While stopped,
the known-good `bb47_poly_all_off(notes)` behaviour is retained. The FM
sequencer's STOP and note-off handlers are unchanged.

This is a source-level fix for the *software voice restart mechanism*. If
buttons also fire notes with transport stopped or with FM tracks muted,
investigate button/key matrix ghosting separately; this change does not
modify hardware scan/debounce.

No changes to audio DSP, DSP buffers, LFO, FX settings, project sync, persistent
flash, boot/recovery, samples or ARPs.

## Hardware checks after independent binary approval

1. Run sustained FM notes in SEQ, press HOME repeatedly. No fresh note attack.
2. While SEQ plays, use FX on the SYNTH page. FX page transitions must not restart a note.
3. STOP transport: voice releases as before; no stuck notes.
4. With transport stopped, change HOME/FX and press the keybed: no ghost notes.
5. Check FM/Bass ARP, drum STEP and project sync sanity.

**DO NOT FLASH** until review of actual Mac-compiled firmware. Companion
v0.14.11 needs FM-1_761 version support before Project Sync testing.
