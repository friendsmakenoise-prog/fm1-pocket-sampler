# B-BOY pad identity vs sound name — November 2026

**Product decision:** A pad is a numbered slot, **not a fixed drum type**.
The player is free to load any sample on any physical pad: multiple kicks,
snares, hats, melodic hits or one-shots are all valid. Never treat "KICK",
"SNARE", "K SUB", "CHH", etc. as pad restrictions.

## Stable technical identity

- Physical pad numbers **01–16** are the persistent user-facing keys.
- Firmware retains the existing physical key → internal voice map,
  sequencer lane, pattern note and playback rate / current pad capacity.
- A display name is **ordinary mutable metadata**, not a lookup key.
  Two or all 16 pads may have identical names.
- USB logical transport v1 namespace `0x06` must route by
  **physical_key**, never the label or internal voice offset. A logical
  read adapter proves this using two pads named `SNARE` at once.

## Companion behaviour (source implemented for NEXT full app build)

- Pad selector shows generic **01 PAD 01, 02 PAD 02 ... 16 PAD 16**
  until actual names from a loaded kit are available.
- Once a user chooses a WAV, the editable **Sound name** field defaults
  to the WAV filename without `.wav`. User can type any appropriate
  label (including a name already used on another pad).
- Legacy FM816 BBD1 labels are printable ASCII, at most **16 characters**.
  Filename Unicode is folded to ASCII when possible, excessive length
  truncated, otherwise a safe `SAMPLE` fallback is used. This is a
  *device label* limit, not a limit on what sound content may be loaded.
- The source path/filename still appears in the companion WAV selector.
  The physical device cannot reconstruct full original filenames from
  the 16-character label when reading old FM816 banks, so don't claim
  that original long filenames are recoverable from hardware.
- Existing WAV import, sector limits and FM816 HOME+SELECT confirmed
  transfer remain the same. Filename-derived label is written *with*
  the selected pad's **audio change**. Metadata-only label edits to
  already-flashed FM816 samples are **not** supported through the
  single-pad CRC-neutral writer; no unsafe firmware header-only rewrite.

### Implementation

- `companion/bboy_beta124_drum_bank.py`:
  `filename_pad_label`, `pad_display_label`, `pad_menu_labels`,
  `Kit.replace_wav(name=...)` with stable physical key routing.
- `companion/bboy_beta127_workflow.py`: accepts an optional selected
  sound label while retaining original current-bank validation.
- `companion/bboy_beta127_drum_ui.py`: generic pad selector and
  editable Sound name field, automatically seeded from WAV name.
- `hardware/ac791n/project/beta133_logical_sound_abi_v1.h`:
  PAD_INFO contains optional truncated display label, but all
  operations identify pad by number; duplicate names explicitly valid.
- `hardware/ac791n/project/beta133_logical_sound_read_adapter.c`:
  new **pure read-only** C adapter reads label + audio for the specified
  physical key from a validated BBD1/BN25 bank, without writing NOR.
- `tests/beta124/test_beta133_pad_labels.py`:
  filename Unicode/long-name handling, 3 snares+2 hats with no pad
  remapping, repeated name integrity and generic selector.
- `tests/beta124/test_beta133_logical_pad_abi.py`:
  compiles native C and proves two independently numbered pads both
  labelled SNARE, while logical reads return each pad's different
  sample bytes and write-phase opcodes are REJECTED.

**Status:** Host/source changes committed; do not suggest the current
installed 1.3.2 app or FM816 firmware has changed. The next full
Companion package must explicitly include the updated menu/editor
modules and independently check all existing write clients remain
byte-for-byte intact. The future v1 logical sound firmware service is
still READ-ONLY/not physically installed, and an eventual staged,
recovery-tested physical writer requires separate work.
