# B182 — FM821 one-millisecond DRUM read-only speed experiment

**Status:** Draft / review-only. Existing owner FM821 firmware and all B179/B180/B181
verified sound snapshots unchanged. **B177 ROM-light DO NOT FLASH.**
Original owner's nonstandard bootloader cannot currently be recovered by the
previous standard M-Flasher approach; no new on-device opcodes are approved.

## Source-grounded baseline — real owner's B181 archive, November 24, 2026

The owner completed **full verified FM821 B181 sound backup in 164.9s**, versus
**196.4s in B180** (16.0% improvement). B181 A/B/C each take
**26.1/26.2/26.0s**, DX7+Bass 3.9s and the **BBD1 drum data still takes 82.6s**.

| Drum metric | Real B181 owner measurement |
|---|---:|
| Original physical bank data | 56 × 4,096 = 229,376 bytes |
| Physical reads per full VERIFIED backup | Two complete reads |
| Original 0x05 protocol payload | 32 bytes per READ |
| Total accepted 0x05 data ACKs | **14,336** |
| Observed empty polls | **31,839** |
| Observed retries | **0** |
| Observed 0x05 reply wait average | **5.662 ms** |
| B181 drum wall time | **82.6 s** |
| B181 host idle poll sleep | **2 ms per empty poll** |
| Requested sleep at B181 poll count | **63.678 s** |
| Conditional 1ms requested sleep difference | **31.839 s** |

The conditional calculation assumes **the same number of empty polls** at 1ms,
which is **unlikely to hold exactly** because more frequent polling changes
the empty-poll count, Mac scheduling, CPU utilisation, transport pacing, and
device reply timing. **31.839 s is NOT a forecast of actual time saved.**
It is not proof that the device can read a 4KiB sector any faster.

## Why the whole BBD1 read is still slow

The installed \`hardware/ac791n/project/beta126_drum_wire_core.h\`
implements exactly one \`READ=0x27\` of **32 bytes** at one
\`sector\` (0..55) and one \`index\` (0..127) per request.
Each accepted response is parsed and verified by
\`companion/bboy_beta126_drum_wire.py\` (0x05 data nibble encoding,
13/77-byte acknowledgement, nonce/index/CRC).
No accepted bulk read, USB stream request or pipelining contract has been
proven in the owner's currently installed \`FM-1_821\`.

The Mac receives ~14,336 replies and spends ~81s waiting for them. The
remaining ~1.6s is not enough to explain the overall latency.
An order-of-magnitude reduction needs fewer request/reply round trips,
which would require new firmware and a recovery strategy.

## What B182 actually implements

1. \`companion/bboy_beta182_fm821_drum_readonly.py\`:
   **only original 0x05 CAPS/READ allowlisted**, 32-byte READ unchanged,
   nonce/sector/index/status/ACK length/CRC unchanged; 4s timeout and up to
   2 attempts; double-read every original physical sector; encrypted BBD1
   sector-by-sector identical; 16-pad BN25/BBD1 CRC/length validation intact.
   **Only host idle polling becomes 1ms instead of B180/B181's 2ms.**
2. Retains the owner-proven \`bboy_beta181_fm821_abc_readonly.py\` reader
   with 2ms A/B/C polling and the original 0x04 DX7+Bass reader unchanged.
3. Adds numeric-only \`b182_drum_0x05\` data to the existing B180
   \`b180_read_performance.json\` sidecar: accepted ACKs, empty polls, retries,
   actual reply latency and *requested* idle sleep. The original
   **seven-bank sound archive format, seven files, CRCs and SHA256 hashes**
   remain B179-compatible; strict B181 14,400 sample reply accounting and
   B182 14,336 drum reply accounting must both pass on restore/verify.
4. \`companion/bboy_beta182_fm821_backup_ui.py\` extends the exact existing
   B181 RecoveryPanel and **overrides** the READ-only backup button and
   **completion summary popup**. The owner's signed 1.3.14 B181 app was
   installed before B181's missing \`REPORT_FILE\` fix. B182 exports the
   filename from B180's stable ancestor **without depending on the
   missing B181 attribute**. This prevents the popup-only failure that
   affected the B181 hardware success.
5. \`scripts/beta182_mac_b181_parent_seal_diagnostic.py\`: authenticates the
   exact full **B181 1.3.14 signed app** using pinned git blobs for BOTH
   reviewed B181 source variants (pre- and post-popup fix), original
   pinned FM821/rollback firmware and source audit. Only if full signature
   fails: native code \`codesign --verify --deep --strict --ignore-resources\`
   PASS + every non-cache signed \`CodeResources\` SHA256 resource PASS and
   demonstrably **only \`__pycache__/*.pyc\` drift** may allow cloning.
   Anything else STOP. No deletion/resigning of the installed app.
6. \`scripts/install_beta182_fm821_complete_companion_v1315.py\` creates a
   **NEW separate fully signed COMPLETE Companion 1.3.15**:
   original B181 full app unmodified, all writer/project/editor/samples and
   inherited transport modules byte-exact, current/historical FWSC identical,
   original Mach-O executable byte-exact before signing, only new
   read-only B182 adapter + RecoveryPanel import, clone-only .pyc cleanup,
   entire new app Apple deep strict signature verified **before publish**.
   No firmware builds, no device contact by preflight/install.
7. Virtual USB and macOS signing tests cover 14,336 drum 32-byte replies
   and full 56-sector double read, corrupt/stale responses, timeout/retry,
   no write commands, old owner 1.3.14 popup source variants, original
   archived BBD1, complete app cloning and strict cache-only signed seal.

## Research-only: larger 0x05 chunks / fewer transactions

| Potential future payload size | Replies, both 56-sector passes | Relative requests |
|---|---:|---:|
| 32 bytes (current installed FM821) | 14,336 | 100% |
| 64 bytes (new protocol required) | 7,168 | 50% |
| 128 bytes (new protocol required) | 3,584 | 25% |
| 256 bytes (new protocol required) | 1,792 | 12.5% |
| Single 4KiB sector reply (hypothetical) | 112 | 0.8% |

Those are **arithmetic counts only**, not benchmarked throughput or
existing firmware capability. More than 32 bytes would exceed the current
B126 0x05 reply data and likely require changes to the MCU request parser,
RAM/USB MIDI SysEx buffers, scheduling and host response decoder. Could
increase audio glitch risk or memory use. Changing firmware can invalidate
JLFS app CRC and current bank/bootloader assumptions. **NOT AUTHORISED**
until a proven recovery path compatible with this owner's actual nonstandard
bootloader, including protection for custom BBD1 samples, is established.

## Mac preflight / no hardware access

After offline CI passes:

\`\`\`bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git fetch origin
git switch --track origin/feature/fm821-b182-drum-1ms-readonly-review
# If branch already exists: git switch feature/fm821-b182-drum-1ms-readonly-review
# and git pull --ff-only origin feature/fm821-b182-drum-1ms-readonly-review

python3 -m unittest discover -s tests/beta124 -p 'test_beta182*.py' -q
python3 scripts/beta182_mac_b181_parent_seal_diagnostic.py
python3 scripts/install_beta182_fm821_complete_companion_v1315.py --preflight
\`\`\`

If the Mac's real signature/cache audit and preflight PASS, install **only
the NEW 1.3.15 app**:

\`\`\`bash
python3 scripts/install_beta182_fm821_complete_companion_v1315.py --install
\`\`\`

Open the new GUI first, inspect existing Projects/Samples/Restore/Quick Compare
and **B182 timed 1ms DRUM backup — READ ONLY**. Only then manually choose
another full physical read-only snapshot into a NEW empty directory, preserving
B179/B180/B181 verified originals. If B182 stops or corrupts output, do NOT
retry restore/flash; use the already verified B181 archive and working app.

The physical **82.6s drum B181 benchmark is the baseline**. No B182
physical speedup is proven from offline tests. Never describe the 31.839s
conditional idle-sleep calculation as a forecast.

**Independent next firmware/UI track:** piano roll for Synth/Bass remains
planned in issue #51, and Companion title/duplicate backup panels in #52,
with B177 still blocked pending real boot recovery.
