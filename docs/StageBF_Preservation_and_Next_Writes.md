# Stage BF: no duplicate factory audio in future firmware

The previous Stage BF scratch prototype kept immutable ROM audio as an emergency
fallback. **That prototype was not adopted** because the owner explicitly
requires one active copy per sound. Nothing in this package writes or allocates
backup sounds on the FM-1. Instead, the source transformer removes the three
old `BB420_SOURCE_A/B/C` arrays from a Stage BE-preserved application source.

## What is established

- Real FM-1_804 SAVE/LOAD after power cycle: **owner hardware-confirmed**.
- FM-1_803 A/B/C USB receipt: **owner hardware-confirmed**, non-writing.
- Stage BE host binary audit and exact working flash geometry: passed.
- Original-source identity pinned by SHA-256; source transform removes three
  76,800-byte arrays while preserving `stagebe_project_journal` and USB receipt.
- C host NOR simulator can commit and replace each A/B/C exactly once physically;
  interrupted writes invalidate the target and never affect other slots.
- The factory audio library is held on the Mac and can be reinstalled later.

## Not yet proven / do not misrepresent

- Transformed code **has never booted on hardware** and has no safe flash package.
- XIP addressing after the SFC plain-window setup may need firmware validation.
- Audio ISR performance against external sample NOR needs a targeted check.
- BBX1 must gain real A/B/C NOR upload, current-audio readback, verifying
  commit and stable slot provisioning; Stage AZ still only counts packet CRCs.
- The firmware updater's treatment of previously stored NOR sound sectors
  requires verification. The Mac library is a recovery source, not a promise
  that firmware upgrades preserve user sound data.
- The current A/B/C allocation is fixed length; later shared allocation must
  be done without silently losing project SAVE or other sound categories.
- Existing drum, DX7 and bass libraries remain unchanged; physical swapping
  for those is not implemented yet.

## Planned next integrated firmware release

First produce an authenticated initial slot-provisioning path while retaining
FM-1_804 as recovery. Then bind the host-tested journal to an on-device write
adapter restricted to 0xA0000..0xD8FFF, implement BBX1 write and current-sound
readback, confirm one sample A plays after reboot, and enable B/C by the same
contract. Companion presents Back Up & Replace / Replace Anyway / Cancel on
blank/new projects. No duplicate fallback sounds or second NOR bank.
