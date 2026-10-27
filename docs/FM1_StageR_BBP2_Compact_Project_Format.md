# FM-1 B-Boy Stage R — lossless compact song records (BBP2)

## Why this exists

The FM-1 currently saves BBP1 projects of up to 7,616 bytes; the BBP1
*song record* does **not** embed the A/B/C loop audio, the 50 DX7 factory
patches or the 16 drum sample payloads. A desktop `.bboyproj` ZIP may
optionally include audio bank files alongside `song.bbp1` for portability. BBP1 stores musical events, chop pointers, currently
edited FM/bass parameters, BPM, mixer/FX settings, and the audio bank SHA-256
identity. Empty sequencer slots and some fixed arrays occupy record bytes.

Stage R changes **only how BBP1 bytes are stored**. It is a lossless section-
aware BBP2 compression format: any BBP2 record decompresses to an identical,
CRC-authenticated legacy BBP1 project. No musical feature, timing, sample
precision, note resolution, or bank reference is changed. The existing 7-/8-
section BBP1 USB protocol, Companion v0.14.32 `.bboyproj` files and old saved
projects are unchanged.

## Binary format

BBP2 header (56 bytes) holds the BBP1 record length, generation, original
BBP1 CRC32, original 32-byte project bank identity, and section count.
Each original BBP1 section has a new 8-byte descriptor: tag, original length,
compressed length, codec method, reserved. The original TLV value is encoded
using the best of:

- RAW data (used when no compression wins)
- Sparse map: a bit per original byte, with values for nonzero positions
- RLE: literal runs, repeated-byte runs, and zero runs

No value is discarded; a zero can be meaningful and is faithfully restored.
The compact record itself is verified by reconstructing the canonical BBP1
and checking its original CRC32 and bank identity. New/unknown methods or
malformed lengths are refused.

`bbp2_best()` falls back to **exact BBP1** when compression is not smaller.
`bbp2_restore()` accepts both BBP1 and BBP2, so both can coexist in a future
VM journal. The codec requires distinct input/output buffers (no aliasing).
**Firmware storage integration must plan buffering**: the FM-1 has only 4.8KB
unallocated static RAM after Lean50; do NOT casually allocate another 7616B
project buffer. `bbp2_encode_sections()` is now implemented and tested. It
encodes *directly* from the existing Stage D section buffers to the project
record buffer, computing the canonical legacy BBP1 CRC without materialising
an extra BBP1 record. It explicitly refuses compression when bigger than BBP1,
letting the caller use the existing `bb71_encode()` fallback. `bbp2_decode()`
currently requires distinct input/output buffers: the next firmware adapter
must decode into vetted per-section scratch/storage before state commit, without
adding a second full project allocation.

## Build and measure

```bash
cd ~/Documents/GitHub/fm1-pocket-sampler
unzip -o ~/Downloads/FM1_BBoy_StageR_BBP2_Compact_Saving_SOURCE.zip
bash ./scripts/run-stageR-bbp2-macos.sh
python3 ./scripts/report-stageR-bbp2.py --project ~/path/to/beat.bboyproj
```

Leave off `--project` to just see help. It reads only `song.bbp1` from the
archive and NEVER extracts bank audio, overwrites files or touches hardware.
Share **only the byte-size results** if desired; project/audio data stay local.

## Evidence and limitations

Native C project encoder/decoder, including direct-from-sections save path,
tested with Clang C11, freestanding -Os, -Werror -Wconversion and ASan/UBSan.
Host Clang -Os object text size was 5,347 bytes, zero data/BSS and zero
unresolved runtime functions; actual JieLi linked size is not yet measured. Synthetic sample test sizes are NOT
representative measurements of users' own projects. A dense project can save
0%, and a real project may have many `0xFF` empty flags that RLE compresses.
There is **no worst-case reduction guarantee**. Maximum BBP1 sizes and the
ability to represent all 512 drum hits/256 FM printed events/256 bass printed
events are unchanged.

Stage Q flash report: vendor VM partition `0x93000..0xE9000` contains only
148 non-erased bytes (1 of 86 sectors). That proves *occupancy only*. This
source grants no user VM keys, syscfg callback approval, capacity, update
retention, or erase rights; nor does it access the instrument.

Bank SHA in existing BBP1 is a **legacy bank identity** and is preserved.
Stage Q separately authenticates the actual installed sample-bank hash in its
journal metadata. Keep these semantics separate to avoid breaking older songs.

This is a working codec, **not FM-1_787 firmware**. The currently installed
FM-1_785 stays untouched. Before linking into FM-1_787, design the in-place/
section-scratch-memory adapter and independent linked RAM+flash checks, then
resolve VM keyspace ownership and update retention. Never enable raw NOR
writes because empty sectors are visible in a dump.
