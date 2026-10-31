Stage BG Source-Gate FIX1 - 2026-10-31

Root cause: source gate accidentally treated ALL pre-existing Stage AZ source files and
all old .fwsc/.elf/.bin images in the entire repository as forbidden Stage BG outputs.
These are legitimate prior artifacts and cannot invalidate a Stage BG protocol-only source package.

Only scripts/stagebg_source_gate.py is replaced. The original C protocol sources,
Stage AZ receipt code, flash images, Companion and installed FM-1_804 are untouched.

Mac commands:
  cd ~/Documents/GitHub/fm1-pocket-sampler
  unzip -o ~/Downloads/FM1_BBoy_StageBG_SourceGate_FIX1.zip
  bash scripts/run-stagebg-macos.sh
  cat hardware/ac791n/build/stagebg_wire/StageBG_Protocol_Report.json

Corrections:
 - 'old_receipt_untouched' checks published Stage BG source paths for Stage AZ
   replacements instead of refusing any existing Stage AZ filename.
 - 'no_device_adapter_or_flash_image' is scoped to published Stage BG sources,
   output directory and runner, not all historical repository build images.
 - SHA-256 pins verify seven original Stage BG source/test files.
 - The gate records existing Stage AZ SHA-256 hashes for auditing without
   treating legitimate later changes as a Stage BG code modification.
 - On a future failure the gate writes a diagnostic JSON report before stopping.

Host regression: clean checkout PASS; existing Stage AZ receipt and prior firmware
images PASS; deliberately changed Stage BG source correctly STOP.
No firmware flash, no device USB communication, no hardware-side changes.
