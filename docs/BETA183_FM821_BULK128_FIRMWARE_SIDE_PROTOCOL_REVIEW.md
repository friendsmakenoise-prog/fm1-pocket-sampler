# B183 — FM821 firmware-side BULK READ128 transport (REVIEW-ONLY / NO FWSC)

## Why polling has reached its limit

Owner-authorised new firmware transfer protocol, 24 Nov 2026. Their real B182
verified sound backup (all banks and BBD1 double-read, no retries) reported:

| Owner test | B181 | B182 |
|---|---:|---:|
| A/B/C | 26.1/26.2/26.0s | 26.3/26.2/26.2s |
| DX7+Bass | 3.9s | 3.9s |
| BBD1 drum 56 sectors | **82.6s** | **81.0s** |
| Total full sounds | 164.9s | **163.8s** |
| Drum idle host polling | 2ms | 1ms |
| Drum empty polls | 31,839 | **61,476** |
| Drum mean ACK wait | 5.662ms | **5.543ms** |
| Drum retries | 0 | **0** |

Going from 2ms to 1ms only improved drum time 1.6s and full capture 1.1s.
It roughly doubled empty polls. It does **not** justify simply spinning
the Mac faster. All prior verified B179/B180/B181/B182 sound banks remain
safe and unaffected by the B183 work.

## Protocol B183: separate READ-ONLY 0x07 namespace

**Critical B183 audit correction:** the first offline prototype mistakenly used
`0x06`, which **collides with the already linked B174/B170 USB restore-
authorisation lease**. A host-only 753-test PASS did not detect that
namespace conflict. Firmware/Companion/test code has been migrated to
candidate `0x07`, and the exact existing B174 restore-authorisation C
source is now SHA-pinned alongside 0x05. **Full linked B176 C/ELF
namespace inventory is still needed to prove 0x07 is truly unused; do
not assume a candidate is free simply because separate service sources
are not obviously referencing it.** No physical FM-1 was contacted.


**Never change existing FM821's 0x05 drum wire, physical restore lease,
NOR write rules, BBD1 layout or legacy profile archive.** The new wire
is independent and opt-in only upon successful CAPS handshake.

### 7-bit MIDI SysEx request, F0/F7 stripped by existing OTA frame getter

Exact **12-byte request data**, no payload:

| Offset | Value |
|---|---|
| 0..3 | 7D 42 42 **07** (new namespace; 06 is existing restore lease) |
| 4 | **20 CAPS** or **27 READ128** only |
| 5..6 | nonzero 14-bit nonce, 7-bit little endian |
| 7 | physical sector **0..55**, CAPS must use zero |
| 8..9 | block index **0..31**, CAPS must use zero |
| 10 | data length **00** (NO write payload permitted) |
| 11 | 7-bit checksum, total request sum modulo 128 = 127 |

Unknown op, nonzero request data, wrong length, CRC, nonce, index, sector,
idle/flash gate or out-of-BBD1 address cannot access NOR memory. Separate
\`b183_read_backend\` only has a \`read\` function; it has no erase/program
capability or physical owner-authorisation bypass. The native adapter calls
the existing \`b126_flash_read\` **four times at exactly 32 bytes** per
accepted 128-byte read, retaining old IRQ guard, range/flash checks and
watchdog pacing.

### ACK

The response has F0 7D 42 42 07 60, op, nonce, sector, index, status and
the original checksum/F7. CAPS response is 15 framed bytes. Successful
READ128 response is **271 framed bytes** (269 SysEx data bytes):

- 128 physical encrypted NOR bytes at sector*4096 + block*128
- Original nibble encoding: two 7-bit-safe 0..15 bytes per raw data byte
- 7-bit checksum, 0x60 ACK
- \`CAPS\` required before any READ128 on future firmware; no old FM821
  fallback silently substituted for an unsupported new service

Every address is within \`0x5A000..0x91FFF\`; full BBD1 56*4096=229,376B
per pass. All 56 sectors are physically double-read, compared, then
decrypted with existing JLFS/JieLi flash keystream and checked as all
**16 pads/BN25/BBD1**. This is lossless; neither sector omission nor
header-only shortcuts are allowed.

| 0x05 current vs 0x07 proposed | Existing | B183 design |
|---|---:|---:|
| Physical raw bytes per response | 32 | 128 |
| Requests per 4KiB physical sector | 128 | 32 |
| Total requests per 2-pass 56-sector backup | **14,336** | **3,584** |
| Reduction in request/reply transactions | — | **75%** |
| Total raw payload, both passes | 458,752B | 458,752B |
| Successful framed SysEx ACK length | 79B | **271B** |

**75% fewer requests DOES NOT imply a 75% faster drum transfer.** USB
MIDI packetisation, OTA write/send scheduling, 271B response fragmentation
and MCU NOR reads could dominate; no B183 physical speed is measured.

### Created sources

- \`hardware/ac791n/project/beta183_drum_bulk_read_core.h\`: pure C99
  host-compilable 0x07 read-only service; bounded memory, no HAL/write entry.
- \`hardware/ac791n/project/beta183_drum_bulk_native_review.inc\`:
  actual FM821 successor USB/NOR read bridge using four existing
  \`b126_flash_read\` calls per 128B; NOT included in existing builds.
  Compiler \`#error\` gates **B183_NATIVE_TX_271_AUDITED** and
  **B183_EXISTING_B126_HAL_AUDITED** are deliberately unmet; the correct
  native generated USB dispatcher also must call new \`b183_usb_service()\`
  before the unchanged \`b126_usb_service()\`.
- \`companion/bboy_beta183_drum_bulk_wire.py\`: independent 0x07-only
  request/response encoder, strict reply validation, no MIDI/device access.
- \`companion/bboy_beta183_drum_bulk_read.py\`: injection-only host
  adapter, CAPS, nonce, stale-ACK filter, checksum, 4s×2 bounded retries,
  full 56-sector double read and all 16-pad checks. **No real device-open
  method**, preventing accidental unsupported commands to FM-1_821.
- \`tests/beta124/fixtures/beta183_bulk_core_harness.c\` + Python tests:
  portable C99 compile on host + 3,584 complete READ128 commands,
  corruption/out-of-range/write-opcode refusal and virtual-MIDI full
  encrypted BBD1-to-16-pad reconstruction.
- \`scripts/beta183_fm821_bulk_read_native_review.py\`: non-flashable
  pinned original 0x05 service source integrity check and native flash/RAM
  hard-budget audit; no FWSC, no USB, no installer.

## Critical FM821 native link budget

Independent prior B176 source/native audit gave:

- B176 **actual linked app** = **347,152 bytes**, starts at 0x4120.
- Physical custom BBD1 bank begins at **0x5A000**.
- Linked code-to-BBD1 gap **4,816 bytes**.
- Absolute safety reserve **4,096 bytes**.
- **Only 720 bytes app growth available** before we would violate the
  previously enforced minimum gap (without deliberate space harvest).
- Static RAM originally **10,592 bytes free**, required minimum 3,072.
- C99 source compiling on desktop does not prove linked native binary size,
  static RAM, user ROM / XIP boot CRC or real flash/SysEx transport.

This large firmware-side feature may require **removing/replacing existing
unused code**, rather than just appending a new service. No arbitrary
B177 ROM-light substitution: B177's app-tail recovery/provisioning remains
unproven and is **DO NOT FLASH**.

## Blockers before creating any flashable FWSC

1. Prove the **actual OTA/USB MIDI TX implementation can deliver the entire
   271-byte framed SysEx response**, not merely the currently established
   79-byte message, across the owner's Mac CoreMIDI input. The 271B output
   likely spans multiple USB-MIDI packets. Check native output buffer,
   packet queue and whether \`ota_wire_send\` copies or retains the stack
   buffer after return.
2. Obtain/inspect the **exact generated FM821 B176/current native C+ELF
   review sources** and evidence of which B174/B126 code is linked; the
   baseline repo cannot reconstruct all the latest linked owner code from
   baseline sources alone. Insert B183 service in **new review source**
   after old HAL and link hook in the native dispatcher; never overwrite
   the installed firmware, original app, or BBD1 tail.
3. Compile/link for actual Jieli architecture and verify **BBD1 gap >=4096B**,
   **free RAM >=3072B**, unwind/stack budget, SysEx TX capacity and original
   audio FMUS/LED timing. Refuse an oversized linked app. Keep B170/B174
   restore leases, project journal, samples/FX, original 0x03/0x04/0x05
   byte-for-byte unchanged.
4. Verify boot/cold-start/power-cycle, original physical BBD1 checksums,
   BN25 and exact 16-pad custom kit backup, and devise a **proven independent
   recovery route** for this owner's NONSTANDARD bootloader. Earlier
   M-Flasher method does not work. An app-level USB service cannot rescue a
   unit that stops booting.
5. Only after the above can we create a **REVIEW-ONLY, DO NOT FLASH** native
   package for independent audit; flashable release would require a new
   explicit recovery/approval gate. No B183 FWSC or new Complete Companion
   install is generated by this PR.

## Offline model and tests (no Mac app/device changes)

\`\`\`bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git fetch origin
git switch --track origin/feature/fm821-b183-bulk-drum-read-protocol-review
python3 -m unittest discover -s tests/beta124 -p 'test_beta183*.py' -q
python3 scripts/beta183_fm821_bulk_read_native_review.py --model
\`\`\`

If branch already exists, use \`git switch feature/fm821-b183-bulk-drum-read-protocol-review\`
and \`git pull --ff-only origin feature/fm821-b183-bulk-drum-read-protocol-review\`.

This currently ends at **source review only**. It DOES NOT make any
firmware safe to flash. Your existing verified B182 snapshot and working
1.3.15 Complete Companion remain the fallback.

Once B183 firmware-side capacity is proven, extend the same capability-
negotiated block read design to existing A/B/C and DX7+Bass, preserving
A/B/C and BK11 checksum and dual-read semantics. The next firmware piano-
roll UI work remains independently tracked as GitHub issue #51.


## B183 next stage (25 Nov 2026): owner-linked B176 native USB/TX forensics

Source checks uncovered that B170/B174 **already handles USB namespace 0x06**.
B183 is now **candidate namespace 0x07**, with exact B174 USB06
lease service source SHA pinned by
\`scripts/beta183_fm821_bulk_read_native_review.py\`.
The native service MUST NOT replace or alter any 0x06 restore consent
service; 0x07 will be treated as *provisional* until all actual linked
B176 C dispatch and vendor libraries are audited.

New \`scripts/beta183_owner_b176_ota_tx_audit.py\` reopens the **original
owner-native B176 ZIP**, authenticates it through the earlier independent
B178 four-member SHA/App/ELF/4096B-gap gates, then examines the generated
native C for:

- Actual \`b170_usb_service()\` and \`b126_usb_service()\` coexistence.
- Existing requests that dispatch on raw SysEx namespace 0x07.
- Full C definitions of \`ota_wire_send\`, \`ota_frame_get\` and
  \`ota_frame_done\`, with bounded read-only excerpts. If OTA TX is
  implemented only in a linked library, this deliberately reports
  zero source definitions and **does not infer 271B support**.
- All real \`frame[3]\` checks. A 0x07 collision immediately STOPs.
  No visible 0x07 C dispatch still does NOT prove vendor/ROM reserve.
- All original source/app SHA, linked ELF and RAM/gap checks from B178
  are preserved. No ZIP modification, no extraction, no firmware build.

Your Mac can run the new read-only check against any existing owner B176
native review ZIP stored in the repo's known
\`hardware/ac791n/build/beta176_fm821_snapshot_cold_review/source-*/\`
location or \`~/Downloads\`:

\`\`\`bash
cd "$HOME/Documents/GitHub/fm1-pocket-sampler"
git pull --ff-only origin feature/fm821-b183-bulk-drum-read-protocol-review
python3 -m unittest discover -s tests/beta124 \
  -p 'test_beta183*.py' -q
python3 scripts/beta183_fm821_bulk_read_native_review.py --model
python3 scripts/beta183_owner_b176_ota_tx_audit.py --discover
\`\`\`

If the original B176 ZIP was moved, supply its exact saved path:

\`\`\`bash
python3 scripts/beta183_owner_b176_ota_tx_audit.py \
  --native-b176 "/path/to/Beta176_FM821_Snapshot_Native_Link_REVIEW_ONLY.zip"
\`\`\`

**IMPORTANT:** The native source scanner is a fact-gathering step, not
permission to flash. Its report intentionally always says
\`native_271_byte_TX_proven=false\` and
\`candidate_0x07_dispatch_collision_free_proven=false\` until
independent linked/native capacity and recovery verification. The original
FM821 and all B182 backups remain untouched. B177 **DO NOT FLASH**.
