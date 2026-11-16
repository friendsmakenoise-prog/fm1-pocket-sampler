# Beta144 — Root-cause analysis: invalid drum BAR resize makes saved BBP1 un-restorable

**Evidence date:** 13 November 2026.
**Status:** READ-ONLY source and owner-uploaded project analysis.
**No firmware patch, no flash, no MIDI, no NOR writes.**
**Owner song bytes and desktop archive are NOT committed to GitHub.**

## Confirmed underlying data-level failure

A genuine owner-provided `.bboyproj` archive was examined locally,
without modifying the original. Its ZIP manifest SHA, canonical
8-section BBP1 header, 5,731-byte record length, CRC32, FX, ARP,
sample bounds, Bass length and sequencer lengths are valid.
The section 2 drum event payload contains 62 events across 16 pads.
The saved drum pattern declares **4 bars of 384 ticks each**, so all
valid event tick values must satisfy `tick < 1536`.

Two drum lanes (1-based pads 6 and 8) break the firmware's exact
`bb71d_validate_drum()` checks: each contains backward-jumping
timestamps and out-of-range timestamps. There are five events
at or after tick 1536. In all there are seven offending checks
(two chronological reversals plus five over-limit events).
The earliest Stage D failure is the 7th event on pad 6, which
goes from tick 1056 back to 864.

This is sufficient to make the **BB72 project COMMIT** reply
`Invalid project or incomplete transfer`. It also provides a
single plausible explanation for **FLASH LOAD FAILED** on the
same musical state after a physically acknowledged `FLASH SAVED`.
It does not establish that every path in the flash-read hardware
works or that the on-device flash contains this exact BBP1
record without a read-only journal examination.

## Concrete FM816 firmware code defect

Historical source under
`hardware/ac791n/reference/FM793_verified_source.c`,
retained in linked FM816 generated source:

- The drum sequencer uses `BB52_TICKS_BAR = 384`,
  `bb52_bars` (1..4), and `bb52_hits[p]` chronologically
  ordered per pad for both audio dispatch and validation.
- `bb52_insert` sorts its new events and constrains ticks
  by `tick %= bb52_period()`, preserving the invariant
  for ordinary insertions.
- **K1 BAR update** in the sequencer controls directly
  assigns `bb52_bars=(uint8_t)v` without filtering,
  normalising or re-sorting existing `bb52_hits[p]`.
  On 4→2 bars, formerly valid hits at tick 768..1535
  become outside the new 0..767 period.
- **DOUBLE** via `bb52_half_double` duplicates the full
  current list with `tick + oldperiod`, assumes all old
  ticks are in range and ordered, then changes bars 2→4.
  If the previous 2-bar list contained out-of-range ticks,
  this creates exactly the kind of backward-jumping groups
  and ticks >=1536 seen in the owner project.
- `bb71d_pack_drum` checks only total event count before
  encoding, **not** ordering or event bounds, so the
  snapshot can be successfully encoded and written with
  an otherwise valid BBP1 CRC and project manifest.
- `bbu_save` reports success after an authentic NOR
  envelope/readback/CRC/DONE check, but doesn't validate
  the *musical events*; therefore FLASH SAVED can appear
  even for an intrinsically unrestorable drum lane.
  `bb71d_validate_drum` only runs on actual project
  recall, which rejects the saved payload.

Thus the best explanation is a **state invariants + snapshot
validation gap**, not a generic CRC or MIDI transport error.
The exact sequence of controls used by the owner was not
observed, so K1 then DOUBLE is a strong source-based
mechanism, not a witnessed action history.

## Offline rescue, preserving the original

A completely new desktop **candidate** was generated, leaving
the original archive untouched. The candidate:
- Keeps the four-bar drum length.
- Stable-sorts the in-range notes on the affected pads.
- Removes exactly five hits that were physically outside
  the four-bar period.
- Preserves the remaining 57 hits, their velocities and
  all seven non-drum BBP1 sections **byte-identically**.
- Rebuilds BBP1 declared length and CRC32, manifest SHA-256,
  FX/desktop metadata and validates every known Stage D
  musical-state check offline.
- Remains NOT DEVICE VERIFIED. Sorting can expose
  formerly skipped/inaccessible duplicate hits. No
  audio transfer or onboard FLASH SAVE is authorised.

The real user project and recovered candidate live **only**
in the user's conversation/local download, never in this
repository.

## Needed firmware follow-up — separate controlled review

1. Fix every 4→1/2/3 bar-length control path:
   before committing new bar count, preserve a consistent
   timeline and drop (or explicitly wrap, after UX decision)
   only hits outside `new_bars*384`. Maintain sorted lists
   and undo metadata. Preserve all events inside the
   new period; do not silently remap musical notes.
2. Make DOUBLE fail-closed on any invalid pre-existing
   lane; never append copies on top of out-of-range events
   or exceed 128 hits/pad.
3. Add a **non-mutating pre-SAVE validation** of every
   pending BBP1 section using exactly the same bounds
   as `bb71_restore_snapshot`, not only a record CRC.
   Do not return FLASH SAVED unless the record is
   musically restorable.
4. On a rejected save, show a distinct useful status and
   preserve existing two-copy NOR journal, with no
   erase or commit attempted.
5. Add fixture-independent firmware host tests for
   K1 reducing 4→2 then DOUBLE 2→4; plus fresh
   recording and undo while changing bar lengths.
   Independently link/measure code/RAM reservations
   and keep release on a review-only branch.
6. Do not flash a new candidate merely because the owner
   recovered the beat to RAM; first preserve the former
   journal and confirm original FM816 rollback.

## Owner physical recovery confirmation and new bar-overlap requirement

The owner confirms that the independently repaired recovery candidate **restored correctly and loads again after switching the FM-1 off and on**. This is a verified positive device outcome for that candidate, not proof that the original invalid journal record itself was recovered. Keep the untouched original `.bboyproj` archived. Do not infer the original physical flash journal's exact contents from the recovery outcome alone.

**New fix-list item: allow audio to overlap bar boundaries.** The user wants sounds to continue across bar lines. Treat this separately from the corrupt drum-note timestamp defect: a musical trigger must remain at a valid sequencer tick inside the declared 1–4-bar pattern, but the resulting one-shot/sample voice can sustain past tick `bars*384-1` and through the loop wrap. The playback engine must not implicitly truncate or forcibly restart an active voice just because the sequencer wraps; a new legitimate trigger at the next bar may polyphonically overlap. Preserve intentional mute, choke, note-off, length/trim and voice-stealing semantics, not infinite playback. Verify Bass/sampler and drum voices where relevant; note the exact current behaviour still needs a targeted device A/B, so **not marked fixed**.

Regression cases: a long kick or clap fired on the final step of a bar must remain audible past the next downbeat; two adjacent-bar triggers must overlap when polyphony and choke policy permit; 4→2→4 BAR edits must never create out-of-range or unsorted trigger ticks; and saves/reloads after a power cycle must reproduce the same voices and note timing. Use no protected NOR sectors or changes to the project's BBP1 event timestamp format for sound tails alone.

## User-visible recovery guidance

Use the repaired **copy** with the existing Companion 1.3.4
Projects > Open desktop project > Send project to FM-1.
With FM816 stopped/idle and matching installed sound-bank,
the BB72 transfer is RAM-only. There is no on-device
NOR project SAVE, firmware flash or sound-bank transfer
in that operation.

If it works, **do not press FLASH SAVE** until the previous
onboard journal has been safely inspected. Report the
instrument's response; do not repeat uploads on an error.

This document records only structural debugging facts and
no user recording, sample bytes, MIDI notes or private
archive contents.
