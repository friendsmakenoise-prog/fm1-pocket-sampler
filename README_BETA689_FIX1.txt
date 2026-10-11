B-BOY Beta 6.8.9 FIX1 — Bass soft-attack C declaration-order correction
======================================================================

BASE: Install the original Beta 6.8.9 source ZIP first (as already done).
FIX1 replaces ONLY:
  hardware/ac791n/tools/beta689_bass_bank.py
  tests/test_beta689_bass_bank.py

ROOT CAUSE:
The generated FM audio renderer (bb_fm_render) appears earlier in the C
translation unit than the full implementation of bb689_bass_soft_attack.
Without an earlier declaration, the JieLi C compiler implicitly assumes an
external function and then rejects the later static-inline definition.

FIX:
Add one 'static inline int32_t bb689_bass_soft_attack(int32_t raw);'
forward declaration immediately before the generated bb_fm_render function.
The full definition remains in its original location before the Bass note
helper. No FM/Bass DSP algorithm, gain, presets, sequencer, LFO, user controls,
factory bank or protected firmware data is modified.

TESTING:
123/123 offline regression tests pass, including a C11 compile smoke test
that fails when the declaration is removed. A freestanding 32-bit i386 -Os
compile also passed with zero unresolved runtime references. The actual JieLi
pi32v2 compiler and hardware are ONLY available on your Mac/device and still
need testing.

MAC COMMANDS:
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta689_FIX1_Soft_Attack_Declaration_Source_Overlay.zip -d .
python3 -m unittest discover -s tests -p 'test_beta68*.py' -v
bash ./scripts/build-hardware-beta689-macos.sh

EXPECT firmware ID FM-1_986. Upload the firmware, build report and preflight
for independent audit BEFORE flashing. Keep verified previous firmware.
