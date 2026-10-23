#!/usr/bin/env python3
"""FM-1_780 final-ELF resource audit: caption + pinned product identity repack.

The build's actual binary pipeline is:
  bboy_beta43.elf -> bboy_beta43.bin -> bb67_fix_legacy_poly_caption
  -> beta682_display_patch.hide_fm_caption -> protected bank + FM-1_994-to-780 identity packaging

The first resource checker skipped the two *existing* historical caption edits,
and incorrectly stopped on a binary difference after the sample bank.
This checker reconstructs only these two exact display-caption transformations,
then checks EVERY OTHER compiled byte against the FWSC, except precisely TWO
identity strings rewritten by the inherited FM-1_994-to-780 packager and the
one SHA-pinned A/B/C bank replacement. No arbitrary difference masks.

NO firmware build, patching, USB, NOR operations or physical device access.
"""
from __future__ import annotations
from pathlib import Path
import hashlib
import sys

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / 'hardware/ac791n/build'
TOOLS = ROOT / 'hardware/ac791n/tools'
sys.path.insert(0, str(TOOLS))
FIRMWARE = BUILD / 'FM1_BBoy_Beta881_DelayDeclick_FM-1_780_REVIEW_ONLY.fwsc'
SOURCE = BUILD / 'beta43_src/bboy_beta43.c'
ELF = BUILD / 'bboy_beta43.elf'
IMAGE = BUILD / 'bboy_beta43.bin'
OUT = BUILD / 'Beta881_Linked_Resources_FINAL.txt'
EXPECTED_FW = '6c878ab27fe3c642a0145c6160e4437f7a5d5b178d0a61471f9132a43c4002ef'
EXPECTED_SOURCE = '4724aaa341b4097c8678bd18e73eeb1186422e62c997edd976ab5367149d303b'
EXPECTED_BANK = '98ca2c82ba5af4e4e2d2367a649a52fb511fc61951990087baea1b05448bba62'
BANK_OFF = 0x4846f
BANK_SIZE = 230400
CAPTION_SITE = 0x815C6
BASELINE_779_RAM = 95536
BASELINE_779_FAST = 2784
APP_SLOT = 581564
OLD_CAPTION = b'POLY 2 NOTES\x00'
NEW_CAPTION = b'POLY 6 NOTES\x00'
SIX_NOTE_MARKER = b'FM 6 NOTES\x00'
SOURCE_ID = b'FM-1_994'  # exact identity in the retained hardware generator
TARGET_ID = b'FM-1_780'
# Exact independently decoded positions in uploaded FM-1_780 FWSC.  Both
# occur AFTER the 230400-byte sample bank and are equal-length ASCII strings.
IDENTITY_SITES = (
    (0x80FD8, b'BETA 4.3.2 '),
    (0x81A7A, b'IDENTITY '),
)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def require(ok: bool, reason: str) -> None:
    if not ok:
        raise SystemExit('STOP: ' + reason)


def apply_historical_caption_fixes(image: bytes) -> tuple[bytes, dict]:
    """Mirror only the exact source-audited bb67 + beta682 UI string fixes.

    bb67_fix_legacy_poly_caption accepts either the exact old caption or
    the already-corrected new caption, with one unique occurrence.  Beta682
    then clears the entire verified 13-byte caption.  No other changes.
    """
    old_count = image.count(OLD_CAPTION)
    new_count = image.count(NEW_CAPTION)
    require(image.count(SIX_NOTE_MARKER) == 1,
            'final compiled image missing/duplicating six-note FM marker')
    require((old_count, new_count) in ((1, 0), (0, 1)),
            'unexpected linked FM poly caption layout')
    out = bytearray(image)
    if old_count == 1:
        pos = image.index(OLD_CAPTION)
        digit = pos + len(b'POLY ')
        require(out[digit] == ord('2'), 'incorrect historical caption digit')
        out[digit] = ord('6')
        require(bytes(out[pos:pos + len(NEW_CAPTION)]) == NEW_CAPTION,
                'historical six-note caption correction mismatched')
    else:
        pos = image.index(NEW_CAPTION)
    require(bytes(out).count(NEW_CAPTION) == 1 and bytes(out).count(OLD_CAPTION) == 0,
            'historical caption correction not unique')
    require(pos == CAPTION_SITE, 'historical caption relocated unexpectedly')
    require(not (BANK_OFF <= pos < BANK_OFF + BANK_SIZE),
            'historical caption overlaps authenticated ROM sample bank')
    out[pos:pos + len(NEW_CAPTION)] = b'\0' * len(NEW_CAPTION)
    return bytes(out), {'caption_offset': pos, 'old_label_was_present': bool(old_count),
                        'caption_bytes_zeroed': len(NEW_CAPTION)}


def apply_pinned_identity_repack(image: bytes, app: bytes) -> tuple[bytes, dict]:
    """Validate and replay ONLY inherited FM-1_994 -> FM-1_780 postlink rename.

    Our .fwsc packager starts from the exact 994 compiler source even when its
    promoted firmware is FM-1_780. This is NOT a DSP or instruction mutation.
    Exact two sites plus descriptive prefixes are pinned against actual FWSC.
    """
    require(len(SOURCE_ID) == len(TARGET_ID) == 8, 'identity sizes differ')
    require(image.count(SOURCE_ID) == 2 and image.count(TARGET_ID) == 0,
            'raw linker image has unexpected product identity multiplicity')
    require(app.count(TARGET_ID) == 2 and app.count(SOURCE_ID) == 0,
            'packaged image has unexpected product identity multiplicity')
    out = bytearray(image)
    sites = []
    for pos, label in IDENTITY_SITES:
        require(not BANK_OFF <= pos < BANK_OFF+BANK_SIZE,
                'identity site overlaps pinned sample bank')
        require(pos >= len(label) and pos + len(SOURCE_ID) <= len(image),
                'identity site outside compiled image')
        require(image[pos-len(label):pos] == label and
                app[pos-len(label):pos] == label,
                'identity site context changed at 0x%05X' % pos)
        require(image[pos:pos+8] == SOURCE_ID and
                app[pos:pos+8] == TARGET_ID,
                'identity repack mismatch at 0x%05X' % pos)
        out[pos:pos+8] = TARGET_ID
        sites.append('0x%05X' % pos)
    require(bytes(out).count(TARGET_ID) == 2 and
            SOURCE_ID not in out,
            'identity repack modified an unexpected number of records')
    return bytes(out), {'identity_sites': sites, 'compiler_id': SOURCE_ID.decode(),
                        'firmware_id': TARGET_ID.decode()}


def first_difference(a: bytes, b: bytes, start: int) -> str:
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return f'offset 0x{start + i:05X}, compiled 0x{x:02X}, packaged 0x{y:02X}'
    if len(a) != len(b):
        return f'length mismatch at offset 0x{start + min(len(a), len(b)):05X}'
    return 'unknown difference'


def compare_prebank_to_packed_app(image: bytes, app: bytes) -> dict:
    """Byte-compare final packaged app to the post-caption, pre-sample code.

    Sample bank comparison and SHA256 verification happen separately in main.
    All other app bytes, including identities, DSP and OTA services, must match.
    """
    require(0 < len(image) <= len(app) == APP_SLOT, 'compiled application size/slot mismatch')
    require(BANK_OFF + BANK_SIZE <= len(image), 'ROM bank outside compiled image')
    normalised, caption = apply_historical_caption_fixes(image)
    normalised, identities = apply_pinned_identity_repack(normalised, app)
    a = normalised[:BANK_OFF]
    b = app[:BANK_OFF]
    require(a == b,
            'compiled app mismatch before sample bank: ' + first_difference(a, b, 0))
    start = BANK_OFF + BANK_SIZE
    a = normalised[start:]
    b = app[start:len(image)]
    require(a == b,
            'unexpected difference after allowed caption fixes: ' + first_difference(a, b, start))
    require(app[len(image):] == b'\xff' * (len(app)-len(image)),
            'packaged FWSC has unexpected non-FF bytes after compiled app')
    return {**caption, 'caption': caption, 'identities': identities}


def main() -> None:
    for p in (FIRMWARE, SOURCE, ELF, IMAGE):
        require(p.is_file(), 'missing required build output ' + str(p))
    pkg = FIRMWARE.read_bytes()
    source = SOURCE.read_bytes()
    require(sha(pkg) == EXPECTED_FW, 'firmware SHA256 mismatch')
    require(sha(source) == EXPECTED_SOURCE, 'generated source SHA256 mismatch')

    from beta71_stage_d_finalize import inspect
    _, entries, area, jlfs, app = inspect(pkg, 'FM-1_780')
    require(len(app) == APP_SLOT, 'application slot geometry mismatch')
    require(app.count(b'FM-1_780') == 2, 'firmware identity count mismatch')
    require(app.count(b'BB87 DUAL COMP 773') == 1, 'dual-compressor marker mismatch')
    bank = app[BANK_OFF:BANK_OFF + BANK_SIZE]
    require(sha(bank) == EXPECTED_BANK, 'A/B/C sample bank SHA256 mismatch')
    image = IMAGE.read_bytes()
    details = compare_prebank_to_packed_app(image, app)

    import build_beta35 as build
    symbols = build.base.tc('common/bin/objdump', '-t', ELF)
    ram = build.base.symval(symbols, '_bss_end') - build.base.RAM_ORIGIN
    fast = build.base.symval(symbols, '_rt_end') - build.base.symval(symbols, '_rt_start')
    require(0 < ram <= 96*1024, 'final linked RAM data+bss exceeds physical budget')
    require(0 <= fast <= 0x6000, 'final linked fast code exceeds physical budget')
    require(abs(ram - BASELINE_779_RAM) <= 128,
            'RAM usage unexpectedly diverged from audited FM-1_779 baseline')
    require(abs(fast - BASELINE_779_FAST) <= 128,
            'fast-code RAM unexpectedly diverged from audited FM-1_779 baseline')
    free = len(app) - len(app.rstrip(b'\xff'))
    require(free >= 16384, 'application reserve below 16KiB')
    require(free == 17988, 'FM-1_780 application tail differs from independently audited candidate')
    require(b'bb78_output_mix(' not in source and
            b'#define BB77_RING 2560u' in source and
            b'bb77_tail=352800u;' in source and
            b'BB881 WET OUTPUT DECLICK 780' in source and
            b'sum=dry+(((int64_t)bb881_wet_out*19661LL)>>15);' in source, 
            'delay/Beat Repeat source contract changed')

    lines = [
        'FM-1 B-BOY BETA 8.8.1 / FM-1_780 — PINNED FINAL-ELF REPACK AUDIT',
        'READ-ONLY. NO firmware builds, installation, USB or flash operations.',
        'Final build ELF is bboy_beta43.elf (not historical bboy_beta35.elf).',
        'Read final ELF: hardware/ac791n/build/bboy_beta43.elf',
        'Final ELF SHA256: ' + sha(ELF.read_bytes()),
        'Raw compiled app SHA256: ' + sha(image),
        'Compiled app bytes: ' + str(len(image)),
        'FM-1_779 audited RAM data+bss comparison: %d -> %d (delta %+d) bytes' % (BASELINE_779_RAM, ram, ram-BASELINE_779_RAM),
        'FM-1_779 audited fast-code RAM comparison: %d -> %d (delta %+d) bytes' % (BASELINE_779_FAST, fast, fast-BASELINE_779_FAST),
        'FWSC SHA256: ' + sha(pkg),
        'Generated source SHA256: ' + sha(source),
        'FM-1_780 identity: exactly two app records PASS',
        'Delay wet-only de-click linked source marker: PASS',
        'Authenticated sample bank: 230400 bytes, SHA256 PASS',
        'Historical bb67 caption digit fix + beta682 exact label suppression: PASS',
        'Caption offset: 0x%05X; old caption used: %s' %
            (details['caption']['caption_offset'], details['caption']['old_label_was_present']),
        'Compiler product FM-1_994 -> FWSC FM-1_780 at 0x80FD8 and 0x81A7A: PASS',
        'Allowed changes ONLY: 13-byte old UI caption + two pinned product-ID records + 230400-byte ROM bank: PASS',
        'Boot/firmware structure: previously independently audited; unchanged checker.',
        'FWSC app slot: ' + str(len(app)) + ' bytes',
        'FWSC free application tail: ' + str(free) + ' bytes',
        'Free beyond protected 16KiB reserve: ' + str(free-16384) + ' bytes',
        'FINAL LINKED RAM data+bss: %d / 98304 bytes' % ram,
        'FINAL LINKED fast-code RAM: %d / 24576 bytes' % fast,
        'Static RAM delta is measured against audited FM-1_779 final ELF report.',
        'CPU, playback, USB and real-device behaviour not yet tested.',
        'RESULT: FINAL LINKED FM-1_780 POST-LINK RESOURCE AUDIT PASS',
    ]
    OUT.write_text('\n'.join(lines)+'\n')
    print('\n'.join(lines))
    print('UPLOAD:', OUT)


if __name__ == '__main__':
    main()
