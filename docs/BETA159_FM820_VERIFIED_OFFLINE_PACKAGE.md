# Beta159 — FM820 source-linked FWSC package (offline review only)

## Confirmed owner Mac result (15 November 2026)

The owner reported:

- B158 **14/14 offline tests passed**.
- B158 **source-only PASS** at source SHA
  a05b0cd597af0907a928d7eb891c9cb016fe3c90dc69fd1206d98e4b3d99964e.
- **JieLi native link PASS**; native 346,016 bytes; free static RAM
  10,896 bytes; app-to-BBD1 gap 5,952 bytes.
- Linker produced 12 non-fatal warnings; no claim of warning-free build.
- **No FM820 FWSC was built or flashed.**
- Physically running **FM819**, complete **Companion 1.3.9** installed.
  Companion backup and project operations previously reported working.

Compared with physically installed FM819 B155, the new FM820 native code
is **+16 bytes** with **unchanged static RAM**, but new firmware is NOT
physically verified. The review receipt's native_sha256 must be checked
against the *actual Mac-linked binary* when packaging; no native hash
is invented in this document.

## Implemented

Branch: feature/fm820-b159-verified-package-review
(parent: B158 commit 8d9f28bac6cc52db780e0fa3bb937b94a829350d).

- scripts/beta159_fm820_reviewed_package.py
- tests/beta124/test_beta159_fm820_reviewed_package.py

B159 accepts **only**:

1. The previously owner-installed, independently audited B156 **FM819**
   FWSC (699,956 bytes; SHA-256
   cbf4b11587cdd7b1f0f5fec336cc38b71ffc33f9dadb2d99447dcc31cc68dec3),
   with exactly the validated FM819 app, pristine FF padding,
   8-member UFW geometry, original BBD1 bank, and JLFS area/section rows
   and CRCs. It also requires the exact B155 linked FM819 native ancestry
   in the existing private local build folder.
2. The *real owner-linked* B158 C source, binary, and
   Beta158_FX_Context_Link_Review.json in the B158 SHA-addressed
   directory. It validates source SHA, native SHA obtained dynamically
   from that Mac receipt, native app size, static RAM, BBD1 gap,
   unchanged 6µs/10kHz LED timing, FX/Quantize expectations and
   protected transport markers.

It edits **only** plaintext FWSC app region [APP, BASE): replace the
FM819 executable with its FM820 counterpart (two FM-1_994 linker
placeholders changed to FM-1_820), pad the remainder with FF; preserve
the *entire* original BBD1 drum bank and every byte outside that app
region, except expected recomputed JLFS app and area CRC header fields.
Rewrap into UFW with FM-1_820 identity; reparse, decrypt, compare the
entire plaintext result, all other UFW members, JLFS rows, application
gap, and BBD1 SHA.

A successful **owner Mac** package run produces a new
SHA-addressed hardware/ac791n/build/beta159_fm820_reviewed_package/
folder with:

- FM820_Beta159_FX_Context_Sequencer_LED_REVIEW_ONLY_DO_NOT_FLASH.fwsc
- Beta159_FM820_Reviewed_Package.json
- fwsc-<actual SHA-256>.zip for upload and independent review

The file is **NOT flash approved**. Packaging never accesses USB,
MIDI, NOR, M-UPGRADE or the physical instrument.

## Exact Mac instructions — next owner preflight

Use the existing Mac repository and **keep ignored build directories**:
they contain the real B155/B156/B158 review artifacts. First inspect
git status for changes; do not discard any project or backups.

If currently on B158:

~~~bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git fetch origin
git switch --track origin/feature/fm820-b159-verified-package-review

python3 -m unittest discover -s tests/beta124 \
  -p 'test_beta159_fm820_reviewed_package.py' -q && \
python3 scripts/beta159_fm820_reviewed_package.py --package
~~~

If the new branch already exists locally, use git switch
feature/fm820-b159-verified-package-review followed by git pull
--ff-only origin feature/fm820-b159-verified-package-review.
Do not delete, force clean, or reset the ignored firmware folders.

If a required FM819 FWSC or native receipt is missing or mismatched,
the script must **STOP**. Never use an unknown firmware input or
regenerate a substitute. Supply the full STOP result for investigation.

On PASS, upload **the exact B159 review ZIP**, not just a screenshot.
The ZIP and linked candidate must receive an independent byte-level
review before the next release step.

## Gate after package audit: matching complete Companion

Next separate step (NOT in B159): clone the currently installed complete
Companion 1.3.9 to a new independent version (provisional 1.3.10),
pin the **exact B159 firmware SHA** and live writes to **FM-1_820**,
include the verified FWSC in app resources for normal/Advanced drum
operations, and continue read-only historical FM816–FM819 profile and
project compatibility. Do not mutate 1.3.9, original sound banks,
saved projects, other Apps or backups.

Only after complete Companion installation and independent verification
may the owner decide whether to authorise a specific physical FM820
firmware installation. Physical acceptance should cover Mixer and Drum
FX returns, Quantize availability LED, no strobing, sequencer BAR/STEP,
project persistence after power cycle, audio and Companion identity.

**Status on branch creation:** script and offline test code committed;
no local Python tests, actual owner Mac package run, or firmware byte
audit claimed yet. No physical operations performed.
