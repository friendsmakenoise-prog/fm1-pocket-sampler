#!/usr/bin/env python3
"""Beta 1.2.3 / FM812: delete duplicate factory DX7 ROM voices from exact FM811.

SOURCE ONLY by default. --link-review performs native JieLi link + size audit;
--package-review-only also creates a separately identified .fwsc for offline review.
Never connects to MIDI, performs OTA, calls M-UPGRADE or flashes a device.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = Path('hardware/ac791n/build/beta101_recovery')
OUT = Path('hardware/ac791n/build/beta123_dx7_nor_only')
PARENT = Path('hardware/ac791n/build/stagebk9_factory_free/FM1_BBoy_StageBK9_FM-1_808_FACTORY_FREE_NOR_ONLY_REVIEW_ONLY.fwsc')
SOURCE = 'BBOY_Beta_1_2_3_FM812_DX7_NOR_ONLY_SOURCE_ONLY.c'
FIRMWARE = 'BBOY_Beta_1_2_3_FM-1_812_DX7_NOR_ONLY_REVIEW_ONLY_DO_NOT_FLASH.fwsc'
BASE_SOURCE_SHA = '65266c4c7d6848cc74ddd466b459a75d687ebd9da593fda6f13985565df1d917'
BASE_APP_SHA = '2e2a2e640163d476ce96179182ba095a39f4b0b7f5468989e131eb2bf0a140d3'
BASE_APP_BYTES = 346992
COMPACT_BANK_SHA = 'c874f8f1f38fe807d13ed117baaf29e3098732747cc14d05f6a06b8f15cb7d15'
MARK = 'B123-DX7-NOR-ONLY-NO-ROM-FALLBACK-FM812'
ROM_BEGIN = 'static const uint8_t BB54_PACKED[BB54_COMPACT_COUNT][128] = {\n'
ROM_END = '\n};\n_Static_assert(sizeof(BB54_PACKED)==6400u,"FM1 Lean50 VMEM bank length");'
FALLBACK_BEGIN = '    b=BB54_PACKED[bb54_slot_for_index(idx)];\n'
FALLBACK_END = '    /* Human-friendly 001..128 label'


class Stop(RuntimeError):
    pass


def need(ok, reason):
    if not ok:
        raise Stop('STOP Beta 1.2.3: ' + reason)


def sha(data):
    if isinstance(data, str):
        data = data.encode('utf-8')
    return hashlib.sha256(data).hexdigest()


def pinned_rom(src):
    """Authenticate the exact 50x128 Lean50 VMEM array before removing it."""
    need(src.count(ROM_BEGIN) == 1 and src.count(ROM_END) == 1,
         'missing or ambiguous Lean50 packed ROM anchors')
    before, following = src.split(ROM_BEGIN, 1)
    rows, after = following.split(ROM_END, 1)
    raw_rows = re.findall(r'^    \{([^}\n]+)\},?$', rows, flags=re.M)
    need(len(raw_rows) == 50, 'expected 50 packed original DX7 voices')
    unpacked = bytearray()
    for row in raw_rows:
        fields = row.split(',')
        if fields[-1].strip() == '':
            fields.pop()
        need(len(fields) == 128, 'unexpected packed DX7 voice width')
        try:
            values = [int(item.strip(), 10) for item in fields]
        except ValueError as exc:
            raise Stop('STOP Beta 1.2.3: non-integer DX7 voice') from exc
        need(all(0 <= x < 128 for x in values), 'DX7 VMEM values not seven-bit')
        unpacked.extend(values)
    need(len(unpacked) == 6400 and sha(unpacked) == COMPACT_BANK_SHA,
         'factory DX7 ROM bank fingerprint changed')
    return before, after, bytes(unpacked)


def transform(src):
    """Keep NOR decode, USB, map, diagnostic synth voices and all other logic."""
    need(sha(src) == BASE_SOURCE_SHA, 'source is NOT the pinned hardware-proven FM811')
    before, after, packed = pinned_rom(src)
    marker = ('/* Beta 1.2.3: DX7 voice payload comes ONLY from validated physical NOR. */\n'
              'static const char b123_nor_only_marker[] __attribute__((used)) =\n'
              '    "' + MARK + '";\n')
    out = before + marker + after
    need(out.count(FALLBACK_BEGIN) == 1 and out.count(FALLBACK_END) == 1,
         'NOR selector fallback anchors unexpectedly changed')
    start = out.index(FALLBACK_BEGIN)
    end = out.index(FALLBACK_END, start)
    original = out[start:end]
    need(original.count('bk11h_decode_voice((unsigned)idx+1u,v)') == 1 and
         original.count('for(op=0u;op<6u;op++)') == 1 and
         original.count('v[145u+i]=b[118u+i];') == 1 and
         original.rstrip().endswith('}'), 'old ROM voice decoder is not the expected NOR/ROM branch')
    replacement = (
        '    /* A missing/corrupt external bank must not dereference a ROM voice.\\n'
        '     * Zero operator levels mean silence; report NO DX7 NOR onscreen. */\\n'
        '    if(!bk11h_decode_voice((unsigned)idx+1u,v)){\\n'
        '        for(i=0u;i<155u;i++)v[i]=0u;\\n'
        '        for(i=0u;i<10u;i++)v[145u+i]=(uint8_t)"NO DX7 NOR"[i];\\n'
        '    }\\n')
    replacement = replacement.replace('\\n', '\n')
    out = out[:start] + replacement + out[end:]
    need('BB54_PACKED' not in out, 'a packed ROM-bank reference survived')
    for token in ('#define BB54_COMPACT_COUNT 50u',
                  'bk11k_boot_mount();', 'bk11j_usb_service()',
                  'bk11h_decode_voice((unsigned)idx+1u,v)',
                  '#include "beta101_abc_swap_service.c"',
                  'bk9_check_slots_before_audio();',
                  'stagebi_usb_service() && !bbx_receipt_service()'):
        need(out.count(token) == 1, 'critical firmware anchor changed: ' + token)
    need(out.count(MARK) == 1 and 'NO DX7 NOR' in out, 'NOR-only/missing-bank diagnostic absent')
    return out, packed


def verified_parent(root, *, link):
    sys.path.insert(0, str(root / 'scripts'))
    import beta101_firmware_link as b101
    b101.build(root, link)   # Regenerate exact audited FM811 source; link only on request.
    source = (root / BASE / 'BBOY_Beta_1_0_1_FM811_SOURCE_ONLY.c').read_bytes()
    need(sha(source) == BASE_SOURCE_SHA,
         'FM811 source differs from hardware-trial fingerprint')
    if link:
        app = (root / BASE / 'StageBK9_FM808_APP_LINK_ONLY.bin').read_bytes()
        need(sha(app) == BASE_APP_SHA and len(app) == BASE_APP_BYTES,
             'FM811 linked application differs from hardware-trial fingerprint')
    else:
        app = None
    return source.decode('utf-8'), app


def build(root, *, link=False, package=False):
    root = Path(root).resolve()
    src, baseline = verified_parent(root, link=link)
    lean, packed = transform(src)
    folder = root / OUT
    need(not folder.is_symlink(), 'build folder is a symlink')
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / SOURCE
    need(not dest.is_symlink(), 'source output is a symlink')
    dest.write_text(lean, encoding='utf-8')
    report = {
        'stage': 'Beta 1.2.3', 'firmware_candidate': 'FM-1_812',
        'result': 'PINNED FM811 SOURCE TRANSFORM PASS',
        'baseline_fm811_source_sha256': BASE_SOURCE_SHA,
        'baseline_fm811_app_sha256': BASE_APP_SHA,
        'baseline_fm811_app_bytes': BASE_APP_BYTES,
        'removed_packed_dx7_rom_bytes': len(packed),
        'generated_source_sha256': sha(lean),
        'retained': ['FM811 A/B/C NOR sample playback and swap/recovery',
                     'FM811 DX7 NOR bank mount/USB transfer',
                     'legacy preset number map', 'project SAVE/LOAD',
                     'separate diagnostic synth voices'],
        'missing_or_invalid_dx7_bank': 'zero-output-level voice with NO DX7 NOR label; untested on physical device',
        'device_access': False, 'flash_performed': False, 'flash_approved': False,
    }
    if link:
        import stagebk9_factory_free as bk9
        linked = {}
        bk9.actual_link(root, folder, dest, linked)
        need(linked.get('result') == 'JIELI LINK PASS — REVIEW ONLY — NO FLASH',
             'JieLi linker did not pass')
        app = (folder / 'StageBK9_FM808_APP_LINK_ONLY.bin').read_bytes()
        need(baseline.count(packed) == 1 and app.count(packed) == 0,
             'linked DX7 ROM bank not uniquely removed')
        need(app.count(MARK.encode()) == 1 and len(app) < len(baseline),
             'NOR-only marker or application size failed')
        need(linked['ram_remaining'] >= 3072,
             'less than 3 KiB free RAM after removing voice bank')
        report.update(
            result='REAL JIELI LINK PASS — REVIEW ONLY',
            lean_linked_app_sha256=sha(app), lean_linked_app_bytes=len(app),
            app_bytes_recovered=BASE_APP_BYTES-len(app),
            ram_remaining_bytes=linked['ram_remaining'],
            linked_compiler_report=linked)
    if package:
        import beta110_fm811_candidate as pack
        parent = (root / PARENT).read_bytes()
        # Reuse the byte-preserving FM811 packager, with only a NEW identity.
        # The parent, JLFS, bootloader, CFG, VM and other members are its exact gates.
        old_id = pack.NEW
        try:
            pack.NEW = 'FM-1_812'
            image = pack.make(root, parent, app)
        finally:
            pack.NEW = old_id
        target = folder / FIRMWARE
        need(not target.is_symlink(), 'firmware candidate is a symlink')
        target.write_bytes(image)
        need(sha(target.read_bytes()) == sha(image), 'candidate write verification failed')
        report.update(result='REAL JIELI LINK + FM812 FWSC REVIEW CANDIDATE',
                      firmware_sha256=sha(image), firmware_file=str(target),
                      flash_approved=False)
    (folder / 'Beta123_Review_Report.json').write_text(json.dumps(report, indent=2)+'\n')
    print('PASS:', report['result'])
    print('DX7 ROM voices removed:', len(packed), 'bytes')
    if link:
        print('APP bytes:', BASE_APP_BYTES, '→', report['lean_linked_app_bytes'],
              '| saved:', report['app_bytes_recovered'])
        print('RAM remaining:', report['ram_remaining_bytes'])
    if package:
        print('REVIEW ONLY — DO NOT FLASH:', report['firmware_file'])
    print('NO MIDI, NO DEVICE ACCESS, NO AUTOMATIC FLASH')
    return report


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    modes = p.add_mutually_exclusive_group()
    modes.add_argument('--source-only', action='store_true')
    modes.add_argument('--link-review', action='store_true')
    modes.add_argument('--package-review-only', action='store_true')
    p.add_argument('--repo', type=Path, default=ROOT)
    args = p.parse_args(argv)
    try:
        build(args.repo, link=args.link_review or args.package_review_only,
              package=args.package_review_only)
        return 0
    except (Stop, RuntimeError, ValueError, OSError) as exc:
        print('STOP Beta 1.2.3:', exc, file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
