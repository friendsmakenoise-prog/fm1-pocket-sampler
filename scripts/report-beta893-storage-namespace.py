#!/usr/bin/env python3
"""FM-1 B-Boy Stage K: read-only storage namespace evidence, no device I/O.

Only READS existing local firmware packages, preexisting flash backups and optional
Companion project files. Only writes one text report under hardware/ac791n/build.
No USB, MIDI, flash, firmware-build, disassembly, NOR driver or write authorization.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import struct
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / 'hardware/ac791n/tools'
BUILD = ROOT / 'hardware/ac791n/build'
STOCK = ROOT / 'hardware/ac791n/reference/FM-1.fwsc'
FW783 = BUILD / 'FM1_BBoy_Beta891_HomeSave_FM-1_783_REVIEW_ONLY.fwsc'
MAIN = BUILD / 'beta43_src/bboy_beta43.c'
FX = BUILD / 'beta43_src/bb71_stage_d.c'
STAGEG = Path.home() / 'Documents/FM1 B-Boy/StageG_Gap_Backup_750.bin'
OUT = BUILD / 'Beta893_Storage_Namespace_Evidence.txt'
PIN = {
    'stock': 'db1642b2b6fa5c2cccb11ffd13878068bb28601678d3644049f99dc40e7edb8a',
    'fw783': '7f1f8a5e2127cbbf7b1053b6b8c19345aa26d0bcf6cdad72451b5e5924d320b3',
    'main': 'c978a47a2a76aa5ab465be2b121aa3d275461388c27d47c30b884e627b9c546c',
    'fx': 'cbbe59c1deed6577f6702023cb57b09eb8a06c75d35f54978f78d06cbf028d95',
    'oldgap': '0fbba07a833d4dcfc7024eaf313661a0ba8f80a05c6d29b8801c612e10e60dee',
    'bank': '98ca2c82ba5af4e4e2d2367a649a52fb511fc61951990087baea1b05448bba62',
}
# Physical coordinates, end-exclusive. All are REFERENCE bounds, not grants.
REGIONS = (
    ('old Stage J candidate; possible stock-settings collision', 0x93000, 0x97000),
    ('pre-existing other-firmware/calibration area', 0x97000, 0x99000),
    ('alternative study only; within manufacturer VM', 0x99000, 0x9D000),
    ('vendor OTA-only app grant', 0xE0000, 0xE5000),
    ('presets/stock assets; preserve', 0xEA000, 0xFC000),
)


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def must(ok, why):
    if not ok:
        raise ValueError('STOP: ' + why)


def pinned_read(path: Path, expected: str) -> bytes:
    must(path.is_file(), 'pinned file missing: ' + str(path))
    data = path.read_bytes()
    must(digest(data) == expected, 'pinned SHA-256 mismatch: ' + str(path))
    return data


def load_py(path: Path, name: str):
    must(path.is_file(), 'module missing: ' + str(path))
    spec = importlib.util.spec_from_file_location(name, path)
    must(spec is not None and spec.loader is not None, 'cannot load ' + str(path))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def require_expected_identity(app: bytes, version: str) -> int:
    """Pinned stock V15 has ONE application identity; custom FM-1_783 has TWO.

    This is *in addition* to wrapper markers, exact firmware SHA, entrypoint,
    filesystem geometry and all CRCs. No unknown identities are accepted.
    """
    counts = {'FM-1_015': 1, 'FM-1_783': 2}
    must(version in counts, 'unrecognised firmware identity profile')
    count = app.count(version.encode('ascii'))
    must(count == counts[version],
         f'{version} app identity count changed: expected {counts[version]}, found {count}')
    return count


def decode_package(mod, payload: bytes, version: str):
    """Strict FWSC/JLFS decoder for BOTH pinned factory and custom formats.

    The legacy Beta71 parser hard-requires TWO application identity strings,
    appropriate to B-Boy builds but not the genuine V15 stock image (ONE).
    Preserve its complete CRC/geometry checks here, changing only the
    separately pinned application identity count for FM-1_015.
    """
    must(version in ('FM-1_015', 'FM-1_783'), 'unrecognised firmware identity profile')
    mod.BASELINE_ID = version
    logical = mod.unwrap(payload)  # length and all 20 *striped identity markers*
    must(len(logical) == mod.FWSC_SIZE - 20, 'unexpected logical FWSC size')
    header = mod.crypt(logical[:64])
    hcrc, tcrc, _, n, _, _, chip = struct.unpack('<HHIHHI48s', header)
    must(chip.split(b'\0', 1)[0] == b'AC791N' and n == 8,
         'unexpected stock/custom device or FWSC entry count')
    must(mod.crc(header[2:]) == hcrc, 'FWSC header CRC mismatch')
    must(mod.crc(logical[64:64 + 80*n]) == tcrc, 'FWSC table CRC mismatch')

    entries = {}
    ranges = []
    for i in range(n):
        row = mod.crypt(logical[64 + i*80:64 + (i+1)*80])
        kind, idx, member_crc, reserved, offset, size, size2, extra, name = \
            struct.unpack('<HHHHIII44s16s', row)
        label = name.split(b'\0', 1)[0].decode('ascii', 'strict')
        must(bool(label) and label not in entries and
             offset >= 64 + 80*n and offset + size <= len(logical),
             'unexpected or out-of-bounds FWSC member ' + label)
        must(all(offset + size <= start or end <= offset for start, end in ranges),
             'overlapping FWSC member ' + label)
        ranges.append((offset, offset + size))
        data = bytes(logical[offset:offset + size])
        if label in ('flash.bin', 'info.log', 'ota.bin', 'tail.bin'):
            must(mod.crc(data) == member_crc, 'FWSC member CRC mismatch: ' + label)
        entries[label] = data
    must(len(entries) == 8 and all(x in entries for x in ('flash.bin', 'ota.bin')),
         'missing FWSC flash.bin or OTA member')
    must(len(entries['flash.bin']) == mod.FLASH_END,
         'unexpected flash.bin footprint')

    region = mod.sfc(entries['flash.bin'][mod.FLASH_START:mod.FLASH_END])
    rows = []
    for i in range(7):
        row = bytes(region[i*32:(i+1)*32])
        must(len(row) == 32 and mod.crc(row[2:]) == struct.unpack_from('<H', row)[0],
             'JLFS directory CRC mismatch: ' + str(i))
        dcrc, addr, length, flags, reserved, idx, name = struct.unpack_from('<HIIBBH16s', row, 2)
        rows.append((name.split(b'\0', 1)[0].decode('ascii', 'strict'),
                     addr, length, dcrc, row))
    must([r[0] for r in rows] ==
         ['app_area_head', 'app.bin', 'cfg_tool.bin', 'VM', 'PRCT', 'BTIF', 'USR'],
         'unexpected JLFS directory order/ownership')
    must((rows[0][2], rows[1][1], rows[1][2]) ==
         (mod.AREA_LENGTH, mod.APP_START, mod.APP_SLOT),
         'unexpected stock/custom app slot')
    must((rows[3][1], rows[3][2]) == (0x93000, 0x56000),
         'manufacturer VM geometry changed')
    must(mod.crc(region[mod.APP_START:mod.APP_START+mod.APP_SLOT]) == rows[1][3],
         'app.bin CRC mismatch')
    must(mod.crc(region[32:mod.AREA_LENGTH]) == rows[0][3],
         'app area CRC mismatch')
    app = bytes(region[mod.APP_START:mod.APP_START+mod.APP_SLOT])
    must(app[:4] == bytes.fromhex('04818000'), 'app entry point changed')
    require_expected_identity(app, version)
    vm = rows[3]
    return dict(vm_begin=0x4000 + vm[1], vm_end=0x4000 + vm[1] + vm[2],
                vm_length=vm[2], ota_hash=digest(entries['ota.bin']),
                boot_hash=digest(entries['uboot.boot']) if 'uboot.boot' in entries else None)

def analyse_dump(raw: bytes) -> list[str]:
    must(len(raw) == 0x100000, 'full flash dump must be exactly 1,048,576 bytes')
    out = ['Existing FULL flash dump: 1 MiB, READ ONLY (not captured by this script).',
           'Full dump SHA256: ' + digest(raw),
           'Region fingerprints (no raw contents included in report):']
    for label, a, b in REGIONS:
        block = raw[a:b]
        out.append(f'  {a:#07x}..{b:#07x} {label}: {len(block)} B, '
                   f'{block.count(255)}/{len(block)} FF, SHA256={digest(block)}')
    out.append('  Stock-settings marker at 0x93000: ' +
               ('55 AA AA 55' if raw[0x93000:0x93004] == bytes.fromhex('55AAAA55')
                else 'not the known stock marker (does NOT establish ownership)'))
    return out


def inspect_project(path: Path, model) -> list[str]:
    must(path.is_file() and path.suffix.lower() == '.bboyproj',
         'optional project must be existing .bboyproj')
    with zipfile.ZipFile(path) as z:
        info = z.infolist()
        must(len(info) <= 14 and all(i.file_size <= 1024*1024 for i in info)
             and sum(i.file_size for i in info) <= 1024*1024,
             'unsafe/oversized project archive')
        names = [i.filename for i in info]
        must(len(names) == len(set(names)) and 'song.bbp1' in names and 'manifest.json' in names
             and not any(i.filename.startswith('/') or '..' in Path(i.filename).parts for i in info),
             'invalid project contents')
        rec = z.read('song.bbp1')
        manifest = json.loads(z.read('manifest.json'))
    s = model.validate_bbp1(rec, bytes.fromhex(PIN['bank']))
    must(manifest.get('song_sha256') == digest(rec) and
         manifest.get('bank_sha256') == PIN['bank'], 'project manifest mismatch')
    return [f'Real Companion project: {path.name} — BBP1 {len(rec)} / 7616 bytes, '
            f'mixer/FX section {s["mixer_bytes"]} B, sections {s["sections"]}',
            'Project CRC, bank identity and local record bounds: PASS (offline only)']


def summary(stock_info, fw_info, main_source, stage_source, prior_gap, full_flash, project, model):
    must(stock_info['vm_begin'] == fw_info['vm_begin'] == 0x97000 and
         stock_info['vm_end'] == fw_info['vm_end'] == 0xED000,
         'manufacturer VM geometry changed unexpectedly')
    must(stock_info['ota_hash'] == fw_info['ota_hash'],
         'official OTA member no longer byte-identical')
    must('FL_IN((off), (n), 0x000E0000u, 0x000E5000u)' in main_source,
         'original OTA-only app-write gate changed')
    must('#define BBOY_PERFORMANCE_GAP_READ_DISABLED 1' in main_source,
         'expected performance read-only gate absent')
    must('BB721_WIRE_CAP 7616u' in stage_source and 'BB71D_MIX_LEN==78u' in stage_source,
         'FM-1_783 BBP1 snapshot not recognised')
    lines = [
        'FM-1 B-BOY BETA 8.9.3 / STAGE K — STORAGE NAMESPACE EVIDENCE',
        '=' * 78,
        'READ ONLY: NO USB, MIDI, FW BUILD, FLASH READ COMMANDS, FLASH WRITE OR ERASE.',
        'Official M-VAVE V15 and FM-1_783 both pinned and CRC-validated: PASS',
        'V15 OTA member equals FM-1_783 OTA member: PASS — NOT proof of erase map.',
        'Stock and current manufacturer VM: physical 0x97000..0xED000.',
        'Firmware package flash.bin ends at physical 0x93000.',
        'Normal FM-1_783 app write gate remains OTA-only 0xE0000..0xE5000.',
        'FM-1_783 has no active project flash writer or readback service.',
        'FX-complete BBP1 project cap: 7616 bytes; guarded host model: 2 x 8192 sectors.',
        '',
        'STORAGE CONFLICT REVIEW',
        '0x93000..0x97000: REJECT FOR WRITES AT THIS STAGE.',
 '  Independent community recovery documentation identifies stock settings at 0x93000.',
 '  Earlier FM-1_750 readback of all FF does NOT override that cross-firmware risk.',
 '0x99000..0x9D000: ALTERNATIVE FOR INVESTIGATION ONLY.',
 '  Other firmware (MC-1) uses nearby 0x99000..0xAAFFF project banks, but this',
 '  area is within our manufacturer VM and could hold user/vendor/other-fw data.',
 '  It requires an exact local backup, explicit ownership/migration plan, flash',
 '  driver evidence, and an audited loader/restore policy before any writes.',
 'Manufacturer stock updater writes/erases outside archived flash.bin: NOT PROVEN.',
 '',
        'HISTORICAL FLASH BACKUP',
        prior_gap,
        'Current FM-1_783 flash contents: UNKNOWN unless full-dump input supplied.',
        '',
        'FULL FLASH DUMP (OPTIONAL, PREEXISTING ONLY)',
    ]
    if full_flash is None:
        lines += ['Not provided. NO flash contents sampled or read from hardware.']
    else:
        lines += analyse_dump(full_flash)
    lines += ['', 'REAL SAVED PROJECT (OPTIONAL)']
    lines += (['Not provided; Stage J synthetic records validated only.'] if project is None
              else inspect_project(project, model))
    lines += [
        '', 'EXTERNAL REFERENCE EVIDENCE — UNVERIFIED FOR THIS FM-1',
        'MC-1 docs: https://github.com/dspaudio/mc-1/blob/main/BUILDING.md',
        'MC-1 repository: https://github.com/dspaudio/mc-1',
        'Community stock-settings finding: https://github.com/Quixotic7/MvaveFM1Unbricker',
        'FM-1 Transporter: https://github.com/kurogedelic/FM-1-transporter',
        'Third-party statements are not M-VAVE flash ownership approvals.',
        '', 'DECISION: STORAGE OWNERSHIP / SAFE DRIVER STILL UNPROVEN. WRITES BLOCKED.',
        'Next engineering task: choose a dedicated user-data namespace only after',
        'backup and confirmed updater behavior, then build a fail-closed test writer',
        'with power-loss testing. No changes to FM-1_783 or Companion v0.14.30.',
    ]
    return '\n'.join(lines) + '\n'


def inspect(root=ROOT, full_dump=None, project=None, updater=None):
    root = Path(root)
    build = root / 'hardware/ac791n/build'
    tools = root / 'hardware/ac791n/tools'
    stock_fw = pinned_read(root / 'hardware/ac791n/reference/FM-1.fwsc', PIN['stock'])
    fw783 = pinned_read(build / FW783.name, PIN['fw783'])
    main = pinned_read(build / 'beta43_src/bboy_beta43.c', PIN['main']).decode('utf-8')
    stage = pinned_read(build / 'beta43_src/bb71_stage_d.c', PIN['fx']).decode('utf-8')
    parser = load_py(tools / 'beta71_fwsc_format.py', 'beta893_fwsc_parser')
    si = decode_package(parser, stock_fw, 'FM-1_015')
    di = decode_package(parser, fw783, 'FM-1_783')
    model = load_py(tools / 'beta892_persistence_model.py', 'beta893_journal_model')
    must(model.CAP == 7616, 'journal capacity changed')
    backup = Path.home() / 'Documents/FM1 B-Boy/StageG_Gap_Backup_750.bin'
    prior = 'Stage G physical gap backup not present on this Mac.'
    if backup.is_file():
        content = pinned_read(backup, PIN['oldgap'])
        must(len(content) == 16384 and content == bytes([255])*16384,
             'Stage G backup did not match historical 16 KiB FF measurement')
        prior = 'Original FM-1_750 readback: 16384 / 16384 bytes FF, SHA pinned. HISTORICAL ONLY.'
    dump = None if full_dump is None else Path(full_dump).expanduser().read_bytes()
    result = summary(si, di, main, stage, prior, dump, project, model)
    if updater is not None:
        p = Path(updater).expanduser()
        must(p.is_file(), 'updater path not readable')
        b = p.read_bytes()
        must(len(b) < 300_000_000, 'updater input too large')
        result += ('\nOPTIONAL UPDATER ARTIFACT (IDENTITY ONLY)\n'
                   f'Filename {p.name}; size {len(b)}; SHA256 {digest(b)}\n'
                   'A SHA hash does NOT reveal erase scope. No executable run/disassembly performed.\n')
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--full-flash', type=Path, help='Existing 1MiB FULL flash dump; NO device read performed')
    ap.add_argument('--project', type=Path, help='Existing Companion .bboyproj; optional')
    ap.add_argument('--updater', type=Path, help='Optional existing updater program/container; hash only')
    x = ap.parse_args()
    try:
        report = inspect(full_dump=x.full_flash, project=x.project, updater=x.updater)
    except (OSError, ValueError, KeyError, json.JSONDecodeError, zipfile.BadZipFile) as e:
        raise SystemExit('STAGE K ' + str(e))
    BUILD.mkdir(parents=True, exist_ok=True)
    OUT.write_text(report, encoding='utf-8')
    print(report)
    print('REPORT:', OUT)

if __name__ == '__main__':
    main()
