#!/usr/bin/env python3
"""Disassemble the exact blocked B195 and baseline B191 ELF; no rebuild/device."""
from pathlib import Path
import hashlib, io, json, sys, zipfile
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"hardware/ac791n/tools"))
BASE=ROOT/"hardware/ac791n/build"
ELF="StageBK9_FM808_REVIEW_ONLY.elf"
PARENT="15ee16f43b57f4432e2931fd0cc94efa7d68c7a3b66245e2830c1c0c6eb9c0b8"
CANDIDATE="8ec017b814ec075329365e78a569cb913ae3120bd3dbc37a9176fee91cf57461"
OUT=BASE/"beta195_sram_diagnostic"
def sha(b):return hashlib.sha256(b).hexdigest()
def find(folder,expected):
    for path in sorted(folder.rglob(ELF)):
        if path.is_file() and not path.is_symlink() and sha(path.read_bytes())==expected:
            return path
    # Review ZIPs are also legitimate sources. Extract only the pinned ELF.
    for path in sorted(folder.rglob("*.zip")):
        if path.is_symlink() or not path.is_file():continue
        with zipfile.ZipFile(path) as z:
            for item in z.infolist():
                if Path(item.filename).name==ELF and item.file_size<500000:
                    raw=z.read(item)
                    if sha(raw)==expected:
                        dst=OUT/(expected+".elf")
                        dst.write_bytes(raw);return dst
    raise RuntimeError("Exact linked ELF not found: "+expected+" in "+str(folder))
def main():
    import build_beta01 as compiler
    OUT.mkdir(parents=True,exist_ok=True)
    if OUT.is_symlink():raise RuntimeError("Unsafe diagnostic directory")
    parent=find(BASE/"beta191_fm822_project_fx_repair",PARENT)
    candidate=find(BASE/"beta195_packed_restore_review",CANDIDATE)
    members={}
    for label,path,expected in (("B191",parent,PARENT),("B195",candidate,CANDIDATE)):
        if sha(path.read_bytes())!=expected:raise RuntimeError("ELF changed")
        for key,flags in (("sections",("-h",)),("symbols",("-t",)),("ram_disassembly",("-d","-j",".ram_text"))):
            raw=compiler.tc("common/bin/objdump",*flags,path)
            if not raw.strip():raise RuntimeError("Empty target objdump output")
            members[label+"_"+key+".txt"]=raw.encode()
        members[label+".elf"]=path.read_bytes()
    members["manifest.json"]=json.dumps({"B191_elf_sha256":PARENT,"B195_elf_sha256":CANDIDATE,
        "device_access":False,"flash_approved":False,"review_only":True},indent=2).encode()
    target=OUT/"Beta195_SRAM_Disassembly_REVIEW_ONLY.zip"
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,"w",zipfile.ZIP_DEFLATED) as z:
        for name,raw in members.items():z.writestr(name,raw)
    target.write_bytes(buf.getvalue())
    with zipfile.ZipFile(target) as z:
        if any(z.read(n)!=raw for n,raw in members.items()):raise RuntimeError("ZIP mismatch")
    print("UPLOAD:",target.relative_to(ROOT))
    print("NO REBUILD / NO DEVICE ACCESS / NO FWSC")
if __name__=="__main__":
    try:main()
    except (OSError,RuntimeError,zipfile.BadZipFile) as e:
        print("STOP:",e,file=sys.stderr);raise SystemExit(1)
