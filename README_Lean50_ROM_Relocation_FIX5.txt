FM-1 B-Boy FM-1_785 — Lean50 ROM sample-relocation FIX5

Why STOP appeared
The FM-1_775 legacy sample rebanker insists that the original 3 x 76,800B
ROM assets move no more than 4,096B relative to address 0x48887. The user's
actual 785 prebank review FWSC compiled to offset 0x460A7, a -10,208B move.
The complete 230,400B legacy bank is verified at that offset in the user's
uploaded FWSC. Its SHA256 remains d8ed3e70d3013e7c5b132129dbb260930f0fee1da9fc8f535105a8b4e841abb4.

Fix
Leave the original beta871_sample_carry.py UNCHANGED and all its whole-bank
SHA/boot/CRC/post-link delta checks active. Override its imported carry function
ONLY while building FM-1_785 Lean50, ONLY for the exact SHA-pinned previously
uploaded prebank FWSC, ONLY if the bank signature is uniquely at 0x460A7 and
the full legacy A/B/C bank matches its original SHA. Temporary replacement is
restored in finally, even if the build fails.

IMPORTANT: Strict SHA-pinning is intentional. If new linked C/toolchain changes
the prebank firmware bytes, this patch will STOP instead of silently changing
the relocation policy. In that case upload a new PREBANK review file.

Firmware stays FM-1_785; review-only; NO physical flash/NOR writes enabled.

4 Mac commands:
 cd ~/Documents/GitHub/fm1-pocket-sampler
 unzip -o ~/Downloads/FM1_BBoy_FM785_Lean50_ROM_Relocation_FIX5.zip
 python3 -m unittest discover -s tests -p 'test_beta897_lean50_relocation.py' -v
 bash ./scripts/build-beta897-lean50-macos.sh

If the final build produces Beta897_FM785_Lean50_Review_Bundle.zip, upload it.
Do not flash until separately reviewed.
