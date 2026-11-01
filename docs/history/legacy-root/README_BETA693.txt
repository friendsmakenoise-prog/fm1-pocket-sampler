B-BOY BETA 6.9.3 / FM-1_990
MANUAL SLICE LIVE FEEDBACK / GLO LINK / OCT SPLIT & MERGE
==========================================

REFERENCE
  FM-1_989 / Beta6.9.2: USER HARDWARE-CONFIRMED. Preserve its firmware,
  prepared three-song experiment bank, and recovery firmware FM-1_980.

PURPOSE
  Improve MAN slicing without changing the FM DSP, audio mix, sample
  preparation, 16 drum sounds, six-voice Synth, seventh Bass, Sequencer,
  ENV/LFO/EDIT controls, USB loader, or protected flash regions.
  Your custom A/B/C samples remain byte-identical to FM-1_989.

LIVE CAPTURE (SAMPLER > CHOP EDIT > PRESETS MAN)
  REC       Arm/disarm MAN recording. While armed:
  S01       Start master-audition playback. Creates the first active tail.
  S02...24  Sequential taps insert cut boundaries at the audio preview playhead;
            each hit immediately creates a new playable tail to MASTER END.
  REC       Stop; last slice is retained through MASTER END.

  While recording, the display shows SLICES, NEXT key number, and a
  moving yellow waveform playhead. Waveform redraws are throttled to
  ~7 Hz and reuse the previously calculated waveform peaks. Input and
  sample rendering retain priority; screen refresh is not audio-synced.

CHOP EDIT (ALL 8 / 16 / 24 / MAN modes; transport stopped, REC disarmed)
  Tap chop key    Select/audition an existing slice.
  OCT+            Split selected chop at its midpoint. Both halves inherit
                  the existing tune/level. Selected LEFT half stays active;
                  K1/K2 can refine the newly added dividing boundary.
  OCT-            Extend the SELECTED chop to the end of the next chop, and
                  delete that boundary. This doubles the duration when the
                  two chops have equal lengths. For the very last chop,
                  merge backward into its predecessor instead.
  GLO             Toggle LINK CHOPS throughout the Sampler, in all modes.
  FX              Remains unassigned to slice addition/removal; reserved for
                  a future sampler effects page.

  Any OCT+/OCT- structural edit of an 8/16/24 equal layout promotes it to
  custom MAN mode so later master-trim edits won't reset custom boundaries.
  Each operation is confirmed on RELEASE of a solo octave button. Holding
  both octave buttons together cancels the pending edit and retains the
  existing firmware recovery gesture. No action while recording or playing.

SAFETY / LIMITATIONS
  Maximum 24 slices, at least one retained. All boundaries kept contiguous
  where the existing manual chop map is contiguous. No allocations/writes.
  Split/merge are blocked while sequencer transport is running or REC armed.
  OCT- merges source AUDIO REGIONS, not a time-stretch/pitch change; it cannot
  extend beyond MASTER END or duplicate/loop extra audio.
  Splitting/merging RENUMBERS following chop keys. Existing sequencer events
  holding old chop numbers may now play different material; clear/re-record
  those events after editing, or slice BEFORE recording the sequence.
  This stage aims to reduce UI-induced input lag. Hardware responsiveness,
  click-free preview, and LCD refresh still need direct hardware testing.

INSTALL SOURCE PATCH
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_Beta693_GLO_Link_OCT_Split_Merge_REVISED_Source_Patch.zip -d .
  python3 -m unittest discover -s tests -p 'test_beta69*.py' -v
  bash ./scripts/build-hardware-beta693-macos.sh

OUTPUTS
  hardware/ac791n/build/FM1_BBoy_Hardware_Beta693.fwsc
  hardware/ac791n/build/Beta693_Build_Report.txt
  hardware/ac791n/build/Beta693_Preflight.txt

STOP -- do not flash until those exact three files have been independently
binary audited. Use FM-1_989 as the working baseline and FM-1_980 for rollback.

NOTE ON MUSIC COPYRIGHT
  Prepared sample-bank assets are for your private experiment only. Avoid
  publishing them or committing the audio bank to a public repository.
