# B181 — FM821 A/B/C READ-ONLY speed review and drum bottleneck diagnosis

## Owner's real B180 benchmark (24 November 2026)

A real FM-1_821 backup on complete Mac Companion **1.3.13 B180** finished in **196.4 seconds** with verified bank/archive CRCs and all A/B/C, DX7+Bass, and 56 physical BBD1 drum sectors double-read.

| Bank | Time | Total double-read data | 32-B read ACKs | Effective payload |
|---|---:|---:|---:|---:|
| Sample A | 36.5 s | 153,600 B | 4,800 | 4.21 kB/s |
| Sample B | 36.6 s | 153,600 B | 4,800 | 4.20 kB/s |
| Sample C | 36.7 s | 153,600 B | 4,800 | 4.19 kB/s |
| DX7+Bass | 4.0 s | 16,384 B | 512 | 4.10 kB/s |
| BBD1 drums | 82.5 s | 458,752 B | 14,336 | 5.56 kB/s |
| **All banks** | **196.4 s** | **935,936 B** | **29,248** | **4.77 kB/s** |

Source timing screen: **mean drum reply wait 5.651ms** (2ms host idle polling). `14336 × 5.651ms = 81.0s`, i.e. ~98% of the measured 82.5-second BBD1 phase is occupied waiting on request→reply. This is **not evidence that all the wait is the host sleep**: controller scheduling, MIDI/USB transport, NOR fetch and callback scheduling contribute to the observed time.

Three samples alone total **109.8s** and account for **55.9%** of the backup. B180 already reduced the drum **0x05** host polling from 6ms to 2ms but **never touched 0x03 sample polling**. B179 had no numeric timing, so **no verified B179→B180 speedup percentage**.

## B181 source implementation

- `companion/bboy_beta181_fm821_abc_readonly.py` uses the existing known-good read-only BBX2 0x03 service with only **READ_BEGIN (0x26), READ (0x27), READ_END (0x28)**. The allowlist specifically prohibits CAPS, BEGIN, DATA, VERIFY, COMMIT, ABORT, and the beta100 write-only 0x29/0x2A extension. Exact unchanged 32-byte READ frame and 77-byte nibble-encoded ACK; original `bboy_onecopy_wire.parse_ack` verifies slot/nonce/index/status/CRC. A matching corrupt ACK STOPs; unrelated stale sessions are skipped; 3s per READ, up to two retries; original 12s READ_BEGIN and 10s READ_END preserved.
- Changes **read-only host empty-poll sleep from 6ms to 2ms** for physical Sample A/B/C. The original, shared and physical-write-capable `companion/beta100_sample_swap.py` is **never changed**.
- Retains **2,400×32-byte READs per slot per pass**, two complete physical reads per slot, byte-for-byte full-image comparison, and hardware `READ_END` checksum verification. Existing B179/B180 DX7+Bass and B180 56-sector drum readers (already 2ms host polling) remain unchanged.
- Appends numeric-only `b181_sample_0x03` per-slot ACK metrics to the existing B180 `b180_read_performance.json` format. Metrics include accepted chunk count, mean elapsed READ reply wait, total empty polls, retries, BEGIN/END replies and number of 2 full physical reads. No sample bytes, MIDI events or user project details are logged.
- All **seven original sound files, encrypted and decrypted BBD1, and full BN25/BK11/BBS1 archive CRC validation** still use the same B179/B180 writer and verifier. Existing B179 and B180 backups remain compatible and untouched.
- `companion/bboy_beta181_fm821_backup_ui.py` subclasses B180's complete RecoveryPanel. A separate **B181 timed A/B/C backup — READ ONLY** button appears within the same full Companion Backup/Restore page. The existing Quick Compare, Restore, project tools, editor and current physical writers are inherited unchanged.
- `scripts/install_beta181_fm821_complete_companion_v1314.py` clones exactly the owner's **signed working complete B180 1.3.13** to a NEW non-overwriting **1.3.14** app. Requires original B180 source modules, FM821 identity, pinned current/historical FWSC resources, early bytecode-write suppression, signed native Mac host, pre-sign executable byte equality and post-sign strict deep codesign. Adds only two B181 read-only modules and one RecoveryPanel import. Removes only staged-copy .pyc caches; the original 1.3.13 app, backups and FM821 hardware remain untouched.

### Modeled potential, not a claim

6ms→2ms saves **4ms per empty poll**. If, and only if, each of the 4,800 sample replies had exactly one empty poll, this could save `19.2s per slot` (~57.6s for A/B/C) and yield roughly **138.8s total** from the owner's current 196.4s baseline, all else equal. More/fewer empty polls, native scheduling and firmware response time may make the actual change quite different. Only hardware measurement and verified double-read archive can establish it.

## Why drums still take 82.5s

Installed FM821 `0x05` service in `hardware/ac791n/project/beta126_drum_wire_core.h` accepts **only 32 bytes per READ**, sector index **0..127**, 56 sectors of 4,096 bytes; one reply per chunk. The B180/B181 host already polls every **2ms** after empty calls. Approximately 81.0s of the 82.5s read phase appears as per-reply wait; Python decrypt, CRC and packaging are not major costs at that stage.

Three options, ranked by safety:

1. **No firmware change, review only:** use B180's existing `b180_read_performance.json` counters `drum_0x05_ack_stats.empty_polls`, `retries`, `observed_reply_wait_seconds` to determine how much host sleep remains. A later 2ms→1ms trial is possible if data justify it; no busy-spin/no unbounded polling because audio/UI performance and Mac CPU must stay healthy. Maximum illustrative reduction from exactly one empty poll per reply is **14.336s**, not guaranteed.
2. **Protocol design, no firmware flash:** an optional future 0x05 bulk-sector read or stream mode could reduce the **14,336 round trips**, e.g. 8×32-byte payload per reply reduces requests to 1,792 at the same data volume. However the installed receiver and its SysEx payload buffer do **not** support this, so it is purely research; controller packet limits and per-frame pacing need separate review.
3. **Recovery-gated firmware pilot:** Only consider changing drum 0x05 firmware after independent full-flash rescue/provisioning exists for the owner's nonstandard bootloader and CRC-sensitive app-tail BBD1. **B177 ROM-light DO NOT FLASH**; B181 builds no FWSC.

Do **not** skip drum sectors or reduce double-read checks just to shorten the backup. Header-only comparisons are useful for **Quick Compare**, not as a verified replacement for a full sound-bank backup.

## Tests and owner workflow

Host-only B181 tests cover valid/foreign/corrupt ACKs, strict read-only opcode guard, stale/wrong session, timeout and bounded retries, missing bank, 2,400×2 reads, all 7 inherited backup files, 16-pad decrypt and CRC, per-bank timings and separate full Mac app clone integrity. CI must pass before offering the Mac review commands.

After successful offline checks, on Mac:

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git fetch origin
git switch --track origin/feature/fm821-b181-abc-readonly-speed-review
# If it already exists: git switch feature/fm821-b181-abc-readonly-speed-review
# and git pull --ff-only origin feature/fm821-b181-abc-readonly-speed-review
python3 -m unittest discover -s tests/beta124 -p 'test_beta181*.py' -q
python3 scripts/install_beta181_fm821_complete_companion_v1314.py --preflight
```

If and only if the owner reports successful Mac preflight, install **new complete 1.3.14** app without touching hardware:

```bash
python3 scripts/install_beta181_fm821_complete_companion_v1314.py --install
```

Then inspect the GUI before **explicit** owner choice to start a physical B181 READ ONLY backup into a new folder. If anything STOPs, return to working B180 1.3.13; keep the B179 and B180 verified original backups.

**Stage: DRAFT, no B181 hardware benchmark, no firmware/bootloader access, B177 DO NOT FLASH.**


## New B181 offline drum timing analyser — no hardware test required

`scripts/beta181_b180_drum_timing_offline.py` reads the **numeric-only** `b180_read_performance.json` generated by the owner-verified B180 1.3.13 backup. It checks the exact FM821 B180 schema/identity/read-only flags, confirms all 14,336 drum replies and 458,752 double-read drum bytes, and reports the original empty-poll and retry counts, requested 2ms host sleep time and a **fixed-poll-count-only** theoretical 1ms alternative. The file remains byte-identical. Neither this script nor its tests require the physical FM-1 or access to audio.

```bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
find "$HOME/Documents/B-Boy Backups" -type f -name 'b180_read_performance.json' -print
# Choose the matching file from your successful B180 1.3.13 Main snapshot:
python3 scripts/beta181_b180_drum_timing_offline.py \
  --timing-json "/absolute/path/to/your/b180_read_performance.json"
```

The script does not assume that OS sleep is exactly its requested duration; it uses `empty_polls * 0.002` as requested host sleep and `empty_polls * 0.001` as the hypothetical reduction **if the poll count remained fixed**. That reduction is NOT guaranteed, and the experiment should be postponed until source/performance results justify another hardware run. This metric avoids another three-minute physical backup merely to estimate the possible benefit.

No FLASH / firmware / bootloader change is permitted by B181. The separate piano-roll UI feature is tracked in issue #51 and original Companion duplicate panel/window-title refinements in #52.


## Owner B181 1.3.14 Mac preflight STOP and guarded fix (24 Nov 2026)

Owner ran B181 branch, **22/22 local B181 tests PASS** and a read-only B180 drum timing analysis. The *real* B180 capture result from the user's source JSON is:

- **31,710 empty CoreMIDI polls**, **0 retries**, **14,336 × 32-B drum data replies**, **458,752 B double-read payload**
- Requested \`31710 × 0.002 = 63.42s\` 2ms idle sleeps, within **82.5462s** full drum phase
- Observed reply-wait sum **81.0196s**, average **5.651ms**
- A purely hypothetical 1ms host poll alternative would change requested sleep by **31.71s if empty-poll count stays identical**. The OS's scheduling and changed poll count may make a real experiment substantially different. It is NOT a guaranteed speedup or an approved reason to busy-spin.
- A second, DIFFERENT synthetic **test fixture's** 16.0-second number also appeared during unit test output. Do not confuse that fixture with the actual hardware's 31.71-second model.

Mac B181 \`--preflight\` STOPped **before install** because the already opened working **Complete Companion 1.3.13 B180** failed Apple's \`codesign --verify --deep --strict\` with \`a sealed resource is missing or invalid\`. The owner's first complete sound backup on this app was already successful and verified, but this signature failure's precise resource cause is **unconfirmed** until the new diagnostic runs. It must NOT be bypassed solely because earlier 1.3.12 had legitimate signed Python cache drift.

### Correction committed to B181 source

- \`scripts/beta181_mac_b180_parent_seal_diagnostic.py\`: independently inspect exact signed **1.3.13 B180** Info.plist/bundle ID, native Mach-O, established runtime layout, all original B180 source/retained FWSC integrity before any signing decision.
- Prefer normal **full strict macOS signature**. If it fails, require \`codesign --verify --deep --strict --ignore-resources\` PASS for the **original signed native executable and metadata**, then independently compare every unchanged non-cache resource's actual SHA-256 against the ORIGINAL signed CodeResources \`files2[].hash2\`. Accept only proven \`Resources/.../__pycache__/*.pyc\` drift; any new/unsealed \`.py\`, \`.fwsc\`, mutated .py, changed sealed data, symlink, native failure or unexplained signature mismatch **STOPs**. Reuses the established B180 audit rather than weakening the gate.
- The B181 \`scripts/install_beta181_fm821_complete_companion_v1314.py\` preflight now calls this 1.3.13-specific diagnostic and reports **full parent seal valid** versus **signed native + cache-only non-cache seal valid**, preserving existing exact B180 sound-reader/firmware checks.
- Only after a successful real owner Mac preflight, the existing installer creates a **NEW 1.3.14** clone. It clears .pyc files ONLY in the staged copy, leaving B180 1.3.13 untouched; original native executable remains byte-exact before signing and complete NEW app must pass Apple's full \`--deep --strict\` signature before publishing.
- Synthetic tests simulate changed/extra .pyc acceptance, full signature, signed code tampering, changed firmware resource, extra unsealed Python, wrong app version, invalid signer, incorrect runtime location, and confirm original bundle unchanged. This does NOT claim an actual Mac 1.3.13 pass until the owner runs it.

### Owner's next command — diagnosis and preflight only

\`\`\`bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git status --short --branch
git pull --ff-only origin feature/fm821-b181-abc-readonly-speed-review
python3 -m unittest discover -s tests/beta124 -p 'test_beta181*.py' -q
python3 scripts/beta181_mac_b180_parent_seal_diagnostic.py
python3 scripts/install_beta181_fm821_complete_companion_v1314.py --preflight
\`\`\`

**STOP on either diagnostic failure.** No manual codesign, original-app cache deletion, firmware flash or another full sound backup for this check. Source-only tests cannot prove the owner's real native seal or performance improvement.

B177 remains **DO NOT FLASH**, real rescue from this owner's nonstandard bootloader not established. Synth/Bass piano-roll firmware UI roadmap remains separately at issue #51.


## Owner 1.3.14 actual READ complete but success popup missing — verified UI constant bug (24 Nov 2026)

Owner opened separately signed complete **B181 1.3.14 FM821** Mac app, selected the B181-specific backup library **\`~/Documents/B-Boy Backups/profiles/B181 timed Backup\`**, and ran the B181 A/B/C read-only capture. The screenshot after transfer shows:

\`Readback verified: 61/61 | elapsed 165s | B181 READ ONLY\`

There was **no timing summary popup** (unlike B180). This is NOT itself a fully audited final snapshot; no on-disk timing JSON was uploaded. The last progress stage was reached and the UI controls appear enabled.

**Deterministic host-code root cause:** B181 \`companion/bboy_beta181_fm821_backup_ui.py\` \`fm821_poll()\` calls:

\`folder/profile.REPORT_FILE\`

inside the **\`kind=="saved"\`** branch, after clearing \`fm821_busy\` and bank transfer flags. But the original B181 \`companion/bboy_beta181_fm821_abc_readonly.py\` lacked \`REPORT_FILE\`, which was defined only by its B180 parent backend \`previous.REPORT_FILE\`. Python therefore raises \`AttributeError: module ... has no attribute 'REPORT_FILE'\` while formatting the VERIFIED dialog. Old code caught only \`queue.Empty\`, so it neither displayed the popup nor scheduled the next poll. This perfectly explains final progress text staying on screen; it does **not** imply a corrupted or missing sound archive. The worker queues a \`saved\` event **only after** \`profile.save_snapshot\` and \`profile.verify_snapshot\` succeed. Still, independently re-open actual on-disk snapshot before calling it verified.

**Source correction committed to B181 branch:**

- \`REPORT_FILE=previous.REPORT_FILE\` exports the same original \`b180_read_performance.json\` filename and avoids any new write or archive format change.
- \`fm821_poll()\` now catches unanticipated UI summary errors and continues its periodic polling, displaying an explicit read-only offline-verification instruction rather than silently freezing.
- New host-only regression \`tests/beta124/test_beta181_completion_summary.py\` simulates the exact 61/61 progress followed by a verified \`saved\` event, requires the complete timing popup and status update, and checks that malformed message data shows an error **without** freezing the event loop.
- **NEW read-only script** \`scripts/beta181_fm821_readonly_saved_timing_summary.py\` locates the latest snapshot under the owner-selected **B181** FM821 library, invokes the unchanged strict **\`b181.verify_snapshot\`** on **all seven existing bank files plus the timing sidecar**, then prints exact A/B/C, DX7+Bass, drum, overall durations, mean ACK latency, empty polls and retries. It does not contact USB, play notes, send restore or firmware, or modify the original archive. Dedicated tests verify source path selection, strict verification delegation, no PASS on validator error, and no file changes.

**The owner's ALREADY INSTALLED 1.3.14 app is still the original signed code and therefore still has the popup bug. Do NOT edit the .app package in-place because that breaks its macOS signature.** The source fix will take effect only in a future separately signed app clone. The offline script recovers the real numbers immediately without another 165-second transfer.

**Next owner commands — no MIDI, no device interaction:**

\`\`\`bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git pull --ff-only origin feature/fm821-b181-abc-readonly-speed-review
python3 -m unittest discover -s tests/beta124 -p 'test_beta181*.py' -q
python3 scripts/beta181_fm821_readonly_saved_timing_summary.py \
  --root "$HOME/Documents/B-Boy Backups/profiles/B181 timed Backup" \
  --profile Main
\`\`\`

**Do not rerun hardware backup** for a missing popup. If the verifier STOPs, collect the output and investigate actual snapshot, then optionally use original 1.3.13 B180 known-good app. B177 **DO NOT FLASH**.
