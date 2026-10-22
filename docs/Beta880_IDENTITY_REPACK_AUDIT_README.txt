FM-1 B-BOY 8.8 / FM-1_779 — read-only final-ELF resource verifier (FIX 3)

Fix for Mac message:
 STOP: unexpected difference after allowed caption fixes: offset 0x81001,
       compiled 0x39, packaged 0x37

Cause verified in the uploaded actual FM-1_779 firmware and linked source:
 - the full final C source still carries the fixed product ID FM-1_994
 - the stock-compatible inherited FWSC packaging path explicitly substitutes
   the product identity with FM-1_779 at two exact, independently located
   string records (0x80FFC, 0x81A9E), in addition to the historical caption
   suppression and the full SHA-pinned A/B/C sample bank carry-forward.
 - 0x81001 is the first digit of BETA 4.3.2 FM-1_779, not DSP or instructions.

The checker now replays EXACTLY those two replacements on an in-memory copy
of the raw linked image before byte-comparing it with the FWSC. It keeps
SHA-256 pins for the entire packaged firmware, C source, and audio bank; it
rejects all other differences with byte offsets. No broad whitelist.

No firmware rebuilding or flashing. No Mac USB, serial, NOR or device writes.
No source modification. Reuse the existing successful FM-1_779 build.

Mac commands:
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta880_Identity_Repack_Audit_FIX3.zip
python3 -m unittest discover -s tests -p 'test_beta880_identity_repack_audit.py' -v
python3 ./scripts/report-beta880-linked-resources.py

Send: hardware/ac791n/build/Beta880_Linked_Resources_IDENTITY.txt
Keep hardware on FM-1_778 until checked.
