# Beta149: FM817 Complete Companion 1.3.5 / Tk MIDI crash mitigation

14 November 2026. MAC COMPANION ONLY, not new firmware.

## Owner report and first physical win

The owner installed FM817 Beta148 successfully and confirms **button LEDs no
longer flicker**. This is the first physical success of our Timer5 + UI memory
experiment. Do not change the working FM817 firmware in this Companion fix.

Full Companion 1.3.4 FM816 RAM Restore cannot restore sounds to FM817 because
independent A/B/C, DX7+Bass, drums, profile, and project write clients have
exact FM-1_816 identity locks. This is a desktop policy gap, not proof that
the exact Beta147-derived FM817 wire protocols changed.

The uploaded macOS 15.7.7/Python 3.13.16 crash log shows SIGABRT on the Tk
main thread, frames in _tkinter PythonCmd and PyEval_RestoreThread, with
RtMidiIn construction / MidiInCore::getPortCount in the stack. A synchronous
CoreMIDI port enumeration from Tk callbacks is a plausible trigger, **not
yet a conclusively proven root cause**. This is a macOS Companion crash,
not evidence of a firmware crash.

## Isolated full 1.3.5 Companion

Branch: feature/fm817-companion-v135-midi-safe
Installer: scripts/install_beta149_fm817_companion_v135.py
New app: ~/Applications/B-Boy Companion Beta 1.3.5 FM817 LED Stable.app

The installer clones the COMPLETE owner-installed 1.3.4 app, preserving
sampler, waveform editor, Crate, recording, sound library, A/B/C transfer,
DX7+Bass, all 16 drums, portable profiles, full Restore Profile, Quick
Compare, Projects, MIDI diagnostics, and legacy tools. It never overwrites
1.3.4, previous backup folders or music files.

The scoped, AST-checked patches:

1. Retarget live sound writer / reader identity to exact FM-1_817 across
   the real backend clients and the full interface (not just title labels).
2. Retarget single-pad drum planning to the exact Beta148/FM817 firmware
   SHA-256 d6b9f2ea38d4061d6c703129841b036af50c7f70017f826018e48864dcbd1b19.
   No old FM816 app-tail images may be substituted. New FM817 drum
   receipts are stored separately from historical FM816 receipts.
3. Verified sound-profile archives originally made on FM816 remain
   readable: SHA, file length, raw/decrypted drum bank and kit content
   checks are unchanged. Only OFFLINE snapshot verification accepts the
   known FM816 identity in addition to new FM817. Live operations still
   require the exact currently installed FM817 identity.
4. Fix BOTH places that synchronously enumerate MIDI ports in a Tk GUI
   callback: Bank Transfer and Projects. Enumerate via background
   worker and queue; main Tk callback consumes results and updates UI.
   Bank Transfer port selection uses its cached list. Identity probing
   and the actual transfer remain existing background worker operations.
5. The shared USB port-list helper serialises background enumeration
   with a mutex, so the two initial app refresh timers cannot make
   simultaneous RtMidi port-enumeration calls. No physical write protocol
   has been altered by this GUI lock.
6. The old unmodified 1.3.4 app, its firmware compatibility, and all
   backup files remain intact.

This crash mitigation still needs Mac device verification. It cannot be
considered proven until tested on the owner's Apple Silicon Mac.

## Owner Mac commands

Run on a clean Git working tree; branch switching does not delete the
Git-ignored Beta148 firmware candidate.

    cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
    git status --short --branch
    git fetch origin
    git switch --track origin/feature/fm817-companion-v135-midi-safe

    python3 -m unittest discover -s tests/beta124 -p 'test_beta149_fm817_full_companion_v135.py' -q
    python3 scripts/install_beta149_fm817_companion_v135.py --check

When BOTH pass:

    python3 scripts/install_beta149_fm817_companion_v135.py --install
    python3 scripts/install_beta149_fm817_companion_v135.py --check
    open "$HOME/Applications/B-Boy Companion Beta 1.3.5 FM817 LED Stable.app"

If branch already exists locally, git switch to it and git pull --ff-only.
If the working tree is dirty, preserve changes before switching.

The installer runs completely offline; no USB, MIDI, NOR or firmware action.

## Initial test — do not bulk-restore yet

1. Close the crashed 1.3.4 app; start separate 1.3.5.
2. Go Bank Transfer; Refresh ports; await the background result, select
   the matching physical FM-1 port, click Read firmware ID; expect FM-1_817.
3. Use a verified archived FM816 backup without editing its manifest or
   changing audio contents; Quick Compare is read-only.
4. Begin with **one replaceable test sample A/B/C**, using Back Up &
   Replace, on-device HOME+SELECT, and post-transfer byte readback.
   If a crash recurs, stop and preserve the diagnostic, not retry blindly.
5. Only after this is working try restoring DX7+Bass and drum pads;
   all drum edits require the exact local FM817 firmware candidate.
   Full Restore Profile still creates a physical Before Restore backup
   before the first write.

Power-cut stress testing remains explicitly deferred under the owner's
development-first agreement. Normal boot, user-confirmed write transfer,
sound playback and readback still matter. The BAR resize/DOUBLE project
save/restore bug remains a separate unfixed FM817 issue.

Status: Code/tests committed; 1.3.5 not yet installed or physically tested.
