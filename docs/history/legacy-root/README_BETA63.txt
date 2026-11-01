FM-1 B-BOY EDITION — HARDWARE BETA 6.3 SOURCE PATCH
===================================================
Target product identity: FM-1_969
Base: Beta 6.2 (FM-1_968) physically tested by owner
Official stock reference: original pinned M-Vave V15 FM-1.fwsc (SHA256 enforced)

WHAT BETA 6.3 CHANGES
---------------------
1. LED refresh/brightness compensation PILOT:
   - The existing polled FM1 keyboard/LED matrix scan is still used.
   - One foreground scan routine now adjusts LED-on dwell between 32 and
     72 microseconds, according to the recently observed full-scan interval.
   - Original eleven-column matrix wiring, keyboard debounce and encoder
     frame processing are copied unchanged from the pinned reference HAL.
   - A four-sample rolling estimate reduces rapid brightness corrections.
   - No new timer interrupt, IRQ priority change or hardware reset change.
   - NOTE: This does NOT fully isolate scan timing from audio load. If the
     shimmer is not sufficiently improved, move timer IRQ design into a
     SEPARATE pilot with precise audio/LED timing checks.
2. Battery gauge on HOME:
   - Samples FM1_ADC_BATT (PB1 / ADC channel 3) every ~400 ms.
   - Uses 1:8 IIR smoothing and 0/1/2/3 coarse voltage bars.
   - Initial unknown reading displays "--"; transient ADC failure does
     not falsely report empty battery.
   - Calibrated reference thresholds follow the pinned FM1 HAL family:
     raw 531, 561 and 591. These are qualitative, NOT accurate percentages.
   - Does not claim to know USB charging state; there is no known charge
     status signal. The Home header battery icon fits before BPM.

NOT CHANGED
-----------
Six independent 6-op FM voices, high chord pitch mapping, chord/ARP print,
six-note FM sequencer, drum HALF/DOUBLE/CLEAR PAD/CLEAR KIT, 16 drum lanes,
3 sampler layers, mixer, transport, bootloader, official update partitions.

BUILD ON MAC
------------
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta63_LED_Battery_Source_Patch.zip -d .
python3 -m unittest discover -s tests -p 'test_beta63*.py' -v
bash ./scripts/build-hardware-beta63-macos.sh

GENERATED FILES
---------------
hardware/ac791n/build/FM1_BBoy_Hardware_Beta63.fwsc
hardware/ac791n/build/Beta63_Build_Report.txt
hardware/ac791n/build/Beta63_Preflight.txt

CRITICAL HARDWARE SAFETY
------------------------
This archive is a SOURCE PATCH, not a compiled firmware.
DO NOT FLASH until Mac toolchain build passes, all three generated files have
been uploaded, and an independent binary/layout/resources audit approves them.
Keep the installed, known-good Beta 6.2 FM-1_968 as a rollback package.
Battery thresholds and anti-flicker effectiveness MUST be checked on hardware.

SUGGESTED FIRST HARDWARE CHECKS (ONLY AFTER APPROVAL)
---------------------------------------------------
- Boot and check HOME for a 3-bar gauge, or "--" if reading unavailable.
- Compare LED steadiness with transport STOP vs busy drum + 6-note FM chord.
- Test simultaneous keys, pots and sequencer operation for input response.
- Listen for audio gaps/clicks at maximum polyphony and during ADC updates.
- Test battery with and without USB where practical, but do NOT infer actual
  charging from the voltage gauge alone.
- Recheck CLEAR PAD, CLEAR KIT, HALF/DOUBLE and high-root chords.

UPCOMING ROADMAP (PLANNED, NOT IMPLEMENTED HERE)
------------------------------------------------
Beta 6.4: independent seventh bass-voice performance/CPU pilot.
Beta 6.5: standalone monophonic bass instrument + presets, seq, arp, mixer.
Then FX feasibility/implementation with bass-channel load measured.
Then project storage, saves, sample transfer and audio upload work.
