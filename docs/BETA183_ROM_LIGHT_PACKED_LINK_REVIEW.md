# B183 combined ROM-light packed native link — REVIEW ONLY
Owner Mac 29/29 B183 offline tests passed at 66afb09c. Combined build inherits exact B177 source SHA and B176/B170 resource checks. Two reversible source edits add packed-only service before legacy 0x05 and after 0x06. No 271B gate enabled, no writes added, no FWSC produced. Old nibble core remains offline comparison; native candidate implements only packed CAPS/READ 0x28/0x29. On send error diagnostic latch blocks subsequent packed requests until reboot; no claim of stream resynchronisation. Existing BBD1 valid-bank prerequisite and boot CRC power-cut risk unchanged. Native symbol and queue-size check plus actual disassembly of queue poll/producer/handler in review bundle. No physical testing or installation approval.
Run on owner's Mac with Docker active:
```
python3 -m unittest discover -s tests/beta124 -p 'test_beta183*.py' -q
python3 scripts/beta183_fm821_rom_light_packed_link_review.py --link-review
```
Upload the final REVIEW_ONLY_DO_NOT_FLASH.zip or exact STOP output. The inherited linker may also emit a B170-style review ZIP; use the B183 combined bundle for inspection. New native code size and stack use are unmeasured until actual link/disassembly. Queue drain, 0x07 full dispatch, host parser recovery and independent bootloader recovery remain separate blockers. Preserve B177/B176 originals and verified user backup.
