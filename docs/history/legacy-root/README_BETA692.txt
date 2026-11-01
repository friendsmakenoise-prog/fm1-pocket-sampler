FM-1 B-BOY BETA 6.9.2 (FM-1_989)
===================================
FIRST CUSTOM A/B/C BANK - PRIVATE EXPERIMENT 001

WHAT THIS DOES
- Compiles the previously hardware-tested Beta6.9.1 firmware, preserving
  its linked FM, Bass, ENV, EDIT, LFO, sequencer, drums and sampler code.
- Before producing a firmware package, it independently validates the exact
  original A/B/C ROM sample payloads, then replaces precisely those three
  fixed 76,800-byte sample byte ranges in the application binary.
- Promotes only the two existing FM-1_988 identity records to FM-1_989.
- Checks that *no other application byte* differs from the validated baseline.
- Repackages via the existing stock-image repacker, keeps UBOOT/recovery,
  and runs the unchanged official-stock preflight before reporting a candidate.

EXPERIMENT 001 BANK (14,400 Hz mono 8-bit G.711 mu-law):
A  MOTHS BREAK - full 5.79-second 2-bar break, pitch-preserving tempo
   adjustment to 5.333 seconds (~83 BPM -> ~90 BPM).
B  SSF JBASS - original 110 BPM two bars, 4.364 seconds, trailing silence
   to fill 5.333-second fixed slot. Trim the master end to ~4.36s for looping.
C  VOCAL - 4.40-second phrase from the supplied acapella, taken at about
   16.12 to 20.52 seconds, with short anti-click fades; trailing silence.

NOTE: A (~90 BPM) and B (110 BPM) are independent sample tempos. They will
not remain bar-synchronised when played as loops at one global BPM. This is a
bank/playback proof, not a pitch-independent time-stretching engine.

INSTALL INTO YOUR EXISTING MAC CHECKOUT
1. Unzip THIS patch archive over your repo (preserve folder paths):
       cd ~/Documents/GitHub/fm1-pocket-sampler
       unzip -o ~/Downloads/FM1_BBoy_Beta692_Custom_Sample_Bank_Source_Patch.zip -d .
2. Run new unit tests:
       python3 -m unittest discover -s tests -p 'test_beta692*.py' -v
3. Run your existing earlier regressions (optional but recommended):
       python3 -m unittest discover -s tests -p 'test_beta68*.py' -v
       python3 -m unittest discover -s tests -p 'test_beta69*.py' -v
4. Build using your same JieLi compiler and pinned official V15 stock image:
       bash ./scripts/build-hardware-beta692-macos.sh

EXPECTED MAC OUTPUTS in hardware/ac791n/build:
    FM1_BBoy_Hardware_Beta692.fwsc
    Beta692_Build_Report.txt
    Beta692_Preflight.txt

UPLOAD ALL THREE TO CHAT FOR INDEPENDENT BINARY/CRC AUDIT.
DO NOT FLASH BEFORE THE INDEPENDENT AUDIT HAS PASSED.

KEEP FM-1_988 (Beta6.9.1) as the tested EDIT/sound-design reference,
and FM-1_980 as the verified recovery fallback.

CAUTIONS
- THIS IS NOT LIVE USB SAMPLE LOADING. The 3 sounds are baked into one
  experimental firmware; you cannot swap samples without a new audited build.
- No on-device project saving or writes to unknown USR/VM/key_mac flash.
- Do not commit/upload these supplied copyrighted audio samples to any
  public repository; this is your private, experimental use only.
- The 14.4 kHz mu-law encoding intentionally follows the already tested
  hardware path; high frequencies and transients lose fidelity vs source.

EXPECTED LINKED IMAGE HASH DIFF SCOPE
- Three unique app.bin original sample spans exactly 76800 bytes each.
- Two previously existing 8-byte firmware identity records only.
- Package/app checksums updated via pinned original stock repacker.
Anything else is a STOP.
