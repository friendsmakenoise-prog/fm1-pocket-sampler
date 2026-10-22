FM-1 B-Boy Beta 8.8 / FM-1_779 — linked resources, correct post-link check

The prior read-only audit stopped with:
  STOP: compiled app mismatch after sample bank

Cause: This was a FALSE-POSITIVE in the *audit script*. The production
pre-bank pipeline deliberately makes two validated post-link edits after the
ELF is converted to bboy_beta43.bin:
  1) build_beta67.py bb67_fix_legacy_poly_caption:
     exact 'POLY 2 NOTES\0' -> 'POLY 6 NOTES\0' (one byte)
  2) beta682_display_patch.py hide_fm_caption:
     exact 'POLY 6 NOTES\0' -> 13 zero bytes
The removed caption is after the A/B/C sample-bank region, so the audit's
un-normalised byte comparison was incorrectly expected to match.

The already-uploaded FWSC has a verified 13-byte zeroed display label just
following 'MONO 1 NOTE\0' at application offset 0x815EA. This is after the
authenticated sample bank ending at 0x80893 and exactly matches the historical
caption-suppression rule. The corresponding OLD text still needs verification
against the actual bboy_beta43.bin generated on the user's Mac.

The fix mirrors those two precisely bounded, pre-existing caption operations
on a memory-only copy of the RAW compiled image; then checks:
- the exact pinned FM-1_779 FWSC and source SHA256
- all compiled application bytes except the single authenticated sample bank
- final 16 KiB application reserve
- RAM and fast-code symbols from FINAL bboy_beta43.elf
- the same Beat Repeat and FX1 buffer source assertions

No arbitrary byte differences are accepted. If another difference exists,
STOP prints the precise first differing offset and bytes, rather than a vague
mismatch. This is NOT a firmware source patch and does NOT rebuild, flash,
transmit or change hardware. No sample-bank size change.

FOUR TERMINAL COMMANDS:

cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta880_Postlink_Resource_Audit_FIX2.zip
python3 -m unittest discover -s tests -p 'test_beta880_postlink_resource_audit.py' -v
python3 ./scripts/report-beta880-linked-resources.py

SEND: hardware/ac791n/build/Beta880_Linked_Resources_POSTLINK.txt

KEEP THE INSTALLED FM-1_778 UNTIL AN INDEPENDENT REVIEW OF THE NEW REPORT.
