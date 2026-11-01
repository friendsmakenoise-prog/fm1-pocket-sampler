STAGE BE — COMPANION 0.14.41 DIRECT INSTALLER FIX
=================================================
Cause: the original installer requires the *0.14.40* app at an exact location;
it stops even when an authentic 0.14.39 project-backup app is installed.
Firmware binary audit was independent and found no image blocker (23/23 PASS).

This patch allows *direct 0.14.39 -> 0.14.41*, or regular 0.14.40 -> 0.14.41.
It verifies prior installed sources by SHA-256, inserts the missing opt-in
verified RAM Restore UI when upgrading from 0.14.39, and installs the FM803/804
compatibility modules. Preserves originals; requires a NEW output app name.
There are NO device transmissions, firmware changes, sample writes, or data
migrations during installation.

COMMANDS (after downloading this ZIP into Downloads):
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_StageBE_Companion_v01441_DirectInstaller_FIX.zip
python3 scripts/install-companion-fm804-v1441-direct.py --check
python3 scripts/install-companion-fm804-v1441-direct.py --install

New app: ~/Applications/B-Boy Companion FM803-804 Project Lab.app
Expected source: ~/Applications/B-Boy Companion FM803 Project Backup.app
Or 0.14.40: ~/Applications/B-Boy Companion FM803 Verified Restore.app
If the output app exists, the installer intentionally refuses to overwrite it.

Important: the source ZIP does not flash firmware and FM804 has not been
physically tested. The accompanying audit reports a controlled trial candidate,
not confirmed boot or save/load. No real audio hot swapping exists yet.
