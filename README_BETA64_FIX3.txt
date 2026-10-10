B-BOY BETA 6.4 FIX3 -- BASS VCED / C DECLARATIONS / PARENT IMPORT
=================================================================

Firmware target: FM-1_971. SOURCE PATCH ONLY -- not a flashable firmware.
Builds on the user's working Beta 6.3.1 source chain.

ISSUES ADDRESSED FROM USER'S FIX2 MAC BUILD
1. Import test failed with AttributeError: module 'bboy_beta61b_ui_parent'
   has no fix_legacy_poly_caption. The helper belongs to Beta62, which is
   `b.b63.b63` from Beta64 (not `b.b63.b62`, which is Beta61B). The builder
   and both test assertions now reference the correct parent level.
2. Beta64 buttons called bb65_snapshot() and bb65_restore() before the
   helper definitions. Add explicit static prototypes in BASS_STATE, inserted
   before buttons, preserving all existing button and undo logic.
3. Generated Beta64 C did not contain BB_DX7_INIT_VOICE; it is not present
   in that overlay's translation unit. The BASS patch now owns its own
   independently copied 155-byte DX7 INIT VOICE VCED, matching the pinned
   Beta3 reference. Bass preset generation is no longer tied to a removed
   factory symbol or the current main FM patch.
4. New native-C compile test exercises BASS_STATE -> early button calls ->
   BASS_HELPERS, matching the generated C definition order. The isolated
   bass tests no longer introduce a fake inherited DX7 seed.
5. A new exact-size-and-hash test prevents silently zero-filled, short VCED
   initializer lists: all 155 bytes explicitly initialised.

UNCHANGED
- Existing six-voice FM allocator, original drum sample bank, working
  per-pad volumes, transport, LED scan, battery, boot resources and recovery.
- Beta64 separate mono bass voice, 64-step lane, initial presets, UP/DOWN ARP,
  six-channel mixer and fifth Home destination.

LOCAL VALIDATION
- Beta5 inherited suite: 29 tests, 25 passed, 4 skipped.
- Beta6 and bass suite: 44 tests, 43 passed, 1 skipped (requires complete
  inherited repo unavailable in isolated test environment).
- Total: 68 passed, 5 skipped, 0 failures.
- Native C tests and Python bytecode compile pass.
- Pinned JieLi pi32v2 full firmware compilation NOT possible here; Mac required.

BUILD ON MAC
 cd ~/Documents/GitHub/fm1-pocket-sampler
 unzip -o ~/Downloads/FM1_BBoy_Beta64_Mono_Bass_FIX3_Source_Patch.zip -d .
 python3 -m unittest discover -s tests -p 'test_beta64*.py' -v
 bash ./scripts/build-hardware-beta64-macos.sh

AFTER SUCCESSFUL BUILD
Upload all three files from hardware/ac791n/build/:
- FM1_BBoy_Hardware_Beta64.fwsc
- Beta64_Build_Report.txt
- Beta64_Preflight.txt

DO NOT FLASH without independent full-binary audit.
Working Beta 6.3.1 FM-1_970 remains recovery baseline.
