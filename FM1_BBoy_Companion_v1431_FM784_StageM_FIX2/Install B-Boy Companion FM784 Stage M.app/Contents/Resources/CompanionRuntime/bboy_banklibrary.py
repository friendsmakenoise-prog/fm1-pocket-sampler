"""B-Boy offline prepared-sample bank library. No device I/O or firmware update."""
from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path
import hashlib, json, os, shutil, tempfile
import bboy_audio as audio

FILES = ('A.ulaw','A.json','B.ulaw','B.json','C.ulaw','C.json',
         'ABC_3track_14400_ulaw.bank','bank_manifest.json')

def sha(b): return hashlib.sha256(b).hexdigest()

def verified_bank(folder: Path):
    folder=Path(folder)
    if not all((folder/n).is_file() for n in FILES):
        raise ValueError('Prepare A/B/C and Build A/B/C bank first.')
    bank=(folder/FILES[-2]).read_bytes()
    manifest=json.loads((folder/FILES[-1]).read_text(encoding='utf-8'))
    if len(bank)!=audio.FRAMES*3 or manifest.get('format')!='BBOY_PREP_BANK_V1' or        manifest.get('track_order')!='ABC' or manifest.get('flashable') is not False or        manifest.get('sha256')!=sha(bank):
        raise ValueError('Prepared bank manifest/size/hash mismatch.')
    for idx, slot in enumerate('ABC'):
        raw=(folder/(slot+'.ulaw')).read_bytes()
        meta=json.loads((folder/(slot+'.json')).read_text(encoding='utf-8'))
        if len(raw)!=audio.FRAMES or raw!=bank[idx*audio.FRAMES:(idx+1)*audio.FRAMES] or            meta.get('format')!='BBOY_SAMPLE_V1' or meta.get('slot')!=slot or            meta.get('sample_rate')!=audio.RATE or meta.get('frame_count')!=audio.FRAMES or            meta.get('sha256')!=sha(raw) or manifest.get('slots',{}).get(slot,{}).get('sha256')!=sha(raw):
            raise ValueError('Prepared slot '+slot+' does not match its bank manifest.')
    return manifest

def snapshot(source:Path, library:Path, name:str):
    source=Path(source);library=Path(library)
    manifest=verified_bank(source)
    label=' '.join(name.split())
    if not label or len(label)>80:raise ValueError('Give your bank a name of 1–80 characters.')
    library.mkdir(parents=True,exist_ok=True)
    stamp=datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S_%f')
    fd,tmp=tempfile.mkstemp(prefix='.bbank_',dir=library);os.close(fd);os.unlink(tmp)
    directory=Path(tmp)
    directory.mkdir()
    try:
        for file in FILES:shutil.copyfile(source/file,directory/file)
        meta={'schema':'BBOY_LIBRARY_SNAPSHOT_V1','name':label,'created_utc':datetime.now(timezone.utc).isoformat(),
              'bank_sha256':manifest['sha256'],'files':{f:sha((directory/f).read_bytes()) for f in FILES}}
        (directory/'library.json').write_text(json.dumps(meta,indent=2),encoding='utf-8')
        verified_bank(directory)
        final=library/('bank_'+stamp)
        os.replace(directory,final)
        return final
    except Exception:
        shutil.rmtree(directory,ignore_errors=True)
        raise

def entries(library:Path):
    library=Path(library)
    if not library.is_dir():return []
    results=[]
    for directory in sorted(library.iterdir(),reverse=True):
        if not directory.is_dir() or not directory.name.startswith('bank_'):continue
        try:
            meta=json.loads((directory/'library.json').read_text(encoding='utf-8'))
            if meta.get('schema')!='BBOY_LIBRARY_SNAPSHOT_V1':continue
            results.append((directory,meta))
        except (OSError,ValueError):continue
    return results

def restore(directory:Path, target:Path):
    """Copy a named immutable snapshot into a prepared folder after validation.

    Atomic per-file replace; do not erase source snapshot. UI must ask the user
    for explicit replacement confirmation when target has existing samples.
    """
    directory=Path(directory);target=Path(target)
    manifest=verified_bank(directory)
    meta=json.loads((directory/'library.json').read_text(encoding='utf-8'))
    if meta.get('schema')!='BBOY_LIBRARY_SNAPSHOT_V1' or meta.get('bank_sha256')!=manifest['sha256'] or        any(sha((directory/f).read_bytes())!=meta.get('files',{}).get(f) for f in FILES):
        raise ValueError('Library snapshot integrity check failed.')
    target.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.brestore_',dir=target) as tmp:
        for f in FILES:shutil.copyfile(directory/f,Path(tmp)/f)
        verified_bank(Path(tmp))
        for f in FILES:os.replace(Path(tmp)/f,target/f)
    return manifest['sha256']
