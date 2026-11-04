#!/usr/bin/env python3
"""Build the first FM812 DX7 + original ten Bass NOR bank offline.

Consumes a byte-exact FM811 DX7 backup plus extracted authentic FM811 Bass
VCED seed. Produces one BK11+BBS1 8192B bank. Does NOT talk to FM-1/USB and
is NOT .fwsc firmware. Can be installed by explicit FM812 Companion transfer.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
DEFAULT_SEED=ROOT/'hardware/ac791n/build/beta123_bass_seed/FM811_Bass10_Exact_VCED155_REVIEW_ONLY.bin'

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--dx7-backup',type=Path,required=True)
    ap.add_argument('--bass-seed',type=Path,default=DEFAULT_SEED)
    ap.add_argument('--out',type=Path,required=True)
    a=ap.parse_args(argv)
    try:
        sys.path.insert(0,str(ROOT/'companion'))
        import bboy_beta123_bass_bank as bank
        original=bank.read_bank(a.dx7_backup)
        if bank.inspect_bank(original)['bass_voices']!=0:
            raise ValueError('initial preparation expects legacy FM811 DX7-only bank; do not reset an existing Bass collection')
        seed=a.bass_seed.expanduser()
        if not seed.is_file() or seed.is_symlink() or seed.stat().st_size!=1550:
            raise ValueError('missing exact native-generated 10 Bass voices')
        original_seed=seed.read_bytes()
        voices=[original_seed[i*155:(i+1)*155] for i in range(10)]
        for v in voices:bank.inspect_vced(v)
        output=bank.assemble_bass(original,voices)
        if output[:6592]!=original[:6592]:
            raise ValueError('50 DX7 preset bytes changed')
        info=bank.inspect_bank(output,require_bass=True)
        path=a.out.expanduser()
        if path.suffix.lower()!='.bin' or path.exists() or path.is_symlink() or not path.parent.is_dir():
            raise ValueError('choose new .bin output in an existing directory')
        info_file=path.with_suffix('.manifest.json')
        if info_file.exists() or info_file.is_symlink():
            raise ValueError('refuse to overwrite existing bank manifest')
        with path.open('xb') as f:f.write(output)
        if path.read_bytes()!=output:
            raise ValueError('written bank differs from offline verified bank')
        manifest={
            'schema':'BBOY-FM812-INITIAL-BBS1-NOR-V1',
            'fm811_dx7_source_sha256':hashlib.sha256(original).hexdigest(),
            'bass_seed_sha256':hashlib.sha256(original_seed).hexdigest(),
            'fm812_combined_bank_sha256':hashlib.sha256(output).hexdigest(),
            'bytes':8192,'dx7_voices_unchanged':50,'original_bass_voices':10,
            'new_nor_sectors':0,'device_access':False,'flashable_firmware':False}
        info_file.write_text(json.dumps(manifest,indent=2)+'\n')
        print('PASS: verified combined FM812 DX7+Bass NOR image',path)
        print('SHA-256:',manifest['fm812_combined_bank_sha256'])
        print('50 DX7 voices unchanged; 10 original Bass voices added')
        print('NO DEVICE/FLASH OPERATION')
        return 0
    except (OSError,ValueError,RuntimeError,ImportError) as ex:
        print('STOP initial combined bank:',ex,file=sys.stderr)
        return 1

if __name__=='__main__':raise SystemExit(main())
