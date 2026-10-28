FM-1 B-Boy Stage AI — OFFLINE ONLY / READ-ONLY OWNERSHIP GATE

This source ZIP contains NO firmware, flashing tools, patch to device firmware,
or device communication. It does NOT prove any writable sector is owned.

1. Copy this source ZIP and the original Beta905_FM793_Audio_Route_Review_Bundle.zip
   into your Mac Downloads folder.
2. From ~/Documents/GitHub/fm1-pocket-sampler, unzip this source ZIP.
3. Run the Python audit and host-only crash simulation.

Suggested four Mac commands:
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_StageAI_StorageSafety_SOURCE.zip
python3 scripts/stageai_storage_gate.py audit --bundle ~/Downloads/Beta905_FM793_Audio_Route_Review_Bundle.zip --out hardware/ac791n/build/StageAI_Storage_Safety_Report.txt
python3 scripts/stageai_storage_gate.py selftest --out hardware/ac791n/build/StageAI_Failure_Injection_Report.txt

The audit intentionally returns a HOLD storage verdict due to OEM VM collision.
Passing host tests do NOT imply permissions to write sectors or flash firmware.
