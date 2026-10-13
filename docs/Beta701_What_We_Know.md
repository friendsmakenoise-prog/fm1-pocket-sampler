# Beta 7.0.1 evidence ledger

| Question | Evidence | Status |
|---|---|---|
| Does physical NOR read distinct programmed bytes? | Beta699 programmed controls `0x04000` and `0x05000` match package. | **Yes, at two tested locations.** |
| What does 0xA0000..0xDC000 currently read? | Two 960-page surveys with per-page FNV, 256/256 FF, addressing and continuity. | **All-FF reported.** |
| Did a real firmware update preserve *occupied* candidate-sector data? | Only before/after all-FF observations. A preserving updater and an erasing updater yield the same output. | **Unproven.** |
| Does the stock directory allocate the candidate to B-Boy? | Stock VM reservation `0x97000..0xED000` encloses candidate. | **No ownership transfer demonstrated.** |
| Can the stock FWSC back up live VM? | Its `flash.bin` ends at `0x93000`. | **No.** |
| Are general USB save/uploads or flash writes safe? | No vendor ownership evidence, rollback or power-fail physical write protocol. | **Blocked: zero authorised bytes.** |

The original OTA stage `0xE0000..0xE5000` overlaps stock VM, though it is beyond the candidate region. The stock BTIF and USR (including `key_mac`) remain excluded. The third-party SLOOP layout is not manufacturer evidence of spare storage.

## Recovery design prerequisite

Before any physical write, define the exact memory namespace owner, audit source/linked code and all updater/rollback paths, separately back up the current device's settings/projects/VM data, externally back up original loops, and verify a power-loss-safe two-catalog copy-on-write implementation **offline**. Only then could a separately authorised, minimal device-write experiment be considered.

## Near-term musical alternative

The existing A/B/C samples are compiled into the app, totalling 230,400 bytes / 16 seconds at 14.4 kHz G.711 µ-law. An appropriately audited firmware build could replace these **ROM sample payloads** without allocating persistent VM storage. That would still require firmware-install safety checks and a new read path for *variable-length* slices; it would not be instant USB sampling. The `.bbpool` file exported by Companion is **not currently playable by firmware**.
