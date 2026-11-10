# Beta 1.2.8 — full Companion consolidation audit

**10 November 2026 — navigation/UX audit only; no installed app or firmware change.**

Owner confirms **Beta 1.2.7 FM816 Companion** works on hardware. The latest screenshot displayed Pad06 CLAP, `Wsh_Clp2.wav`, and automatic current bank from Pad09. The message does **not** include a timing measurement, new postwrite receipt or Pad06 power-cycle test. Earlier Pad02 SNARE and Pad09 K SUB remained audible after power cycling.

## Frozen working checkpoints

- FM816 independently reviewed firmware SHA256 `059ed626b03004e5e3bef67d9cfa5c3f4c9f99655b1e28cd7607c0f29a5cf840`.
- Installed complete **B-Boy Companion Beta 1.2.7 FM816.app** with working pad/WAV/Send workflow, automatically verified latest drum snapshot, backups and physical checks.
- Existing FM814 rollback, A/B/C + DX7/Bass bank archives and per-pad receipts.
- No firmware rebuild, NOR area change or M-UPGRADE is needed for Companion UI consolidation.

## Evidence from repository and current screenshot

| Area | Current situation | Proposed treatment |
|---|---|---|
| **The Crate** | `bboy_crate.py` still exposes FM791/FM803/804 receive-only receipt rehearsals, HOT-SWAP LAB, staged warnings and tiles | Clean task-focused Home, move legacy labs into optional Advanced/Developer rather than deleting source |
| **A/B/C Sampler** | Top-level waveform editor; Bank Transfer A/B/C controls live separately | One Samples workflow containing editing, source/target, storage, Send and Restore |
| **16-Drum Kit** | Top-level old editor plus the now-working **Bank Transfer → Drum Samples** | Make the proven 1.2.7 Drum Samples flow the primary entry point; retain kit import/export in Advanced |
| **Record Input / Loop** | Functional recording and loop preparation | Preserve capability and link from Samples / Record |
| **Sample Storage** | Separate status page | Preserve capacity data; place beside sample preparation with optional detailed view |
| **USB Connection** | Top-level connection; Bank Transfer has its own selected Felucca port; Project Sync has another | One coherent device connection/status surface, preserving underlying ports/transfer clients |
| **Projects / Sync** | `bboy_projectui.py`, `bboy_restore_ui_803.py` still show old FM751/803/804 captions | Retain backups, project upload/download, RAM restore and saves; audit compatibility before retiring any legacy path |
| **Build & Install** | Dedicated maintenance tab | Keep accessible under Device / Advanced alongside firmware and recovery |
| **Bank Transfer** | Three nested Sample A/B/C, DX7, Drum Samples panels in `bboy_beta120_banks.py` | Reuse their validated transport handlers behind relevant primary task pages, not duplicate sender instances |

The current nine top-level tabs and three Bank Transfer sub-tabs are useful development history, but no longer the ideal day-to-day musician navigation. Do **not** infer all old-version capability handlers are obsolete from their captions alone.

## Target task navigation

1. **Home** — clean six-destination task launcher, no old rehearsal panels in the main view.
2. **Samples A/B/C** — trim, audition, allocate, see capacity, send, recover.
3. **Drums** — proven pad → WAV → Send with latest bank automatically restored.
4. **Synth & Banks** — DX7 + Bass librarian and verified bank transfer.
5. **Projects / Record** — song state, recording, loops and safe restore.
6. **Device / Advanced** — shared MIDI port/identity, storage details, firmware installer, diagnostics and retained developer/legacy tools.

This describes a user-facing hierarchy, **not** permission to discard any underlying functionality. Existing current transfer paths are reused, not independently rewritten. Recovery must remain reachable.

## Recommended staged, reversible release

**Beta 1.2.8A:** Clone complete 1.2.7 as a *new* .app; simplify The Crate landing page and hide developer-stage rehearsal sections behind Advanced. Preserve all modules and buttons in an accessible legacy route, and keep current Bank Transfer navigable.

**Beta 1.2.8B:** Consolidate duplicate A/B/C, Drum and DX7 entry points into their task destinations, routing to the existing transport controls. Test every original function before removing a visible tab.

**Beta 1.2.8C:** One shared device/transfer progress model, current firmware identity/captions, approachable error and recovery messages, more responsive layout. Cosmetic redesign after this.

## Gates and limitations

- No edits to the proven FM816 firmware or physical device. Do not overwrite complete Beta1.2.7.
- Preserve originals: A/B/C waveform/physical transfer and batch restore; 16 drums and kit import/export; DX7+Bass; record/loop; project saving/restore; USB and memory meters; full recovery and build tools.
- Retain per-pad source identity, HOME+SELECT, old/new sector CRC, local raw backup, dual JLFS verification and independent postwrite NOR readback.
- Test a byte-preserving source-app clone, routing, module presence and working callback ownership; owner opens and checks all tabs before physical transfer with the new UI.
- Optimised 1.2.7 standard mode has one fewer sector read, but **no actual time saving is yet measured**. An interrupted app-tail write can still prevent boot; independent corrupt-app recovery is not demonstrated.

**Audit only:** this document does not install apps, communicate with FM-1 or perform NOR writes.
