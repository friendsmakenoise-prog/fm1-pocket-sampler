# B-Boy Beta 7.7 — FM-1_762 shared FX1 delay (REVIEW ONLY)

Requires the existing FM-1 repo and JieLi toolchain on your Mac. Baseline is the
independently audited, hardware-tested FM-1_761 source; included in this patch.

What it does:
- Existing FX1 six-channel sends (A/B/C/FM/DR/BS), after filter/crush/mutes.
- One shared mono G.711 mu-law 8-bit ring, 3072 bytes at 44.1 kHz / 8.
- Time modes: ROOM 85ms, SLAP 120ms, 1/8, dotted 1/8, 1/16, triplet 1/16.
- Max delay ~557ms; longer times are capped. Avoids allocating full-rate PCM.
- Feedback 0–88%, wet return fixed ~60%, tails continue after channel mutes.
- No new flash writes, no changed Project Sync protocol, no preset/seq/ARP edits.
- Beat repeat remains a UI-only placeholder; this build does not enable it.

**Quality compromise:** 5.5kHz effective delay storage sounds grainy/lo-fi. This
is intentional for safety of RAM budget, but actual musical quality must be
judged on hardware; desktop can retain its richer delay engine.

**Safety:** Offline tests only; do not flash until independently audited.
Expected build output: hardware/ac791n/build/Beta77_DelaySend_Review_Bundle.zip

On Mac (4 lines):

    cd ~/Documents/GitHub/fm1-pocket-sampler
    unzip -o ~/Downloads/FM1_BBoy_Beta77_DelaySend_Source_Patch.zip
    python3 -m unittest discover -s tests -p 'test_beta77*.py' -v
    bash ./scripts/build-beta77-delay-send-macos.sh

Keep FM-1_761 on device. Companion v0.14.12 recognises only through 761;
new firmware 762 requires a Companion compatibility update before testing.
