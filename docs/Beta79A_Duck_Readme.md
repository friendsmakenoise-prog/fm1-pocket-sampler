# Beta 7.9A / FM-1_764 — Guarded short-marker space recovery

**REVIEW ONLY. Keep the working FM-1_763 installed.**

The latest Mac linker report finds the strongest, tight ~18 dB ducking profile
at **16,376 bytes free**, just **8 bytes below** the untouched 16,384-byte
application reserve. Static RAM and fast-code checks both PASS.

This patch keeps the Tight DSP's math, 64-sample tick, attack/release, live +
sequenced pad-source routing, and six DUCK bus amounts **exactly unchanged**.
The only initial experiment is shortening the unique, compile-time
`BB79_MARKER` identification string. It is not read by the audio engine. The
compiled firmware still MUST contain exactly one marker, per the existing
parent builder's binary gate. The full version identity remains `FM-1_764`.

The original resource guards, source SHA pin to the independently audited
FM-1_763 build, firmware preflight, bank preservation and OTA protection are
not modified. The third fallback omits only the six-bus bounds check after
verifying all original insert-bus call sites; the attenuation is unchanged.

Build order (the first PASS stops the process):
1. **tag4** — original ~18 dB Tight DSP, shorter marker `D764`.
2. **tag3** — identical DSP, shorter marker `D64`.
3. **bounded_tag3** — same DSP and marker, removing a redundant 0–5 range
   check after an exact pinned-source call-site contract.

No longer or gentler fallback curve is included: we're preserving the
musically stronger ~18 dB ducking we were originally aiming for. A shorter
marker is still a compiler-dependent binary change; **the JieLi linker** must
confirm the result. A build that passes is NOT approval to flash until an
independent binary audit.

## Four macOS commands

```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta79A_Duck_ShortMarker_Source_Patch.zip
python3 -m unittest discover -s tests -p 'test_beta79a*.py' -v
bash ./scripts/build-beta79a-duck-macos.sh
```

If successful, upload `hardware/ac791n/build/Beta79A_Duck_Review_Bundle.zip`.
If unsuccessful, upload `hardware/ac791n/build/Beta79A_Duck_Profiles_Resource_Summary.txt`.
Don't flash either build without a separate audit. Companion recognition
currently stops at FM-1_763 and needs a compatibility update before hardware testing.
