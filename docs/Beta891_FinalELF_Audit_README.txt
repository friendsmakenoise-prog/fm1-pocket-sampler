B-BOY BETA 8.9.1 / FM-1_783 — FINAL LINKED-ELF RESOURCE AUDIT (READ ONLY)

Independently pinned to user Mac FWSC SHA256
7f1f8a5e2127cbbf7b1053b6b8c19345aa26d0bcf6cdad72451b5e5924d320b3.

The earlier independent FWSC structural audit validated package and protected
boot sections, preserved 230,400-byte A/B/C bank, unique SAVE/FX markers,
exact reversible main-source edit, and 17,268 FF tail bytes (884 beyond 16 KiB).

This second audit reconstructs the *actual final ELF* app from linked .text,
.ram_text, and .data; measures .bss + .data and fast RAM; and checks that
all packaging differences are *only* the exact 13-byte caption suppression,
two product identity replacements and authenticated sample bank.

Four commands after extracting to repo root:
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta891_FM783_FinalELF_Audit.zip
python3 -m unittest discover -s tests -p 'test_beta891_final_link_audit.py' -v
python3 ./scripts/report-beta891-linked-resources.py

Upload:
hardware/ac791n/build/Beta891_Linked_Resources_FINAL.txt

NO firmware rebuild, no device USB connection, no flash operations. Existing
FM-1_781 remains known physical recovery until FM-1_783 hardware checked.
Companion project sync still NOT approved: update version allowlist & protocol
compatibility separately.
