FM-1 B-Boy Beta 8.8 / FM-1_779 — CORRECTED linked-resource measurement

IMPORTANT: The earlier Beta880_Linked_Resources.txt measured the OLD beta35
ELF, not the final beta43 ELF. Its 10368/2784 RAM numbers are NOT valid for
Beta 8.8. The FWSC/app-space/sample SHA numbers remain independently valid.

This helper is READ ONLY. It reads the final bboy_beta43.elf (not beta35),
checks the version/source/bank SHA256s, verifies bboy_beta43.bin is byte-exact
with the packaged firmware outside the verified 230400-byte sample bank, and
writes an independent corrected resource report. It never rebuilds or flashes.

From your existing project root, four Mac commands:

cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta880_Final_ELF_Resource_Audit_FIX.zip
python3 -m unittest discover -s tests -p 'test_beta880_resource_audit_fix.py' -v
python3 ./scripts/report-beta880-linked-resources.py

Send: hardware/ac791n/build/Beta880_Linked_Resources_CORRECTED.txt
Keep the known-good FM-1_778 installed pending final figures and review.
