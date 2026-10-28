FM-1 B-BOY — STAGE AK / OEM FLASH OWNERSHIP EVIDENCE INVENTORY

This is a RESEARCH/REVIEW ZIP only, not firmware and not installation approval.

The Python script:
- verifies the exact pinned FM-1_793 firmware member in the original Beta905 review ZIP;
- checks 4KiB geometry and known sample/VM collision rules;
- inventories relevant local SDK/source lines, with filenames and line numbers;
- writes one text report under hardware/ac791n/build.

It NEVER contacts the FM-1, invokes USB/MIDI, flashes, programs, erases, runs SDK tools,
executes repository code, modifies firmware/source, or claims unknown sectors are free.
Matching lines are leads, not proof of physical ownership or updater preservation.

Unzip from Mac Downloads in the fm1-pocket-sampler repo and run:
  python3 scripts/stageak_ownership_evidence.py --repo . --bundle ~/Downloads/Beta905_FM793_Audio_Route_Review_Bundle.zip --out hardware/ac791n/build/StageAK_Ownership_Evidence_Report.txt

Upload that report for follow-up review. HOLD remains until ownership and updater
preservation are independently demonstrated. Do NOT flash FM-1_793.
