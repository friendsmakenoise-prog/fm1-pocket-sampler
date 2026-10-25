# FM-1 B-Boy Beta 8.9.3 — Stage K storage namespace investigation

**Offline evidence only.** FM-1_783 and Companion v0.14.30 stay unchanged. This patch **never connects to an FM-1**, flashes firmware, enters recovery, or enables NOR writes. Its only output is a local plaintext evidence report.

## Why the Stage J address is no longer our first choice

- Stage J verified that the *archived* firmware image ends at physical `0x93000`, while its JLFS VM descriptor starts at physical `0x97000` after adding the filesystem-root offset `0x4000`. The intervening 16 KiB is **not automatically private storage**.
- Although an FM-1_750 diagnostic read returned all erased (`FF`) in that range, public FM-1 recovery documentation calls out **a stock settings sector at physical `0x93000`**. Different firmware and factory/reset paths may own it.
- Other FM-1 firmware projects implement persistent storage, but use their own loader, flash write gates, migration, and backup policies. MC-1 documents project banks in physical `0x99000..0xAAFFF`; the small trial range `0x99000..0x9D000` is *inside our stock VM reservation*, not free real estate. It is only a candidate for a fully backed-up, explicitly user-owned namespace in a future design. **Do not write there from Stage K.**

External read-only references (research, not manufacturer approval):

- https://github.com/Quixotic7/MvaveFM1Unbricker
- https://github.com/dspaudio/mc-1/blob/main/BUILDING.md
- https://github.com/dspaudio/mc-1
- https://github.com/kurogedelic/FM-1-transporter

## Running the Mac report

```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta893_FM783_Persistence_StageK_ReadOnly.zip
python3 -m unittest discover -s tests -p 'test_beta893_storage_namespace.py' -v
python3 ./scripts/report-beta893-storage-namespace.py
```

Upload `hardware/ac791n/build/Beta893_Storage_Namespace_Evidence.txt` only; the report doesn't contain musical data.

If you have **an existing, fully backed up** 1,048,576-byte flash dump on your Mac, optionally run:

```bash
python3 ./scripts/report-beta893-storage-namespace.py --full-flash '/absolute/path/to/preexisting-flash-dump.bin'
```

Or audit an existing Mac song without touching hardware:

```bash
python3 ./scripts/report-beta893-storage-namespace.py --project '/absolute/path/to/your/song.bboyproj'
```

You can supply both options in the same invocation. Do **not** create a full-flash dump as part of these commands; this tool cannot acquire one. Do **not** supply an extracted `.fwsc` instead of an actual 1 MiB backup.

## What the report can and cannot conclude

Verifies pinned stock V15 and FM-1_783 `.fwsc` containers, JLFS geometry, manufacturer OTA member SHA, FM-1_783 write/readback gates and the actual bounds of optional pre-existing data. Only hashes and sizes from optional backup are printed, not the bytes. **Neither an erased sector nor matching OTA bytes proves that the stock loader leaves a region intact.** The report cannot grant write access. Persistent saving remains blocked until a separate proven storage namespace and safe flash driver strategy exist, with verified backups and explicit migration/erase policy. Existing Mac project backup remains the only proven power-cycle persistence.
