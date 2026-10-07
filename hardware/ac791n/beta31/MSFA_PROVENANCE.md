# Beta 3 msfa/DX7 core provenance

Hardware Beta 3 replaces the temporary B-Boy proof oscillator with a compact C
port of the low-level DX7 synthesis path from Google's
`music-synthesizer-for-android` (msfa), using the implementation carried by
Dexed as the pinned readable reference.

Reference repository: `asb2m10/dexed`
Reference commit: `2e182b3db85c09083ab13c8b9b00565ce7d9ff85`
Relevant reference files: `Source/msfa/fm_core.cc`, `fm_op_kernel.cc`, `env.cc`,
`sin.cc`, `exp2.cc`, `freqlut.cc`, `dx7note.cc`, `tuning.cc`, plus Dexed's
`resetToInitVoice()` data in `Source/PluginData.cpp`.

Original msfa portions are Apache-2.0. The Beta 3 C translation retains that
license at source-file level. The final FM-1 hardware image also links the
GPL-3.0-only SLOOP hardware/USB/OTA layer, so distribution of the combined
hardware firmware must follow the compatible GPL-3.0 terms described in
`hardware/ac791n/LICENSING.md`.

## Deliberate Beta 3 scope

The built-in patch is Dexed's 155-byte `INIT VOICE`. Its LFO amplitude/pitch
modulation depths are zero and its pitch-EG levels are neutral, so Beta 3 can
exercise the real msfa operator, algorithm, envelope, lookup and frequency
path without yet bringing in the LFO/pitch-EG modules. Standard tuning, the 32
DX7 algorithm routing table, operator EGs, gain conversion and feedback kernel
are present. The fixed INIT VOICE uses algorithm 1 and feedback 0.

Beta 3 is therefore a real msfa/DX7 core bring-up, but not yet a complete
replacement for the whole Dexed/DX7 voice-management stack. Later milestones
add arbitrary VCED/VMEM voices, exact nonzero fine/detune handling, pitch EG,
LFO/controllers, SysEx and polyphony.
