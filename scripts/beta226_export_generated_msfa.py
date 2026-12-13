#!/usr/bin/env python3
"""Read-only export of current generated MSFA build inputs; no device or rebuild."""
import hashlib,json,zipfile,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BUILD=ROOT/'hardware/ac791n/build'
GEN=BUILD/'beta43_src'
ELF='StageBK9_FM808_REVIEW_ONLY.elf'
def sha(raw):return hashlib.sha256(raw).hexdigest()
def main():
    try:
        files={}
        for name in ('bboy_msfa_core.c','bboy_msfa_core.h','bboy_msfa_tables.h'):
            path=GEN/name
            if not path.is_file() or path.is_symlink():raise RuntimeError('missing generated source '+str(path))
            files[name]=path.read_bytes()
        # Capture optional exact object files from existing native build outputs.
        for label,folder in [('B217','beta217_fm835_audio_priority_review'),('B224','beta224_fm838_compressor_detector_review')]:
            pin={'B217':'ab08156327e07a6f17b790ffd4f27a500aac7263d1bc1abd469a7f5a09226fab','B224':'f7f5af58ae9b28dc46cf4fd471267e7ea9317f963aba8f66789028d0483c3ceb'}[label]
            for elf in sorted((BUILD/folder).glob('source-*/'+ELF)):
                if elf.is_file() and not elf.is_symlink() and sha(elf.read_bytes())==pin:
                    obj=elf.parent/'bboy_msfa_core.o'
                    if obj.is_file() and not obj.is_symlink():files[label+'_bboy_msfa_core.o']=obj.read_bytes()
                    break
        files['receipt.json']=(json.dumps({'sha256':{n:sha(v) for n,v in files.items()},'source_path':'hardware/ac791n/build/beta43_src','source_to_link_equivalence_proven':False,'device_access':False,'rebuild':False},indent=2)+'\n').encode()
        out=BUILD/'B226_Generated_MSFA_Source_REVIEW_ONLY.zip'
        if out.exists():
            with zipfile.ZipFile(out) as z:
                if z.testzip() or set(z.namelist())!=set(files) or any(z.read(n)!=v for n,v in files.items()):raise RuntimeError('existing export differs; preserve or rename it before rerunning')
        else:
            with zipfile.ZipFile(out,'x',zipfile.ZIP_DEFLATED) as z:
                for n,v in files.items():z.writestr(n,v)
        print('UPLOAD:',out)
        print('NO REBUILD / NO DEVICE ACCESS')
        return 0
    except (OSError,RuntimeError,ValueError,zipfile.BadZipFile) as e:
        print('STOP:',e,file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
