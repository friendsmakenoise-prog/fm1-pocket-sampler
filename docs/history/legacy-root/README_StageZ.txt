B-BOY COMPANION 0.14.34 — THE CRATE / BBX1 OFFLINE PROTOCOL FOUNDATION

This is a companion-only update: a new practical retro B-Boy home screen, safer
one-at-a-time A/B/C sample staging and checksum checked manifest, and the BBX1
sample transfer packet contract ready for next firmware integration.

IMPORTANT: FM-1_790 firmware DOES NOT support sample hot swapping over USB yet.
No device communication, firmware flashing, NOR writes, project changes or
sample transfer are performed by the new staging feature.

After downloading this ZIP to ~/Downloads:
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_StageZ_Crate_v01434_Protocol_Foundation.zip
bash scripts/run-stageZ-crate-tests-macos.sh
python3 scripts/install-companion-crate-v1434.py --install

New app (existing app preserved):
~/Applications/B-Boy Companion Crate FM790.app

If you installed 0.14.33 somewhere different, append
--source-app '/exact/path/to/B-Boy Companion FM790.app'
to check/install command, or move the app to the normal ~/Applications location.

Please test launching the new app, opening the 'THE CRATE' tab, preparing one
slot, exporting a staging manifest, and verifying your existing project-sync tab.
DO NOT attempt live asset transfer on FM-1_790.
