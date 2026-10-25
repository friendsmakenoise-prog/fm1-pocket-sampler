"""Portable B-Boy project file: exact BBP1 RAM record + optional verified A/B/C bank.

FM-1_783 embeds 42 bytes of FX in its authenticated BBP1 section 5.
The desktop extension remains reserved; never duplicate FX bytes or rewrite a BBP1 record.
"""
from __future__ import annotations
from datetime import datetime,timezone
import hashlib,json,os,zipfile
from pathlib import Path
import bboy_projectsync as sync

BANK_FILES=('A.ulaw','A.json','B.ulaw','B.json','C.ulaw','C.json',
            'ABC_3track_14400_ulaw.bank','bank_manifest.json')
LIMIT_BYTES=1024*1024


def _bank_assets(folder,expected_sha):
    if folder is None:return {}
    folder=Path(folder)
    try:
        import bboy_banklibrary as lib
        m=lib.verified_bank(folder)
        if m['sha256']!=expected_sha:return {}
        return {'bank/'+name:(folder/name).read_bytes() for name in BANK_FILES}
    except (ValueError,FileNotFoundError,OSError,KeyError):return {}


def save_file(path,record:bytes,bank_dir=None):
    meta=sync.parse_bbp1(record)
    dst=Path(path).expanduser()
    if dst.suffix!='.bboyproj':raise ValueError('Project filename must end .bboyproj')
    if dst.exists():raise FileExistsError('Will not overwrite an existing project file')
    assets=_bank_assets(bank_dir,meta['bank_sha256'])
    manifest={'format':'BBOY_PROJECT_V1','record':'song.bbp1',
              'song_sha256':meta['sha256'],'bank_sha256':meta['bank_sha256'],
              'record_generation':meta['generation'],'created_utc':datetime.now(timezone.utc).isoformat(),
              'embedded_bank':bool(assets),'assets_sha256':{name:hashlib.sha256(b).hexdigest() for name,b in assets.items()},
              'desktop_extensions':{'fx_schema':1,'effects':[]},
              'fx_snapshot':{'in_bbp1':meta['fx_included'],'section_bytes':meta['fx_section_bytes']},  # FM783_FX_SYNC_PREVIEW
              'note':'Archive of FM-1 musical state; full desktop audio rendering is a later feature.'}
    dst.parent.mkdir(parents=True,exist_ok=True)
    temp=dst.with_name('.'+dst.name+'.partial')
    if temp.exists():raise FileExistsError('Previous incomplete temporary project exists')
    try:
        with zipfile.ZipFile(temp,'x',zipfile.ZIP_DEFLATED) as z:
            z.writestr('song.bbp1',record)
            z.writestr('manifest.json',json.dumps(manifest,indent=2)+'\n')
            for name,b in assets.items():z.writestr(name,b)
        os.link(temp,dst) # atomic no-replace; refuses accidental overwrite
    finally:temp.unlink(missing_ok=True)
    return manifest


def open_file(path):
    with zipfile.ZipFile(path) as z:
        info=z.infolist()
        if any(i.file_size>LIMIT_BYTES or i.filename.startswith('/') or '..' in Path(i.filename).parts
               or i.is_dir() for i in info):raise ValueError('Unsafe or oversized project ZIP entry')
        if sum(i.file_size for i in info)>LIMIT_BYTES:raise ValueError('Project exceeds permitted archive size')
        names=[i.filename for i in info]
        if len(names)!=len(set(names)) or 'song.bbp1' not in names or 'manifest.json' not in names:
            raise ValueError('Duplicate/missing project entry')
        manifest=json.loads(z.read('manifest.json'))
        record=z.read('song.bbp1')
        meta=sync.parse_bbp1(record)
        stamped=manifest.get('fx_snapshot')
        if stamped is not None and (not isinstance(stamped,dict) or
             stamped.get('in_bbp1') is not meta['fx_included'] or
             stamped.get('section_bytes') != meta['fx_section_bytes']):
            raise ValueError('Project FX manifest disagrees with authenticated BBP1 record')
        if (manifest.get('format')!='BBOY_PROJECT_V1' or
            manifest.get('song_sha256')!=meta['sha256'] or
            manifest.get('bank_sha256')!=meta['bank_sha256']):
            raise ValueError('Project manifest/record fingerprint mismatch')
        assets=manifest.get('assets_sha256',{})
        if set(names)!={'song.bbp1','manifest.json',*assets}:
            raise ValueError('Project archive has unexpected or missing files')
        for name,sha in assets.items():
            if name not in ('bank/'+p for p in BANK_FILES) or hashlib.sha256(z.read(name)).hexdigest()!=sha:
                raise ValueError('Embedded bank asset checksum mismatch')
        if manifest.get('embedded_bank') and set(assets)!={'bank/'+s for s in BANK_FILES}:
            raise ValueError('Embedded bank incomplete')
        if manifest.get('embedded_bank'):
            raw=z.read('bank/ABC_3track_14400_ulaw.bank')
            if len(raw)!=230400 or hashlib.sha256(raw).hexdigest()!=meta['bank_sha256']:
                raise ValueError('Embedded audio bank differs from project')
        return record,manifest
