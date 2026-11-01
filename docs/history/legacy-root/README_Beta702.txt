B-BOY BETA 7.0.2 — CUSTOM ROM SAMPLE BANK CANDIDATE, OFFLINE-ONLY
==================================================================

STATUS: SOURCE PATCH / OFFLINE BUILDER. THIS IS NOT A FLASH RELEASE.
Device remains running Beta 6.9.9 / FM-1_994. No VM programming.

WHY THIS ROUTE?
Beta 7.0.1 confirmed the proposed 240 KiB persistent flash candidate falls
inside manufacturer stock VM and is NOT yet authorised for use. But the B-Boy
firmware ALREADY plays A/B/C ROM samples, each exactly 76,800 bytes of G.711
mu-law at 14,400 Hz (5.333 seconds/slot). We can prepare custom sounds as
firmware-embedded data without taking ownership of persistent VM sectors.

IMPORTANT LIMITATIONS
* Exactly THREE fixed-length A/B/C ROM samples; 5.333 s each. NOT the
  hypothetical flexible 240KiB physical flash pool (Companion storage meter).
* Companion's Stage FLEX excerpt / .bbpool file is NOT supported. Use
  ONLY Prepare selected slot / Build A/B/C bank (the fixed bank exporter).
* A firmware reflash is required to change ROM samples. NO USB sample upload.
* The output firmware still reports FM-1_994, because no executable bytes
  or firmware identity markers change. Its SHA256 distinguishes the sample set.
* A complete independent audit of the EXACT generated candidate is REQUIRED
  before a controlled hardware flash. Do not install based on builder pass.
* Manufacturer VM reservation and stock OTA/UBOOT/recovery are UNTOUCHED.

PREPARE AUDIO FIRST (Companion v0.11)
1. Open 'A / B / C Sampler' tab and 'Open audio…'.
2. Left-click START, right-click END; audition the processed 5.333 s result.
   Selections longer than 5.333 s are time-fit into the same ROM duration.
   Selections shorter than 5.333 s are padded, not variable-length.
3. Choose Sample A and 'Prepare selected slot'. Repeat for Sample B and C.
4. Use the SAME output folder for all three, then click 'Build A/B/C bank'.
5. The default output folder is:
      ~/Documents/FM1 B-Boy/Prepared Samples
   It must contain A.ulaw/B.ulaw/C.ulaw, A.json/B.json/C.json,
   ABC_3track_14400_ulaw.bank and bank_manifest.json.

INSTALL BUILDER PATCH (nothing is flashed or changed on the device)
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_Beta702_Custom_ROM_Bank_Source_Patch.zip -d .
  python3 -m unittest discover -s tests -p 'test_beta702*.py' -v
  bash ./scripts/build-beta702-customrom-macos.sh

If Companion used another output folder:
  bash ./scripts/build-beta702-customrom-macos.sh "$HOME/your/custom/path"

GENERATED FILES (upload ALL THREE; DO NOT FLASH)
  hardware/ac791n/build/FM1_BBoy_CustomROM_Beta702_CANDIDATE.fwsc
  hardware/ac791n/build/Beta702_CustomROM_Build_Report.txt
  hardware/ac791n/build/Beta702_CustomROM_Preflight.txt

GUARDS
- Entire audited Beta699 FWSC exact SHA256 is pinned as input.
- Verifies the Companion bank and all 3 slot metadata/SHA256 fingerprints.
- Refuses .bbpool flexible container, wrong rate/length, tampered bytes.
- Checks exact three ROM binary locations and original combined bank SHA256.
- Only updates 3x76,800 ROM payload bytes, plus necessary firmware CRC fields.
- Independently reparses resulting package; protects boot, outer members,
  app executable bytes, JLFS VM/PRCT/BTIF/USR geometry.
- Doesn't contact FM-1, MIDI, USB; cannot program physical flash.
- Does NOT authorise anything in physical VM. No firmware compiler required.

This is a step towards hearing YOUR selected loops on your FM-1, but only
AFTER the candidate is built, independently binary-audited, then flashed
under the project's known recovery process.
