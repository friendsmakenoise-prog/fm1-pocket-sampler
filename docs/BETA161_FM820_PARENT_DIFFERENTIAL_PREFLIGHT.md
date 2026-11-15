# Beta161 — FM820 pre-flash parent differential (read-only only)

## The real checkpoint

As of 15 November 2026, the owner reports the COMPLETE FM820
Companion 1.3.10 installed without issue. The hardware remains on
working FM819; the exact B159 FM820 firmware has NOT been flashed.

This branch is based on B160 complete Companion commit
ae17672a0a69a1503d86c58cf6fdeccf9380326a. It adds one final
byte-level **read-only** check before the owner is invited to make a
separate, explicit decision about an actual FM820 physical trial.
It does not modify the app, copy firmware, invoke the manufacturer
updater, access any device, or authorise a flash.

## Files

- scripts/beta161_fm820_parent_differential_preflight.py
- tests/beta124/test_beta161_fm820_parent_differential_preflight.py

## Exact trusted inputs (already in installed Companions)

- Full ~/Applications/B-Boy Companion Beta 1.3.9 FM819 Complete.app
  with the verified FM819 FWSC (SHA
  cbf4b11587cdd7b1f0f5fec336cc38b71ffc33f9dadb2d99447dcc31cc68dec3).
- Separate installed 1.3.10 FM820 Complete.app, bundled exact B159
  FM820 candidate (SHA
  3ace31c3409134b10bfe6e89f8247ee74a69f808bca7922dbebeeec03cf43bb5).
- Both original FM819 asset in 1.3.9 and the retained FM819 asset
  in 1.3.10 MUST be byte-identical.

Checks run the B160 complete runtime verification and compare
both full FWSC packages:
- Product identities FM-1_819 and FM-1_820, both AC791N
- Full UFW member/header/flash/OTA/tail CRCs through existing
  Stage AZ parser; all seven other UFW members byte-identical
- Existing full Companion nonpatched module/source compatibility,
  FM820 live write identity and legacy FM816-819 archive support
- Original 16-pad BBD1 bank SHA unchanged
- Boot head, configuration, VM, other flash and project memory untouched
- Only new native application and expected two JLFS app+area CRC
  fields differ; no other plaintext flash differences allowed
- New FM820 native application exactly 346,016 bytes (+16 bytes),
  original FF gap 5,952 bytes; at least 4 KiB reserved
- Independently **reconstruct every byte of the new FM820 FWSC**
  from the old FM819 FWSC and its reviewed replacement native program,
  recomputing the two header CRC pairs and outer UFW CRCs; demand exact
  equality to the app-owned B159 candidate
- No device, USB, MIDI, NOR, OTA or firmware-writing actions

The 14 new synthetic negative/control tests deliberately reject
unexpected mutations to boot bytes, BBD1 drum bank, VM/config tail,
JLFS metadata, identity markers and code-to-bank FF padding.
They DO NOT replace the real Mac check of installed firmware images.

## Owner's next Mac command

First inspect local state, do not discard user files or the ignored
build directory:

~~~bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git fetch origin
git switch --track origin/feature/fm820-b161-parent-differential-manual-preflight

python3 -m unittest discover -s tests/beta124 \
  -p 'test_beta161_fm820_parent_differential_preflight.py' -q && \
python3 scripts/beta161_fm820_parent_differential_preflight.py --check
~~~

If branch exists locally, switch to it then git pull --ff-only. If a
file is missing or any source hash mismatches, STOP and investigate.
Do not stage an alternate firmware or override a guard.

## After PASS

The next *separate* action is the owner's decision whether to
physically install exactly the SHA-pinned FM820 image with the original
manufacturer M-UPGRADE procedure, retaining known-good FM819 firmware,
complete 1.3.9 Companion and verified project/sound backups.

Before deciding, confirm a recent restorable backup, stable USB
connection, no active playback/recording, supported updater workflow,
and the existing M-UPGRADE recovery files/tools. An update can still
fail to boot despite all host preflights. The owner must explicitly
authorise that specific installation; the B161 --check is not consent.

Post-install hardware acceptance (if separately approved): boot and
version FM-1_820, Mixer→Delay→Crush→Mixer, Drum→Delay→Crush→Drum,
Sequencer FX Quantize shortcut and Tools/REC dim condition,
steady 6µs LED glow with no flicker, visible BAR/STEP, audio, sample
playback, project SAVE/LOAD after full power cycle, read-only Companion
1.3.10 identity. Then guarded backed-up disposable swap only if all
non-writing checks pass.

**Status:** no hardware update or candidate flash has been performed.
