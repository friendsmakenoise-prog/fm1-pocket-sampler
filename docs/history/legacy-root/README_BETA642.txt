B-BOY BETA 6.4.2 -- BASS AUDIO DIAGNOSTIC (FM-1_973)
=====================================================
STATUS: SOURCE PATCH ONLY. Not hardware built, independently audited or flashed.

REASON FOR THIS BUILD
Hardware Beta 6.4.1 (FM-1_972) exposes the new BASS page, but its keyboard
produces no audible bass according to the first physical test. C1-D3 (MIDI
24..50, ~32.7-146.8 Hz) is low, but top notes should be audible. Prior
unit tests checked that note handlers called a stub synth, NOT the full
key->MSFA->mix->DAC route. Do not conclude 'low pitch' is the sole defect.

WHAT CHANGES
- Protect original six FM voices, drums, sequencer, input scanner, LCD DMA,
  audio service and boot/recovery paths as in 6.4.1.
- The 5 original experimental bass patch settings/pitches are unchanged.
- Temporarily replace preset 6 'DX SLAP' with 'TEST C4': the exact previously
  audible Beta3/DX7 INIT VCED, mapped to MIDI C4..D6 (60..86). This is a
  diagnostic reference, NOT a final bass preset. It uses the independent
  seventh MSFA voice and the same bass mixing route.
- Bass instrument page footer displays K (last physical key number, 000-026
  or 999 before any note), ON (number of bass note-on calls modulo 1000),
  PK (peak Bass MSFA audio magnitude before bass mute/level, 000-999).
  Peak is accumulated per triggered note; UI refreshes from foreground
  every ~350ms if the value changes. It is NOT a calibrated dB meter.
- Existing mixer and Bass volume/mute remain unchanged. Home's five positions
  remain fixed. LED shimmer is intentionally untouched.

HOW TO INTERPRET AFTER APPROVAL/FLASH
1. Stop transport. Enter HOME -> BASS. Set the instrument K1 volume at least
   75, master audible, and check the mixer BASS mute is OFF.
2. Turn PRESETS to 'TEST C4' (sixth preset). Press and hold a middle key.
3. Note whether you HEAR it and the readouts K, ON and PK.
   K 999 / ON 000 = keyboard event never reached Bass note-on.
   K changes / ON increases / PK 000 = note routing works, but MSFA output
     is zero or below ~1024 in 24-bit sample units (recheck with TEST C4).
   K changes / ON increases / PK positive but silent = signal exists before
     bass level/mute; investigate mixer/master/downstream bus.
   TEST C4 audible while 808 SUB et al silent = investigate bass VCED/envelope
     design and octave range, not the key-routing hardware.
4. Also try preset 1 '808 SUB' on a higher key and compare its PK value.
5. Tell me the readouts and which preset is audible, if any.

BEFORE FLASHING
Compile using the pinned JieLi toolchain on your Mac, upload all three
outputs (FWSC, build report, preflight) for INDEPENDENT BINARY AUDIT.
Do NOT flash based solely on local native-C tests or this README.

MAC COMMANDS
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta642_Bass_Audio_Diagnostic_Source_Patch.zip -d .
python3 -m unittest discover -s tests -p 'test_beta642*.py' -v
bash ./scripts/build-hardware-beta642-macos.sh

EXPECTED MAC OUTPUT
hardware/ac791n/build/FM1_BBoy_Hardware_Beta642.fwsc
hardware/ac791n/build/Beta642_Build_Report.txt
hardware/ac791n/build/Beta642_Preflight.txt

LOCAL VERIFICATION
15 native/static tests passed, 1 Mac-only full checkout import smoke test
skipped in an isolated container. Checks: Bass key/ARP/undo, exact pinned
VCED seed, TEST C4 MIDI and preset bypass, note counter, display renderer,
Home navigation and actual bass mix/peak C11 insertion. Full JieLi compile and
hardware audio are NOT validated in this local environment.

ROLLBACK: physically functional Beta6.3.1 (FM-1_970) for drum levels and
other instruments; Beta6.4.1 (FM-1_972) is the installed silent-Bass baseline.
