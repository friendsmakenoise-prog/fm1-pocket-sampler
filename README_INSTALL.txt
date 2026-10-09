FM-1 B-BOY EDITION — BETA 5.0 SOURCE PATCH (2026-10-09)
========================================================

IMPORTANT: This ZIP is source only. It does not contain a newly compiled
Beta 5.0 .fwsc. Do not flash anything until the Mac build's firmware,
build report and preflight have been independently checked.

REQUIRES:
- The exact existing fm1-pocket-sampler Mac repository and its pinned
  AC791N toolchain, JieLi dependencies and official V15 stock reference.
- Hardware-tested Beta 4.9 FIX5 source overlay already installed.
- Preserve the working FM-1_951 Beta 4.9 firmware as a recovery copy.

STANDARD FOUR MAC COMMANDS:

cd ~/Documents/GitHub/fm1-pocket-sampler

unzip -o ~/Downloads/FM1_BBoy_Beta50_Source_Patch.zip -d .

python3 -m unittest discover -s tests -p 'test_beta50_*.py' -v

bash ./scripts/build-hardware-beta50-macos.sh

AFTER SUCCESSFUL BUILD, UPLOAD BEFORE FLASHING:
  hardware/ac791n/build/FM1_BBoy_Hardware_Beta50.fwsc
  hardware/ac791n/build/Beta50_Build_Report.txt
  hardware/ac791n/build/Beta50_Preflight.txt

UPLOADER PRODUCT ID: FM-1_952 (8 characters)

NEW:
  - Two-note voice admission prioritises recently triggered notes rather
    than rejecting the third note outright. Prefer one held bass/root.
  - Still ONLY TWO physical MSFA synth voices. Existing 4.7.1 fades remain.
  - On SEQ page, long-hold GLO for SEQ TOOLS; turn SELECT to choose
    HALF / DOUBLE / CLEAR TRACK; short SEL executes choice.
  - Long SEL remains one-level UNDO, including printed FM arpeggios.
  - Local J glyph correction on Synth Performance MAJOR and MAJ7 labels.

LIMITATIONS:
  - No additional synthesis voices are created. When more than two notes
    overlap, a lower-priority sounding note will end early.
  - Each update is still experimental and requires hardware listening tests.
  - Software passes native C tests, not the proprietary AC791N link stage.
  - Application slot has only ~992 bytes spare above the 8192-byte reserve
    in the previous build. A STOP for resource usage is deliberate.

ROLLBACK: beta 4.9 FIX5 (FM-1_951), SHA256:
1fa29f34a7fd0aca75502b254c3ea447c6b88766ca2d466636f35e1393c3909d
