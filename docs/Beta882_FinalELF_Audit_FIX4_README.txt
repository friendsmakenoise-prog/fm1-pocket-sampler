FM-1 B-BOY BETA 8.8.2 / FM-1_781 — FINAL ELF RESOURCE AUDIT FIX 4
===================================================================

THIS PATCH CONTAINS ONLY A READ-ONLY AUDIT SCRIPT AND REGRESSION TESTS.
It does NOT change firmware source, linked binary, packaged FWSC, reference
firmware, recovery data, sample bank or the device. Do not install FM-1_781
until the corrected final audit has passed and the binary is approved.
Keep installed FM-1_780 available as recovery.

Cause of previous STOP:
  "STOP: linked caption moved from pinned position"

The FWSC decodes correctly and has the expected zeroed 13-byte historical
caption at 0x81611. That error by itself DOES NOT prove relocation. The
previous checker used hardware/ac791n/build/bboy_beta43.bin as if it always
belonged to the final hardware/ac791n/build/bboy_beta43.elf. This cache can
be out-of-date or can have been overwritten by an inherited build stage.

Fix 4 reconstructs the raw, final linked application IN MEMORY from exactly
these sections of the final bboy_beta43.elf:
  - .text
  - .ram_text at the linker-provided _rt_load address
  - .data at the linker-provided _data_load address
  - same 4-byte FF image rounding as build_beta35.build_app()

The authoritative comparison is now between the final ELF-derived image and
the exact SHA-pinned 699956-byte FM-1_781 FWSC. All checks remain strict:
  - the original/new caption must be unique and be precisely at 0x81611;
    only the exact 13 verified caption bytes may be suppressed
  - the only allowed firmware identity replacements are FM-1_994->FM-1_781
    at the independently pinned 0x81024 and 0x81AC6 (prefixes verified)
  - the 230400-byte A/B/C ROM bank remains checksum-pinned at 0x484BB
  - EVERY OTHER linked application byte must be identical to the FWSC;
    any mismatch BEFORE or AFTER the sample bank causes STOP
  - the final ELF's _bss_end and fast-code symbols remain within the
    inherited 96KiB/24KiB bounds and close to the approved FM-1_780 values
  - FWSC/source SHA256s, identity count and reserve are enforced unchanged.

The existing bboy_beta43.bin cache is not deleted, replaced or trusted. Its
SHA256 and MATCH/STALE status relative to the final ELF are reported.
The script uses the already installed JieLi binutils via the same pinned
build_beta35.base.tc mechanism as the original builder. Only three temporary
section files are produced in the build folder, automatically removed.
There is no firmware rebuild or write, USB connection, or flash operation.

On your Mac (four commands):

cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta882_FinalELF_Resource_Audit_FIX4.zip
python3 -m unittest discover -s tests -p 'test_beta882_final_link_audit.py' -v
python3 ./scripts/report-beta882-linked-resources.py

Expected success output:
  hardware/ac791n/build/Beta882_Linked_Resources_FINAL.txt

If the checker stops again, keep FM-1_780 installed and send the full output.
It would mean the final ELF itself is not consistent with the audited FWSC,
not something the checker should waive. Do not manually patch any build file.

Offline validation:
 - no installed JieLi toolchain is present in this sandbox, so no real ELF
   inspection is claimed here
 - the checksum-pinned uploaded FM-1_781 FWSC was decoded; all its authorised
   caption/identity/sample locations were verified
 - a synthetically reconstructed pre-packaging image from the uploaded FWSC
   round-tripped exactly; mutations outside the authorised edits were rejected
 - pure Python tests for correct section order, address padding, and stop on
   bad ELF stub/overlap pass
