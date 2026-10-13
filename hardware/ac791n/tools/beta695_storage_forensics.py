#!/usr/bin/env python3
"""B-Boy Beta 6.9.5: OFFLINE, READ-ONLY stock vs Beta 6.9.4 storage map.

There are NO hardware I/O calls here, no firmware generated and no flash writes.
Checks the pinned stock and independently audited 6.9.4 FWSC packages, compares
protected payloads and decrypted app-area differences, and reports *declared*
regions separately from *physically verified writable* storage (zero).

This package is intentionally an investigation checkpoint, not FM-1_992.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BUILD = ROOT / 'hardware' / 'ac791n' / 'build'
STOCK_SHA = 'db1642b2b6fa5c2cccb11ffd13878068bb28601678d3644049f99dc40e7edb8a'
BETA694_SHA = '8cad42c5db6223d809bfa2898a3f058c889b27d6ff53803267107ef975896e45'
BETA694_ID = 'FM-1_991'
FLASH_CAPACITY = 0x100000
PACKED_FLASH_END = 0x93000
VM_START, VM_END = 0x97000, 0xED000
OTA_START, OTA_END = 0xE0000, 0xE5000
KEY_START, KEY_END = 0xFF000, 0x100000
APP_START, APP_END = 0x4000, 0x93000


def stop(message: str) -> None:
    raise ValueError('STOP: ' + message)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def require(condition: bool, message: str) -> None:
    if not condition:
        stop(message)


def overlap(a: int, b: int, c: int, d: int) -> int:
    return max(0, min(b, d) - max(a, c))


def hexrange(start: int, end: int) -> str:
    return f'0x{start:05X}–0x{end:05X} ({end-start:,} bytes)'


def marker_valid(markers: bytes, identity: str) -> bool:
    if len(markers) != 20 or len(identity) > 20:
        return False
    for index in range(20):
        expected = (ord(identity[index]) + index + 1) & 255 if index < len(identity) else 0x7D
        if markers[index] != expected:
            return False
    return True


def assert_allowed_app_area_differences(a: bytes, b: bytes, app_off: int, app_size: int) -> tuple[int,int]:
    require(len(a) == len(b), 'decrypted app-area lengths differ')
    nchanged = ncode = 0
    for i, (x, y) in enumerate(zip(a, b)):
        if x == y:
            continue
        # Only directory + app CRC headers and app.bin itself may differ.
        if not (i < 0x40 or app_off <= i < app_off + app_size):
            stop(f'protected decrypted app-area difference at +0x{i:X}')
        nchanged += 1
        if app_off <= i < app_off + app_size:
            ncode += 1
    return nchanged, ncode


def load_legacy_reader():
    target = HERE / 'build_beta01.py'
    require(target.is_file(), f'missing original verified FWSC reader: {target}')
    spec = importlib.util.spec_from_file_location('beta695_original_beta01', target)
    require(spec is not None and spec.loader is not None, 'cannot load original package parser')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def inspect_package(raw: bytes, legacy, expected_marker: str | None) -> dict:
    logical, markers = legacy.fwsc_unskew(raw)
    head, end, chip, image_size, entries = legacy.outer_entries(logical)
    require(chip == 'AC791N', f'unexpected chip {chip!r}')
    require(len(entries) == 8, 'FWSC outer entry count not 8')
    require(len({e['name'] for e in entries}) == 8, 'FWSC outer names ambiguous')
    if expected_marker:
        require(marker_valid(markers, expected_marker), 'FWSC version marker not FM-1_991')
    payloads = {e['name']: e['data'] for e in entries}
    require('flash.bin' in payloads, 'FWSC has no flash.bin')
    flash = payloads['flash.bin']
    require(len(flash) == legacy.STOCK_FLASH_SIZE == PACKED_FLASH_END,
            'flash.bin file span is not 0x00000–0x93000')
    region, area, app, cfg, vm, prct, btif, usr = legacy.inspect_stock_region(flash)
    require((app['offset'],app['size'])==(legacy.STOCK_APP_OFF,legacy.STOCK_APP_SLOT),
            'unexpected firmware app slot')
    require((vm['offset'],vm['size'])==(0x93000,0x56000),'VM declaration changed')
    require((btif['offset'],btif['size'])==(0xE9000,0x1000),'BTIF declaration changed')
    require((usr['offset'],usr['size'])==(0xEA000,0x12000),'USR declaration changed')
    return dict(raw=raw, markers=markers, payloads=payloads,
                flash=flash, region=region, app=app, area=area, cfg=cfg,
                vm=vm, prct=prct, btif=btif, usr=usr, entries=entries)


def analyse(stock_path: Path, candidate_path: Path) -> dict:
    require(stock_path.is_file(),f'stock file missing: {stock_path}')
    require(candidate_path.is_file(),f'Beta694 file missing: {candidate_path}')
    stock_raw = stock_path.read_bytes()
    candidate_raw = candidate_path.read_bytes()
    require(sha256(stock_raw)==STOCK_SHA,'official pinned V15 stock SHA-256 mismatch')
    require(sha256(candidate_raw)==BETA694_SHA,
            'Beta694 SHA-256 mismatch: must be exactly the independently audited hardware image')
    legacy = load_legacy_reader()
    stock = inspect_package(stock_raw, legacy, None)
    candidate = inspect_package(candidate_raw, legacy, BETA694_ID)
    require(stock['payloads'].keys()==candidate['payloads'].keys(),
            'outer FWSC payloads/names differ')
    protected = sorted(x for x in stock['payloads'] if x != 'flash.bin')
    require(len(protected)==7,'expected seven protected non-flash payloads')
    for key in protected:
        require(stock['payloads'][key] == candidate['payloads'][key],
                f'protected outer payload changed: {key}')
    require(stock['flash'][:APP_START] == candidate['flash'][:APP_START],
            'boot/config flash head changed')
    # Do not claim a preserved *tail*: the FWSC only contains 0x93000 bytes;
    # the device VM bytes 0x97000..0xED000 are not present to compare.
    require(stock['flash'][APP_END:] == candidate['flash'][APP_END:],
            'unexpected extra flash.bin payload changed')
    require((stock['app']['offset'],stock['app']['size']) ==
            (candidate['app']['offset'],candidate['app']['size']),
            'app layout changed')
    changed, app_changed = assert_allowed_app_area_differences(
        bytes(stock['region']),bytes(candidate['region']),
        stock['app']['offset'],stock['app']['size'])
    require(overlap(VM_START,VM_END,OTA_START,OTA_END)==0x5000,
            'OTA/VM overlap assumption changed')
    require(overlap(0xEE000,0x100000,KEY_START,KEY_END)==0x1000,
            'USR/key_mac overlap assumption changed')
    return dict(stock=stock,candidate=candidate,stock_path=stock_path,
                candidate_path=candidate_path,protected=protected,
                changed=changed,app_changed=app_changed)


def reports(result: dict) -> dict[str,str]:
    st, ca = result['stock'],result['candidate']
    app=ca['app']
    stock_hash=sha256(st['raw']); cand_hash=sha256(ca['raw'])
    vm_bytes=VM_END-VM_START
    ota_overlap=overlap(VM_START,VM_END,OTA_START,OTA_END)
    usr_overlap=overlap(0xEE000,0x100000,KEY_START,KEY_END)
    lines=[
      'FM-1 B-BOY BETA 6.9.5 — OFFLINE FLASH STORAGE INVESTIGATION',
      '=============================================================',
      'Scope: original pinned V15 FWSC + audited Beta 6.9.4 FWSC on the Mac.',
      'This is NOT a firmware build, flash dump or measurement of writable space.',
      'No MIDI/USB access, no hardware reads, no firmware modifications.', '',
      'Verified archive geometry',
      f'  Declared flash chip: 0x00000–0x100000 ({FLASH_CAPACITY:,} bytes)',
      f'  flash.bin *present in FWSC*: {hexrange(0,PACKED_FLASH_END)}',
      f'  Boot/config head present in archive: {hexrange(0,APP_START)}',
      f'  Packaged application region: {hexrange(APP_START,APP_END)}',
      f'  Not included in FWSC flash.bin: {hexrange(PACKED_FLASH_END,FLASH_CAPACITY)}', '',
      'Stock V15 inner directory declarations (projected with 0x4000 base)',
      f"  app.bin: offset 0x{app['offset']:X}, size 0x{app['size']:X} ({app['size']:,} bytes)",
      f'  VM reserved: {hexrange(VM_START,VM_END)}',
      f'  BTIF reserved: {hexrange(0xED000,0xEE000)}',
      f'  USR reserved: {hexrange(0xEE000,0x100000)}',
      f'  key_mac reservation (nested inside USR): {hexrange(KEY_START,KEY_END)}',
      f'  Legacy OTA-only write gate: {hexrange(OTA_START,OTA_END)}',
      f'  OTA gate overlaps declared VM by {ota_overlap:,} bytes.',
      f'  key_mac overlaps the USR declaration by {usr_overlap:,} bytes.', '',
      'Sample architecture (known from audited 6.9.4 firmware)',
      '  Three compiled A/B/C ROM samples: 3 × 76,800 = 230,400 bytes',
      '  G.711 mu-law mono @ 14,400 Hz; existing ROM bank budget: 16 seconds total',
      f'  APP SLOT max size: {app["size"]:,} bytes; this is NOT a flash sample pool.', '',
      'Storage authorisation',
      '  Verified free writable sample bytes: UNKNOWN.',
      '  Authorised persistent sample bytes: 0.',
      '  The 344 KiB VM declaration is *reserved*; do NOT count it as free.',
      '  The 0x93000–0x97000 archive gap is NOT validated as empty/free.',
      '  The actual on-device VM contents, wear and erase allocation remain unmeasured.',
      '  Physical sector read/erase/write and save/restore remain out of scope.', '',
      'Next gate: determine VM usage and ownership from vendor SDK/linked code',
      'and design a separate, bounded non-destructive read plan only if proven safe.',
      'RESULT: OFFLINE DECLARED-GEOMETRY MAP COMPLETE — NO FLASH AUTHORISATION',
    ]
    compare=[
      'FM-1 B-BOY BETA 6.9.5 — FWSC ARCHIVE COMPARISON',
      '================================================',
      'Inputs (byte-for-byte pinned)',
      f'  Stock V15: {result["stock_path"]}',f'  SHA256: {stock_hash}',
      f'  Beta 6.9.4: {result["candidate_path"]}',f'  SHA256: {cand_hash}',
      f'  Expected firmware identity: {BETA694_ID}',
      '  FWSC chip: AC791N; 8 outer entries',
      f'  Seven protected outer entries unchanged: {len(result["protected"])}/7',
      *[f'    PRESERVED: {name}  sha256={sha256(st["payloads"][name])}' for name in result['protected']],
      '  Boot/config head 0x00000..0x04000: byte-identical',
      '  Decrypted directory except 2 CRC headers: byte-identical',
      '  Decrypted application changes restricted to original app.bin slot',
      f'  Number changed decrypted app-area bytes: {result["changed"]:,}',
      f'  Changes within app.bin slot: {result["app_changed"]:,}',
      '  Decrypted delta is NOT a list of extra writable storage sectors.',
      '  FWSC does NOT contain current live VM bytes and cannot establish free sectors.',
      'RESULT: VERIFIED STOCK/694 ARCHIVE COMPARISON — NO DEVICE DATA CLAIMS',
    ]
    preflight=[
      'FM-1 B-BOY BETA 6.9.5 — OFFLINE STORAGE INVESTIGATION PREFLIGHT',
      '===============================================================',
      'PASS: official V15 stock FWSC is exactly pinned SHA-256',
      'PASS: known hardware-tested Beta694 FWSC matches exact audited SHA-256',
      'PASS: Beta694 FWSC identity marker FM-1_991',
      'PASS: 8 FWSC entries and AC791N target confirmed',
      'PASS: original JLFS app/VM/BTIF/USR metadata validated',
      'PASS: protected outer package files unchanged',
      'PASS: boot/config head unchanged',
      'PASS: all decrypted differences stay inside allowed app slot / CRC headers',
      f'PASS: declared 0x97000–0xED000 VM contains OTA overlap ({ota_overlap:,} bytes)',
      'PASS: no hardware IO; no write/erase code and no firmware produced',
      'PASS: writable sample capacity deliberately not inferred',
      'RESULT: OFFLINE STORAGE INVESTIGATION PASS',
      'IMPORTANT: this is not hardware flashing clearance and does not authorise flash sectors.',
    ]
    return {
      'Beta695_Storage_Map.txt':'\n'.join(lines)+'\n',
      'Beta695_Package_Comparison.txt':'\n'.join(compare)+'\n',
      'Beta695_Preflight.txt':'\n'.join(preflight)+'\n',
    }


def main() -> int:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stock',type=Path,default=ROOT/'hardware/ac791n/reference/FM-1.fwsc')
    parser.add_argument('--beta694',type=Path,default=BUILD/'FM1_BBoy_Hardware_Beta694.fwsc')
    parser.add_argument('--out',type=Path,default=BUILD)
    args=parser.parse_args()
    try:
        result=analyse(args.stock.expanduser().resolve(),args.beta694.expanduser().resolve())
        outputs=reports(result)
        args.out.mkdir(parents=True,exist_ok=True)
        for name,content in outputs.items():
            tmp=args.out/(name+'.tmp')
            tmp.write_text(content,encoding='utf-8')
            os.replace(tmp,args.out/name)
        print('PASS: 6.9.4 offline package storage forensics. No firmware generated.')
        for filename in outputs:
            print('OUTPUT:',args.out/filename)
    except Exception as exc:
        print(f'REJECT: {exc}',file=sys.stderr)
        return 1
    return 0

if __name__=='__main__':
    raise SystemExit(main())
