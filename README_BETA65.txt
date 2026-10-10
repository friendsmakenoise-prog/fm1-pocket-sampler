# FM-1 B-Boy Edition — Beta 6.5 FIX1: Musical Bassline + Sustain Diagnostic

Firmware candidate: **FM-1_975**. This ZIP contains SOURCE ONLY.

## FIX1 — identity source validation

The original 6.5 builder mistakenly required exactly two occurrences of
`FM-1_975` in the **generated C source**. The layered generated source can
contain additional nonlinked textual occurrences. FIX1 compares source
identity occurrences one-for-one with the inherited 6.4.3 source instead,
and still stops on missing/stale identities. The separate **linked app**
validation continues to require exactly two real `FM-1_975` records.
The bass DSP, presets and note routing are unchanged in FIX1.

Do not flash anything until the Mac has built the firmware and an independent
binary audit of the resulting .fwsc confirms boot/CRC/flash integrity.

## Why this build exists

Hardware Beta 6.4.3 proved K and ON increment, and original PK was around
151 for 808 SUB, ~270 for ACID BITE and ~512 for TEST C4. Gain x1/x2/x4/x8
increased the tiny attack but did not produce an obvious sustained musical
note. PK is accumulated since note start, and does not show sustain.

Goal: **melodic monophonic bassline synthesiser**, rather than sub-kick bank.
Sustain is still not verified on physical hardware — do not assume fixed.

## Musical changes

- Six 6-operator FM presets:
  ROUND (smooth fundamental), BOOM BAP (punch with a held note),
  RUBBER (FM motion), REESE (detuned body), ACID BITE (more modulated edge),
  DX SLAP (short bright edge over a sustained fundamental).
- Presets use strong carrier operator 6 with a high held envelope level,
  release level zero; FM presets route op 1 into op 2 for color.
- Keyboard is now C2 to D4 (MIDI 36..62): a musical bassline range.
- K4 bass output gain x1 / x2 / x4 / x8 remains, but defaults to x2
  for headroom with the stronger patch programming. Bass channel volume and
  mixer mute remain separate. Use conservative monitoring volume.

## Hardware diagnostics

Bass page retains K (physical key), ON (number of retriggers), and PK
(raw **highest** sample since last note-on, measured before Bass level/gain).
Two extra values appear:

- HELD: whether a physical bass key is currently being held.
- SUS: maximum **raw pre-gain** bass signal in the most recent ~350 ms window.
  SUS should remain above zero as long as an audible bass note actually
  sustains. For a transient-only sound, SUS should fall toward 000 despite
  PK remaining positive. It can remain briefly nonzero during release tails.

Both SUS and PK are coarse 0..999 diagnostics, not dBFS meters.

## Install source / build on macOS

```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta65_FIX1_Musical_Bassline_Source_Patch.zip -d .
python3 -m unittest discover -s tests -p 'test_beta65*.py' -v
bash ./scripts/build-hardware-beta65-macos.sh
```

Upload all three resulting files **before flashing**:
`hardware/ac791n/build/FM1_BBoy_Hardware_Beta65.fwsc`,
`hardware/ac791n/build/Beta65_Build_Report.txt`,
`hardware/ac791n/build/Beta65_Preflight.txt`.

## Suggested first physical test after independent audit

1. Reduce headphones/speaker volume, mute FM/drums. Open BASS, use ROUND.
   Set K4 to X1 initially, K1 level around 75; check Bass mixer unmuted.
2. Press/hold key around the middle for 3 seconds. Does HELD say YES?
   Does SUS stay nonzero after the first second, not only PK?
3. Release key. Does HELD change to NO, SUS decay, and sound stop?
4. Compare ROUND, BOOM BAP, RUBBER, REESE, ACID BITE, DX SLAP for an
   audible *pitched, playable* bassline and distinct character.
5. Increase to X2/X4 only if required. Check with a drum groove and six FM
   notes for any clipping, click, CPU overload or timing instability.

Limits: true legato/glide, preset persistence, filters, and LED flickering are
not addressed here. Existing Beta 6.3.1 is a verified fallback; Beta 6.4.3
is the current gain-pilot baseline. This Beta 6.5 candidate has not been
cross-compiled, independently binary-audited or physically tested yet.
