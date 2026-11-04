#!/usr/bin/env python3
"""B-BOY factory sound-pack archive (A/B/C + 50-voice DX7), entirely OFFLINE.

An archive is NOT a flashable firmware, and this script NEVER sends USB data.
The complete Companion installs its components to NOR only with user approval.
Drum/bass migration is deliberately NOT claimed or enabled in this format.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = Path.home()/'Documents/FM1 B-Boy/Factory Sound Packs/BBOY_ABC_DX7_Bass_Factory_Pack_V2.zip'
CHUNKS = {'A': 0xA0000, 'B': 0xB3000, 'C': 0xC6000}
DX7_BASE = 0xD9000


def need(ok, msg):
    if not ok:
        raise ValueError('STOP factory sound pack: ' + msg)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read_file(path, length):
    p = Path(path).expanduser()
    need(p.is_file() and not p.is_symlink(), 'missing or symlinked input: ' + str(p))
    need(p.stat().st_size == length, 'unexpected input bytes: ' + str(p))
    data = p.read_bytes()
    need(len(data) == length, 'incomplete file read: '+str(p))
    return data


def assemble(samples, dx7, output):
    """Use only known, validated NON-BOOT NOR assets; never modify source files."""
    sys.path.insert(0, str(ROOT/'companion'))
    import bboy_beta123_bass_bank as wire
    need(set(samples) == set('ABC'), 'required A/B/C sources')
    payloads = {'samples/'+s+'.ulaw': read_file(samples[s], 76800) for s in 'ABC'}
    bank = read_file(dx7, wire.SIZE)
    wire.inspect_bank(bank,require_bass=True)  # CRC, SHA, 128 map, 50 unique voices, FF padding
    payloads['dx7/BK11_bank.bin'] = bank
    entries = {}
    for slot, base in CHUNKS.items():
        raw = payloads['samples/'+slot+'.ulaw']
        entries[slot] = {'archive_file':'samples/'+slot+'.ulaw',
                         'storage_offset':f'0x{base:05X}',
                         'format':'G711-ULAW-14400HZ',
                         'bytes':len(raw),'sha256':sha(raw)}
    manifest = {
        'schema':'BBOY-FACTORY-SOUND-PACK-V2',
        'hardware_family':'MVAVE-FM1-AC791N',
        'compatible_firmware_identities':['FM-1_811','FM-1_812'],
        'install_method':'B-Boy full Companion Bank Transfer; MANUAL verified NOR upload',
        'not_flashable_firmware':True,
        'no_automatic_device_access':True,
        'A_B_C':entries,
        'DX7':{'archive_file':'dx7/BK11_bank.bin',
               'storage_offset':f'0x{DX7_BASE:05X}',
               'bytes':len(bank),'voices':50,'bass_voices':10,'sha256':sha(bank)},
        'drum_migration':'NOT YET IMPLEMENTED; Bass uses BBS1 within DX7 bank',
        'updater_may_erase_NOR':'Unknown; backup before changing firmware',
    }
    p = Path(output).expanduser()
    need(p.suffix.lower() == '.zip', 'output must be a .zip')
    need(p.parent.is_dir() and not p.parent.is_symlink(),
         'create a trusted destination folder first')
    need(not p.exists() and not p.is_symlink(), 'refusing to overwrite an existing pack')
    with p.open('xb') as handle:
        with zipfile.ZipFile(handle, 'w', compression=zipfile.ZIP_DEFLATED) as z:
            z.writestr('manifest.json', json.dumps(manifest, indent=2)+'\n')
            for name in sorted(payloads):
                z.writestr(name, payloads[name])
    verify(p)
    return manifest


def verify(file):
    sys.path.insert(0, str(ROOT/'companion'))
    import bboy_beta123_bass_bank as wire
    p = Path(file).expanduser()
    need(p.is_file() and not p.is_symlink(), 'sound pack does not exist')
    with zipfile.ZipFile(p) as z:
        need(z.testzip() is None, 'corrupt zip')
        expected = {'manifest.json', 'dx7/BK11_bank.bin'} | {'samples/'+c+'.ulaw' for c in 'ABC'}
        need(set(z.namelist()) == expected, 'unexpected files in archive')
        manifest = json.loads(z.read('manifest.json'))
        need(manifest.get('schema') == 'BBOY-FACTORY-SOUND-PACK-V2' and
             manifest.get('not_flashable_firmware') is True,
             'unexpected sound pack schema')
        for c in 'ABC':
            meta = manifest['A_B_C'][c]
            data = z.read(meta['archive_file'])
            need(len(data)==76800 and sha(data)==meta['sha256'],
                 'sample payload invalid: '+c)
        bank = z.read('dx7/BK11_bank.bin')
        wire.inspect_bank(bank,require_bass=True)
        need(sha(bank) == manifest['DX7']['sha256'] and manifest['DX7'].get('bass_voices')==10,
             'DX7/Bass combined-bank digest/count mismatch')
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--build', action='store_true')
    mode.add_argument('--verify', type=Path)
    for slot in 'ABC':
        parser.add_argument('--'+slot.lower(), type=Path)
    parser.add_argument('--dx7', type=Path)
    parser.add_argument('--out', type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)
    try:
        if args.verify:
            print('PASS: verified sound pack', args.verify, verify(args.verify)['schema'])
        else:
            need(all(getattr(args,c.lower()) for c in 'ABC') and args.dx7,
                 '--build requires --a, --b, --c and --dx7')
            assemble({c:getattr(args,c.lower()) for c in 'ABC'},args.dx7,args.out)
            print('PASS: offline factory sound pack:', args.out)
        print('NO USB, NO FLASH, NO DEVICE ACCESS')
        return 0
    except (ValueError, OSError, KeyError, zipfile.BadZipFile, ImportError) as e:
        print('STOP factory pack:',e,file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
