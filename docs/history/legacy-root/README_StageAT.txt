FM-1 B-BOY STAGE AT / FM-1_797 — SOFTWARE INTEGRATION DEVELOPMENT BUILD
29 October 2026

IMPORTANT: DO NOT FLASH FM-1_797. THIS BUILD RETAINS THE UNPROVEN PARTITION
LAYOUT THAT CAUSED FM-1_795 TO FAIL BOOTING ON THE PHYSICAL DEVICE.

WHAT IS NEW
1. Adds BBX1 read-only opcode 0x17 ABC capability status in real firmware
   source. Reply index mask: 1=A runtime CRC valid, 2=B embedded in app,
   4=C embedded in app. B/C flags DO NOT indicate per-bank runtime CRC.
   Reply status ALWAYS = LOCKED. The established 0x16 Sample A status remains.
2. Retains Stage AM/AR receiver and full A/B/C original audio, no destructive
   NOR writes, no VM journal, startup Sample A validation. Source is integrated
   and submitted to the real JieLi compiler on the user's Mac.
3. Companion includes an actually usable OFFLINE asset manager. It builds a
   deterministic 50-preset DX7 voice library (real 128-byte DX7 voices from
   staged .syx banks, names, hashes, source mapping); it creates content-verified
   project/audio vault ZIPs and atomically restores only into NEW folders.
4. Validates path traversal, corrupt audio and ZIP, fake CRC-safe payload
   alterations, symlinks, overwrite avoidance, nonces, and locked status.
5. Brings the Stage AS source and tests into the ZIP because the live GitHub
   repository was still missing some of these files as of this handover.

THIS DOES NOT IMPLEMENT PHYSICAL HOT SWAPPING.
- Stage AT / FM-1_797 uses the same unproven relocated JLFS layout as 795/796.
- Sample B/C are currently packaged within the application and not independent
  writable sectors. Drum sample transfer and FM/bass bank deployment are not
  wired to the FM-1, although the Companion staging/50-voice library works.
- Manufacturer VM journal remains disabled in this review firmware; project
  save behaviour is NOT feature-equivalent to the running FM-1_793.
- Project backup archives are verified OFFLINE and DO NOT prove the physical
  unit's currently loaded project/sounds are backed up.
- No writes or hardware tests are authorised. Keep the working FM-1_793.

FOUR MAC COMMANDS
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_StageAT_FM797_SwapIntegration_SOURCE.zip
bash scripts/run-stageat-macos.sh
cat hardware/ac791n/build/stageat_link/StageAT_Link_Report.json hardware/ac791n/build/stageat_link/StageAT_Package_Report.json

MAC PREREQUISITES
- Historical Stage AR and prior-stage sources already installed and built:
  hardware/ac791n/build/stagear_link/StageAR_Link_Report.json
  hardware/ac791n/build/stagear_link/FM1_BBoy_StageAR_FM-1_796_REVIEW_ONLY.fwsc
- Historical Stage AO packager and readonly decoder in scripts/.
- The genuine JieLi compiler (Docker toolchain) and other local AC791N deps.
- ~/Downloads/Beta905_FM793_Audio_Route_Review_Bundle.zip authenticated.
- After success: firmware at hardware/ac791n/build/stageat_link/
  FM1_BBoy_StageAT_FM-1_797_REVIEW_ONLY.fwsc. NEVER INSTALL IT.

TRY COMPANION SOFTWARE WITHOUT CONNECTING DEVICE
# Stage A/B/C phrase audio with existing Stage AS CLI:
python3 companion/bboy_swap_staging.py --vault "$HOME/Documents/B-Boy Swap Vault" phrase A "$HOME/Downloads/my-sample.wav"
# Stage TWO full Yamaha DX7 .syx 32-voice bank messages (64 voices total):
python3 companion/bboy_swap_staging.py --vault "$HOME/Documents/B-Boy Swap Vault" syx "$HOME/Downloads/my-64-voices.syx"
# Prepare a deterministic set of 50 voices from the staged bank(s):
python3 companion/bboy_swap_manager.py --vault "$HOME/Documents/B-Boy Swap Vault" fm50
# Verified snapshot and restore into a fresh folder (no overwrite):
python3 companion/bboy_swap_manager.py --vault "$HOME/Documents/B-Boy Swap Vault" backup "$HOME/Documents/B-Boy-snapshot.zip"
python3 companion/bboy_swap_manager.py restore "$HOME/Documents/B-Boy-snapshot.zip" "$HOME/Documents/B-Boy-Restored"

NOTE: The legacy Companion format may require separate .syx files, and Stage
AS's parser currently accepts only complete, 4104-byte DX7 32-voice bulk
messages. This staging process does not load an instrument or alter presets.

NEXT DEVICE BLOCKER
Solve FM-1_795 boot regression with controlled reversible layout changes in
an independent recovery plan. Only after a boot-safe partition and SFC readback
are verified can Sample A/B/C replacement, drum uploads and bank deployment be
physically enabled with real write/backup authority.
