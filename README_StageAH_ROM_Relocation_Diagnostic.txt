STAGE AH — Read-only ROM relocation investigation (not a firmware fix)

Your Stage AH build reached Beta71 Stage D sample-bank packaging but STOPped:
  ROM A relocated more than 64 KiB; manual audit needed

The bank signature and full SHA256 check passed BEFORE the old +/-64 KiB
proximity check rejected it. That does not establish that the new positions
are safe for the final firmware or playback. This diagnostic measures them,
checks all three 76,800-byte source samples and their contiguity, and compares
ELF contents (if available) without loosening ANY inherited validator.

Four Mac commands:
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_StageAH_ROM_Relocation_Diagnostic.zip
python3 tests/stageAH/test_relocation_audit.py
bash scripts/run-stageAH-rom-relocation-audit-macos.sh

Please upload:
hardware/ac791n/build/StageAH_ROM_Relocation_Diagnostic_Bundle.zip

Do not flash Beta699 (historical temporary), FM792, or FM793 on the strength
of this diagnostic. Keep the hardware-tested FM-1_791 installed.
