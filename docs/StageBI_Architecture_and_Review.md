# Stage BI — controlled NOR provisioning trial

## Known hardware baseline

FM-1_804 physically boots, plays the factory A/B/C sounds, and SAVE → power
cycle → hold SAVE restores a song. This update must preserve those behaviours.

Stage BF linked a source with zero embedded phrase samples. Stage BG tested
BBX2 transaction and readback offline. Stage BH cross-linked the HAL/service
but deliberately prohibited writes and produced no flashable image.

## What Stage BI changes

Only a new BBX2 0x03 USB service is included in the exact FM-1_793 source with
Stage AZ USB and Stage BE persistent-save modifications (the verified FM804
lineage). It does not include the Stage BF replacement playback router. It
keeps all original 230,400 bytes of factory phrase audio in the *temporary*
application as insurance against a missing or failed NOR provision.

The new service's NOR primitive accepts erase/program only in
`[0xA0000,0xD9000)` and read chunks of at most 256 bytes. The project journal
remains `[0x97000,0x9B000)`; the original BBX1 0x02 protocol stays unchanged.

A special one-time provisioning-only permission checks that every byte of the
selected 19-sector sound slot is `0xFF`, the unit is idle, the HOME page is
visible, and HOME+SELECT are held during the BEGIN command. The owner must
also invoke the separate Mac CLI with the exact `PROVISION A/B/C` option.
The received audio CRC is checked by flash readback before the on-flash
BBF1 header commit. After commit the CLI downloads all 76,800 bytes again.

The Stage BG `new_project` parameter is reused as an *empty NOR slot* gate
for this transitional provisioning flow; it does not assert that the musical
project is blank. There is no audition/musical swap operation in Stage BI.

## Deliberate limitations and unresolved physical risks

- NOR writes not physically verified before this candidate; host source tests
  and linker reports do not prove device operation.
- Source must link within the exact original 581,564-byte app file and leave
  at least 8 KiB FF reserve. This is a *temporary* margin reduction from the
  16 KiB gate used for the permanent one-copy application, with no changes to
  bootloader, JLFS partition geometry or cfg address.
- Sample region is inside the manufacturer-labelled VM descriptor. Use is
  limited to the historically blank Sloop user-sample addresses, and any
  non-FF bytes fail closed. Original project slots remain separate.
- A power failure during a one-copy upload can leave the selected NOR slot
  partially written. This stage refuses to retry or erase partial slots.
- We have not proved whether M-UPGRADE preserves NOR user slots. Do not flash
  the no-embedded-audio firmware until that question has been answered.
- Full `.bboybackup` made on the temporary firmware still represents the
  factory playback bank. The separate `.ulaw` NOR readback must be retained
  for uploaded sounds.
- A proposed identity FM-1_805 changes desktop allowlists. Separate 0.14.42
  installer clones authentic 0.14.41 app and retains all existing functionality;
  no old app is overwritten.

## First physical test

(1) Independent binary audit (compare `FWSC`, link and package reports).
(2) Recoverable controlled firmware installation and factory sound check.
(3) Confirm standalone SAVE and HOLD SAVE after a power cycle.
(4) Upload factory A or deliberately expendable custom A to *empty* NOR slot
    and compare byte-exact readback.
(5) Keep 805 installed until next explicit migration approval; DO NOT flash
    Stage BH or the Stage BF source-only candidate.
