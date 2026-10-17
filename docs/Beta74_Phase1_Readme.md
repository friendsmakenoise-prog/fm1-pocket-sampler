# FM-1 B-Boy Beta 7.4, Phase 1 — Mixer UI architecture

**Target:** FM-1_755, source pinned to the user's *actual* independently audited FM-1_754 / Beta 7.3.1 binary review bundle. **REVIEW-ONLY. DO NOT FLASH** until the 755 Mac-linked binary has been separately inspected, and explicitly approved for controlled hardware testing.

## What this package actually adds

- Six-channel mixer keeps the user's actual hardware channel order: **A, B, C, FM, DR, BASS** with **K1, K2, K3, K4, SELECT, ALGORITHM**. No changing the established mute locations.
- `EDIT` from the mixer cycles **LEVEL → FILTER → COMP → DUCK → LEVEL**. The original LEVEL slider remains attached to live channel gains. Other layers are **UI/control-state prototypes only**.
- `FX` from working pages opens **FX1 DELAY → FX2 CRUSH → exact previous page**. Unlike the old desktop, CRUSH is intended as an **insert**, but it is NOT DSP-connected here. FX quick-return snapshots ENV/LFO/EDIT modal overlays. Synth/bass/drum sequence FX remains **APPLY QUANTISE**; HOME does not open FX. HOME while on an FX page exits normally.
- `GLO` while in Mixer opens/closes FX MASTER. From other instruments, GLO is unchanged.
- Six lower white keys (pitch indices **0, 2, 4, 6, 7, 9**) stay performance mutes. Four upper white keys (**21, 23, 24, 26**) are **momentary beat-repeat DIVISION CONTROLS** at the display/LED level only. **There is NO repeat audio**, stutter buffering, or sequencer retrigger yet. State clears on exit; no change to the underlying transport.
- FX MASTER display and controller prototype: delay mode, feedback, crusher character, master compression and duck timings. No audible signal processing is added.

## What this package deliberately does NOT do

- No new FX DSP, filter resonance, filter LFO routing, sample reverse, delay buffer or beat repeat audio. Those are subsequent independent patches after measuring the real AC791N audio/flash budget.
- No changes to existing ARP timing, drum STEP safeguard, sequencer, USB Project Sync, or disk/flash song storage formats.
- No new flash/program/erase functions. Existing protected system files are inherited from the tested pipeline.
- No change to the **Companion v0.14.5** application. Desktop synth is the **UI reference**, not the Companion.
- Proposed controls are **volatile** and do not persist to Project Sync yet. Never claim FX project recall until both firmware and Companion support versioned optional FX fields.

## Build launcher correction

The original 7.4 wrapper inadvertently invoked `build_beta74_fx_ui.py` without passing the three required arguments. This correction **only** forwards the existing, validated `STOCK`, `REF998`, and `REF999` absolute paths; the pinned FM-1_754 source, DSP, firmware patch and tests are unchanged.

## Four commands from Mac Downloads

```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_Beta74_FxUi_Source_Patch_FIXED.zip
python3 -m unittest discover -s tests -p 'test_beta74*.py' -v
bash ./scripts/build-beta74-fx-ui-macos.sh
```

Upload `hardware/ac791n/build/Beta74_FxUi_Review_Bundle.zip` for **independent compiled firmware and static RAM/CPU review**. Keep FM-1_754 installed and backed up. Do not upload a 755 candidate to M-UPGRADE before that review.

## Build gates

Builder uses the existing `build_beta721_musical_sync.py`, `beta73_workflow_controls.py`, and `beta731_drum_step_controls.py` files and exact stock/998/999 firmware references **on your Mac**. Source SHA pins: 754 SHA-256 `bcd0ac3de878a1598cf44ceefc55e6c7c611d298b8899672ca76164422a480f3`. If your regenerated source differs it **must stop** rather than fall back to any older build. The new `755` binary marker must appear exactly once in compiled linked app alongside the 753, 754 and musical-sync markers.

## Phase 2 after approval

Measure effects CPU/memory budget; add lightweight filter with LFO modulation and per-chop reverse using pointer boundaries; trial bitcrusher insert, delay send and true versus event-based momentary beat repeat. Preserve upper-key mapping and shared navigation throughout.
