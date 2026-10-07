# v0.9.5-r4 — Hardware Beta 3.3: signed msfa gain-ramp fix

Hardware Beta 3.2 proved the release pop was not caused by LCD traffic: the pop remained with the normal-mode LCD completely static. Host-side reproduction then exposed a C-port signedness bug in the msfa operator kernel. `BB_MSFA_N` is an unsigned size constant, so the upstream expression `(gain2 - gain1 + N/2) >> LG_N` was promoted to unsigned whenever gain was falling. A normal negative release ramp therefore wrapped into a huge positive per-sample gain step.

Beta 3.3 centralises that calculation in `bb_msfa_gain_step()` with an explicit signed cast, adds a post-link anchor and a regression vector (`33554432 -> 2965820` must yield `-477947`), and uses defined 32-bit wrapping for oscillator phase accumulation. The msfa tables, INIT VOICE patch, recovery architecture and static-LCD isolation are otherwise unchanged.
