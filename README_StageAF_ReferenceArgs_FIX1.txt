B-BOY STAGE AF / FM-1_792 — LAUNCHER REFERENCE ARGUMENT FIX 1

The original Stage AF build shell script resolved and verified all three
reference FWSC files, but never forwarded them to build_beta904_stageaf.py.
This fix forwards the required --stock, --reference998, --reference999 args,
matching the proven FM-1_791 launcher. It preserves the existing 16 KiB
minimum app free-space check and does not change source, audio, USB, NOR, OTA,
or firmware installation behavior.

The fix replaces only scripts/build-beta904-fm792-macos.sh.
Run the original Stage AF tests and rebuild. DO NOT FLASH the candidate.
