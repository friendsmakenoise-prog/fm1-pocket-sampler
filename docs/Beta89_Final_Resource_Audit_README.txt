B-BOY BETA 8.9 FM-1_782 — READ-ONLY LINKED ELF AUDIT

Goal: Independently measure actual resource usage from the FINAL bboy_beta43.elf
and prove the authenticated packaged FWSC differs from that ELF only through
exactly authorised historical UI caption suppression, the two 8-byte product
identity replacements and byte-pinned 230400-byte A/B/C sample bank insertion.

This checker is uniquely pinned to the uploaded FM-1_782 review bundle:
FWSC SHA256 d390dab75fc98239d1d9bdff7160795f14089e8b3d727a0b2cbefea5361b7c6e

No device I/O. Do not flash without independent review of the resulting report.

Commands after extracting ZIP into repository root:
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta89_FinalELF_Resource_Audit.zip
python3 -m unittest discover -s tests -p 'test_beta89_final_link_audit.py' -v
python3 ./scripts/report-beta89-linked-resources.py

Upload hardware/ac791n/build/Beta89_Linked_Resources_FINAL.txt.
Existing FM-1_781 recovery baseline must be preserved. Companion firmware
allowlist currently blocks FM-1_782 USB project sync; DO NOT bypass before
separate firmware and Companion protocol compatibility audit.
