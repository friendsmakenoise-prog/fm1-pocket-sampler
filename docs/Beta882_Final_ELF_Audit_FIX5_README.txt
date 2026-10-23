FM-1 B-BOY BETA 8.8.2 (FM-1_781) — FINAL-ELF CAPTION BOUNDARY CORRECTION

Fixes a specific false STOP in the READ-ONLY final resource checker:

  STOP: final ELF caption location inconsistent with audited FWSC:
  linked 0x81612, packaged 0x81611

Root cause (confirmed by independently decoding actual Beta882 review FWSC):
  0x81606..0x81611: "MONO 1 NOTE\0" (its final byte is 0x81611)
  0x81612..0x8161E: "POLY 6 NOTES\0" in ELF, suppressed to
                    thirteen 0x00 bytes in the signed FWSC
  0x8161F onward:   "CLEAR TRACK\0" remains unchanged.

Earlier FIX4 mistakenly treated the terminator at 0x81611 as the start of
the 13-byte hidden caption. Nothing moved in the firmware's linked layout.

This package changes only the resource checker and its regression tests.
The correction pins the exact 0x81612 offset and independently verifies
BOTH neighbouring labels in raw linked ELF and signed FWSC. Complete
byte-for-byte validation outside the authorised sample bank, two exact
identity strings and this 13-byte caption remains mandatory. No widening
of any binary-difference allowlist.

No firmware code, sample banks, bootloader, USB commands, linked output,
physical flash or resource safety thresholds are changed by this package.

FOUR MAC TERMINAL COMMANDS
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta882_FinalELF_Audit_CAPTION_FIX5.zip
python3 -m unittest discover -s tests -p 'test_beta882_final_link_audit.py' -v
python3 ./scripts/report-beta882-linked-resources.py

If PASS, upload:
 hardware/ac791n/build/Beta882_Linked_Resources_VERIFIED.txt

Do not install FM-1_781 based solely on this checker change. Verify the
final linked resource report first. Keep FM-1_780 installed and as recovery.

This is a new report filename to avoid confusion with earlier attempts.
