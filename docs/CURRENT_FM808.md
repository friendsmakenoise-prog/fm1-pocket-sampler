# FM-1 B-Boy — current verified checkpoint (2026-11-01)

**Owner-confirmed hardware:** FM-1_808 (Stage BK9), after Stage BK10 sample-safe update bridge.
All three user-loaded NOR phrase slots A/B/C play after a power cycle; chopping,
SAVE and LOAD were confirmed working. The firmware carries **no embedded factory
A/B/C phrase banks** (225 KiB / 230,400 bytes removed). This hardware result
was confirmed by the owner in ChatGPT; it is not a substitute for a locally
saved firmware image, reports or hardware readback.

## What to keep

- Verified source template: `hardware/ac791n/reference/FM793_verified_source.c`.
- Original exact recovery/template firmware: `hardware/ac791n/reference/FM793_verified_image.fwsc`,
  stock `FM-1.fwsc`, and other recovery references.
- The app/firmware build chain: `scripts/stagebk9_factory_free.py`,
  `scripts/stagebi_build.py`, `scripts/stagebe_build.py`, `scripts/stagebe_package.py`,
  and `scripts/stageaz_fwsc.py`, plus `hardware/ac791n/project/`, linker scripts,
  toolchain inputs, and the pinned Sloop dependency.
- Local review package built on the owner's Mac: `hardware/ac791n/build/stagebk9_factory_free/`.
  **This generated output is not Git-tracked and is not removed by this cleanup.**
- Existing Stage BK10 readback/restore kit and user prepared sounds (usually outside Git).
- Full `assets/drums/`, `sample_banks/`, original firmware fixtures, core/desktop,
  recovery tooling, and tests until their runtime/build dependencies are mapped.

## Build and future development

The current Stage BK9 source builder is:

```bash
python3 scripts/stagebk9_factory_free.py --all
```

The result is a **review-only firmware candidate**, not an automatic flash approval.
The owner's FM808 working candidate and original sample copies must be available
before any subsequent firmware change. Stage BK11 work will investigate user DX7
patch banks and then NOR-backed drum samples, separately from repo cleanup.

## Repository tidy strategy

Historical root release notes are relocated to `docs/history/legacy-root/`,
not silently deleted. Tracked `__pycache__` and `.pyc` files are generated
artifacts and are removed from Git. The large `hardware/ac791n/baselines/`
folder, old packaged Companion releases, historical build scripts, hardware
references and fixtures remain unchanged pending a dependency/build audit.
Git history is not rewritten. To undo this cleanup, consult the parent of
its Git commit or the pre-cleanup branch/commit retained in local Git history.
