# Beta 8.9.3 Stage K — factory V15 identity-count correction (FIX1)

**READ-ONLY Mac evidence checker.** No FM-1 connection, firmware generation, USB, flash reads/erases/writes or changes to Companion.

## Root cause

The factory `hardware/ac791n/reference/FM-1.fwsc` is the independently SHA-pinned original V15 package (`FM-1_015`). Its FWSC outer striped marker correctly represents `FM-1_015`, but the decrypted factory `app.bin` contains **one** instance of `FM-1_015`. The shared Beta 7.1 parser was written for later B-Boy releases, which have **two** identity strings, and rejected the correct stock package with `baseline firmware identity changed`.

## Correction

Stage K has its own strict read-only FWSC/JLFS parser with **exactly one** stock `FM-1_015` app identity and **exactly two** custom `FM-1_783` app identities. The known 699,956-byte package format, 20 outer identity markers, SHA-pinned input files, encrypted FWSC header/table CRCs, file bounds and CRCs, JLFS directory/partition order and CRCs, physical VM geometry, app entrypoint, OTA comparison, read/write gates and blocked-write decision all remain enforced. Unknown versions and altered identity counts fail closed.

**A corrupted firmware still fails inspection; this is not a bypass for other failures.** Fix 1 does not allow any project to be written into flash.

## Mac commands (four lines)

```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta893_StageK_StockIdentity_FIX1.zip
python3 -m unittest discover -s tests -p 'test_beta893_storage_namespace.py' -v
python3 ./scripts/report-beta893-storage-namespace.py
```

Upload `hardware/ac791n/build/Beta893_Storage_Namespace_Evidence.txt`.

The optional existing `--project` and `--full-flash` flags from the original Stage K script are unchanged. **No new firmware installation is involved.**

## Checks performed for this ZIP

- All Stage K host tests pass; source profile also rejects bad counts and unknown identity.
- The corrected decoder successfully parses the audited FM-1_783 firmware copied from the Mac build and rejects an intentionally corrupted flash member.
- The genuine stock identity and single app-string occurrence were independently inspected in the repository V15 firmware. The actual stock package's end-to-end Mac parser check runs as an additional test on your machine; it is not available as a file in the offline build container.

**Persistent device writes remain blocked** until flash ownership and updater preservation are established.
