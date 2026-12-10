#!/usr/bin/env python3
"""Export exact already-linked B217/B222 target disassembly; no rebuild or device."""
from pathlib import Path
import hashlib, tempfile, zipfile, sys, json
ROOT=Path(__file__).resolve().parents[1]
BUILD=ROOT/"hardware/ac791n/build"
sys.path.insert(0,str(ROOT/"hardware/ac791n/tools"))
import build_beta01 as compiler

ELF="StageBK9_FM808_REVIEW_ONLY.elf"
PINS=(
    ("B217","beta217_fm835_audio_priority_review","Beta217_FM835_AUDIO_PRIORITY_Native_REVIEW_ONLY_DO_NOT_FLASH.zip","41e647859d6526d6f89e74a56f3f6985c4f192b4b7262fd8820b9fe8f915e5d4","ab08156327e07a6f17b790ffd4f27a500aac7263d1bc1abd469a7f5a09226fab"),
    ("B222","beta222_fm837_sampler_pair_review","Beta222_FM837_SAMPLER_PAIR_Native_REVIEW_ONLY_DO_NOT_FLASH.zip","45462a061565090cb0e58fc2fd88da7fd4492b360e1fca0649296323dd3692f2","1cdb8dba477863d237898a418ff1080f381e33245ffb36c4b365dcde2c0ac63a"),
)
def sha(raw): return hashlib.sha256(raw).hexdigest()
def exact_elf(folder,zipname,zip_sha,elf_sha):
    for p in sorted((BUILD/folder).glob("source-*/"+ELF)):
        if p.is_file() and not p.is_symlink():
            raw=p.read_bytes()
            if sha(raw)==elf_sha:return raw
    for p in sorted((BUILD/folder).glob("source-*/"+zipname))+[Path.home()/"Downloads"/zipname]:
        if p.is_file() and not p.is_symlink() and sha(p.read_bytes())==zip_sha:
            with zipfile.ZipFile(p) as z:raw=z.read(ELF)
            if sha(raw)==elf_sha:return raw
    raise RuntimeError("exact linked ELF or review ZIP missing: "+zipname)

def main():
    try:
        dest=BUILD/"Beta223_FM837_Stack_Disassembly_REVIEW_ONLY.zip"
        payload={}
        with tempfile.TemporaryDirectory(prefix="b223-stack-",dir=BUILD) as d:
            for label,folder,name,zsha,esha in PINS:
                p=Path(d)/(label+".elf");p.write_bytes(exact_elf(folder,name,zsha,esha))
                for suffix,args in (("text",("-d","-j",".text")),("ram_text",("-d","-j",".ram_text")),("symbols",("-t",))):
                    payload[label+"_"+suffix+".txt"]=compiler.tc("common/bin/objdump",*args,p).encode()
        payload["receipt.json"]=(json.dumps({"ELF_sha256":{p[0]:p[4] for p in PINS},"device_access":False,"flash_approved":False,"worst_case_stack_proven":False},indent=2)+"\n").encode()
        if dest.exists():
            with zipfile.ZipFile(dest) as z:
                if z.testzip() is not None or set(z.namelist())!=set(payload) or any(z.read(n)!=v for n,v in payload.items()):raise RuntimeError("existing output differs; preserve it, move it aside first")
        else:
            with zipfile.ZipFile(dest,"x",zipfile.ZIP_DEFLATED) as z:
                for n,v in payload.items():z.writestr(n,v)
        print("UPLOAD:",dest)
        print("NO REBUILD / NO DEVICE / DO NOT FLASH")
        return 0
    except (OSError,ValueError,RuntimeError,KeyError,zipfile.BadZipFile) as e:
        print("STOP:",e,file=sys.stderr);return 1
if __name__=="__main__":raise SystemExit(main())
