FM-1 B-BOY BETA 8.8.2 — FINAL LINKED RESOURCE CHECKER

Read-only check for the exact hardware-compiled FM-1_781, using the final
bboy_beta43.elf (NOT the historical beta35 ELF), generated source, raw
bboy_beta43.bin and signed/packed FM-1_781 FWSC. Fails closed if any of
these files is missing or doesn't match the expected firmware/code/sample bank.

From the Mac repo root, four Terminal commands:

cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta882_FinalELF_Resource_Audit.zip
python3 -m unittest discover -s tests -p 'test_beta882_final_link_audit.py' -v
python3 ./scripts/report-beta882-linked-resources.py

Upload hardware/ac791n/build/Beta882_Linked_Resources_FINAL.txt.

Separate byte-for-byte comparisons reproduce ONLY three known packager changes:
1. the exact historical POLY caption suppression (13 bytes),
2. the two 8-byte FM-1_994 -> FM-1_781 product identities, and
3. the pinned 230400-byte A/B/C ROM sample bank.
Unexpected differences elsewhere are rejected. FM-1_780 remains installed
pending a successful final read-only resource check and independent audit.
This tool neither compiles firmware nor connects to the physical FM-1.
