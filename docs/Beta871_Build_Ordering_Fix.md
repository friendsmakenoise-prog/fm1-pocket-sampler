# Beta 8.7.1 / FM-1_775 build wrapper repair

- **Symptom:** `ValueError: STOP: 773 generated source fingerprint mismatch`, before clang.
- **Root cause:** the Beta 8.7 hash-locked source patch checks its mutable module `TARGET_SHA`; the outer Beta 8.7.1 wrapper had already overwritten that field with the 775 hash.
- **Repair:** use `beta871_stage_order.run_parent_transform()` to run the **original parent patch and shadow** against their original 773 hash, restoring the outer 775 target even on exception.
- **Audit properties:** the generated FM-1_775 C source digest stays `9cec28c19543e31ec95cf1c5c09ded638c982fa4f372df7d1f4e2cf944d21070`; the original FM-1_773 baseline C source digest remains `9143d7ccaa89d08168b1f497ecb52339ab6a1f1b43179afd1dd363088565c87c`. All 774 custom samples, compressor DSP equations, final version identity, ROM transplant routine, original memory guards and output naming are unchanged.
- **New regression:** `tests/test_beta871_build_chain.py` tests source lineage, exact failure reproduction, forward/reverse transformations, exception restoration and production wrapper integration. Existing 25 tests also run.
- **Warning:** The full JieLi linker and resultant firmware integrity have **not** been verified by these host tests. No hardware installation is authorised yet.
