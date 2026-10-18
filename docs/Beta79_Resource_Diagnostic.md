# Beta 7.9 — resource diagnostic

Beta79's inherited original resource gate was triggered on the Mac build. FM-1_763 retains just 296 bytes above the pre-existing 16384-byte app reserve. The failed resource gate could be app reserve, RAM data+BSS, or fast code; the old builder does not print precise figures on failure.

This ZIP **only adds** a standalone build diagnostic and unit tests. It does not overwrite any source, existing builder, compiler flags, memory budget, ELF/postlinker, firmware or previous ZIP.

The diagnostic re-runs the **unaltered** existing `build_beta79_comp_duck.py` through Python and captures the final measured `free`, `ram_data_bss` and `ram_text` values from the original failed guard's stack frame. Original stop condition is preserved. It writes `hardware/ac791n/build/Beta79_Resource_Diagnostic.txt` and exits with failure when the guard fails.

Share that TXT and/or the last 15 lines of console output. Do not flash any FM-1_764 candidate. Remain on hardware-tested FM-1_763.

Required pre-existing Beta79 VCA patch must be installed before the diagnostic.
