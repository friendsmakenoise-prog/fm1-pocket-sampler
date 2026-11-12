# Beta 1.3.2 — Quick Compare, faster READ-ONLY sound-profile check

12 November 2026. Owner screenshot of real **Beta1.3.0** full live comparison shows:

**READ ONLY VERIFIED: All saved sounds already match this FM-1. No writes needed.**

Source selected: `~/Documents/B-Boy Backups/profiles/Main/snapshots/20261111T101930789934Z`. Owner reports the comparison took **ages** despite all sounds matching. This is a performance issue, not a failed backup or restore. No physical sound write occurred.

## Why full comparison was slow

The original Beta1.3.0 `profiles.read_connected()` performs TWO independent physical reads of every saved sound region:
- Samples A/B/C: 3 × 76,800 bytes / 32 bytes/chunk × 2 = **14,400** READ frames
- DX7+Bass: 8,192 / 32 × 2 = **512** READ frames
- 16-drum bank: 56 × 4,096 / 32 × 2 = **14,336** READ frames

Total **29,248 sequential round-trip USB-MIDI READ requests**, plus begin/end and other acknowledgement messages. Real duration depends on the hardware transport; the current code has no native per-stage timing results.

The full double-read is appropriate before physically modifying NOR, and for creating a trusted physical backup, but is unnecessarily expensive for an everyday **non-destructive comparison**.

## New Quick Compare implementation

- `companion/bboy_beta132_quick_compare.py` adds a READ-ONLY, fail-closed service for exact running FM816.
- Physically reads A/B/C ONCE each, DX7+Bass ONCE, and only the TWO 4KiB encrypted BBD1/BN25 drum metadata sectors.
- Decrypts the headers using the existing address-derived firmware cipher, validates both BBD1 geometries and CRC32s, BN25 redundant copy rules and all 16 record indices/rates/capacities, then compares each physical pad's saved length/name/rate/audio CRC32. This is a **metadata fingerprint comparison**, NOT a full cryptographic inspection of the current 16 drum data sectors. Genuine full integrity still requires reading the data.
- For a complete all-present profile it uses approx **7,712 READ frames**, vs 29,248; **3.79× fewer transport transactions**. Real speed-up not yet physically measured.
- If source files are damaged, device firmware identity differs, any header is corrupt, or supported read service is missing: STOP with a meaningful error. Zero physical write actions exist in Quick Compare.
- `companion/bboy_beta132_quick_ui.py` adds **Quick Compare (read-only)** to the COMPLETE Companion Restore Sounds tab, preserving portable export and all existing workflows. It labels the result **QUICK CHECK** rather than falsely claiming full double-read hardware verification. Changed samples/pads are displayed, but this output alone cannot authorize writes.
- **Restore Profile is deliberately UNCHANGED**. It still executes the original Beta1.3.0 `preview_connected` full double-read and `execute` prior-bank double-read saved backup and physical HOME+SELECT gated CRC/readback sender. The quick path does not override `restore_profile` or `_run_physical`.
- `scripts/install_beta132_quick_compare_companion.py` clones complete installed **B-Boy Companion Beta 1.3.1 Portable Profiles FM816.app** into NEW separate **B-Boy Companion Beta 1.3.2 Quick Compare FM816.app**, replacing only UI import/title and adding two read-only modules. Original physical A/B/C, DX7, drum writers, library backups, projects and portable export are preserved byte-for-byte.

Tests: `tests/beta124/test_beta132_quick_compare.py` simulates all unchanged, changed sample/DX7 and single physical pad #02 via real CRC-neutral BN25 target, corrupt header refusal, wrong physical firmware and damaged profile fail-before-USB, no hardware write opcodes, exact 7,712 READ count versus prior 29,248, and separate full Mac app clone.

## Owner Mac test: ONLY READ-ONLY

Install the current complete 1.3.1 first if absent; its installer clones the already working 1.3.0. Then install the separate complete 1.3.2:

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git pull --ff-only origin feature/beta124-drum-swap
python3 -m unittest discover -s tests/beta124 -v

# Run these 1.3.1 steps ONLY if 1.3.1 is not installed yet:
python3 scripts/install_beta131_portable_profiles_companion.py --check
python3 scripts/install_beta131_portable_profiles_companion.py --install
python3 scripts/install_beta131_portable_profiles_companion.py --check

python3 scripts/install_beta132_quick_compare_companion.py --check
python3 scripts/install_beta132_quick_compare_companion.py --install
python3 scripts/install_beta132_quick_compare_companion.py --check

open "$HOME/Applications/B-Boy Companion Beta 1.3.2 Quick Compare FM816.app"
```

From Restore Sounds, select existing Main backup, click **Quick Compare (read-only)** and check whether the output says **QUICK CHECK: No sound differences detected**. Do not click Restore Profile for performance testing. The 1.3.2 installer makes NO hardware/MIDI/firmware changes.

## Further speed-up (requires NEXT firmware)

A genuine near-instant comparison for all sounds will need **device-side read-only bank digests**: firmware computes and reports hashes/CRCs for A/B/C, DX7+Bass and each logical drum pad (plus capability/build ID), requiring a handful of small USB messages rather than thousands of 32-byte reads. This should be part of the planned future versioned logical-pad sound protocol and must be validated on the device. FM816 does not currently expose this feature, so never claim a one-message full profile comparison.

For restore after any physical write, keep independent full readback and power-loss safety/compatibility checks; a quick checksum comparison never replaces those.

## 12 November 2026 — OWNER MAC: Quick Compare + portable archive verifier PASS

Owner provided a screenshot of the actual full **B-BOY // THE CRATE · Companion 1.3.2 · FM-1_816** on macOS, showing:

- Restore Sounds selected **Main** verified live snapshot `20261111T104256151366Z`.
- Real-device **Quick Compare (read-only)** completed with **`QUICK CHECK: No sound differences detected (quick read-only check).`** The on-screen reminder explicitly preserves full physical double-read before Restore Profile writes.
- **Verify a portable profile** reported **`Portable file hashes, 16 WAVs and audio labels VERIFIED.`**
- The same verifier reported **`FM816 content check: READY_FOR_VERIFIED_FIRMWARE_ADAPTER.`** and **`No firmware-specific physical restore was authorized.`**

These are two distinct confirmations: the live FM816's content fingerprints match the selected saved snapshot, and an exported portable sound-content folder passes its local archive/content verification. **No timing was recorded**, so the real-world improvement factor beyond the owner's prior subjective "much faster" observation must not be invented. Drum audio sectors were **not** all reread by Quick Compare; metadata CRC32 equality is not equivalent to fresh whole-bank physical readback.

**Still pending:** a physical all-in-one Restore Profile regression involving intentionally changed sounds; independent portable-to-different-firmware conversion and transfer; proof of interrupted-write recovery. Do not perform a deliberate write just to prove a backup; maintain the working FM816 hardware and existing archives. This screenshot is a read-only Mac checkpoint, not a new FWSC or a firmware flash approval.

**Next safe engineering step:** `python3 scripts/beta134_fm816_resource_report.py` for existing pinned code/RAM and sector-ownership measurements, followed (when available) by a locally generated FM816 native JieLi link report and **read-only** resource comparison. The no-argument report does not read live device RAM, sample contents, or unknown OEM sectors.
