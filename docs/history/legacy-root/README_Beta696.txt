FM-1 B-Boy Beta 6.9.6 - OFFLINE SLOOP FLASH OWNERSHIP CROSS-REFERENCE

This is NOT a firmware update. The existing hardware-tested Beta 6.9.4 remains installed.

Purpose: cross-reference the pinned alternative SLOOP firmware's declared use
of NOR flash against the stock V15 reserved layout and the verified B-Boy OTA
write limitation. The SLOOP project is NOT M-VAVE's manufacturer SDK, and its
storage choices do not establish which sectors are free on your actual device.

Four Mac Terminal commands (run after placing ZIP in ~/Downloads):

cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta696_Offline_Storage_Ownership.zip -d .
python3 -m unittest discover -s tests -p 'test_beta696*.py' -v
bash ./scripts/analyse-beta696-storage-macos.sh

Send back:
 hardware/ac791n/build/Beta696_Upstream_Storage_Map.txt
 hardware/ac791n/build/Beta696_Source_Evidence.txt
 hardware/ac791n/build/Beta696_Preflight.txt

Safety: never opens a MIDI port, does not talk to FM-1, reads only local files
and pinned git commit, produces reports only. No flash reading/writing/erasing.
