#!/usr/bin/env python3
"""B200 exact B199 native artifact packaging. Review only, no device access."""
from pathlib import Path
import argparse,io,json,os,struct,sys,tempfile,zipfile
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import beta198_fm825_packed_drum_package as prev
import beta199_fm826_ui_review as ui
p=prev.p
IDENTITY="FM-1_826"
PARENT_SHA="87b00b8d06d7dc7cfd1cb3360fa6f542aa6ca2d07f8cf0644dd90a69020f5fcd"
PARENT_ZIP_SHA="54d577c0d183ca1a303bcc97f31f1622dad5d22b7b4c75d7fdbedf1a2f2e28cb"
ZIP_SHA="b093dd5e352a18d44809ef1dbfbb4deef3f9b6463a282e44727d4add938a54d4"
ZIPNAME="Beta199_FM826_UI_Native_REVIEW_ONLY_DO_NOT_FLASH.zip"
DEST=ROOT/"hardware/ac791n/build/beta200_fm826_ui_package_review"
CANDIDATE="FM826_Beta200_UI_REVIEW_ONLY_DO_NOT_FLASH.fwsc"
ROLLBACK="FM825_Beta198_Exact_Rollback.fwsc"
REPORT="Beta200_FM826_UI_Package_Review.json"
PIN={
"B199_FM826_UI_REVIEW_ONLY_DO_NOT_FLASH.c":"bba6fde4be3a2015eb07345175d24fc2e7efbd600e934b99ee16b72bd74f7b2e",
"beta199_boot_audio.inc":"d2e7264200c174032a91817100cc807641a9abcf28b929f86549b7df379d51e5",
"beta199_boot_ui.inc":"6a82b76f40f6782d1e29277adbd0b504717c50c0a3ce6fee3cd56e0ab8a30853",
"StageBK9_FM808_APP_LINK_ONLY.bin":"ac7157084132a90eb5e82bbd53ce86948d63369363fc20ea9c9b18a50624eea8",
"StageBK9_FM808_REVIEW_ONLY.elf":"f5c9160c109825ec3c7b8dbc6dd327953dffa39de820fb0a97103e54e7cac1b1",
"beta191_bb71_stage_d_fx.c":"cbbe59c1deed6577f6702023cb57b09eb8a06c75d35f54978f78d06cbf028d95",
"sections.txt":"7bea4bca1049c758eef650b4e707d75abdd6e14aeeb1c4e7b88447102e3af2d4",
"symbols.txt":"4a4f698864875f57a231e4be31b14709ae82fd9b41d16b2c6e19e5754ba98e40",
"ram_disassembly.txt":"a43d3687f25392d3eaee9c4093b5fe19f177ab403b83819fbf12680a30c82149",
"B199_Native_Review.json":"20ac44369b8ca5052c05c07e66d0acc64d8cdf0280dd662f40cb4db20cc3943b"}
def need(ok,msg):
    if not ok:raise RuntimeError("STOP B200: "+msg)
def elf_section(raw,name):
    need(raw[:6]==b"\x7fELF\x01\x01","expected little-endian ELF32")
    off=struct.unpack_from("<I",raw,32)[0]
    size,count,strings=struct.unpack_from("<HHH",raw,46)
    need(size==40 and 0<strings<count and off+size*count<=len(raw),"ELF section table")
    heads=[struct.unpack_from("<10I",raw,off+i*size) for i in range(count)]
    st=heads[strings];names=raw[st[4]:st[4]+st[5]]
    for h in heads:
        if names[h[0]:].split(b"\0",1)[0]==name.encode():
            need(h[4]+h[5]<=len(raw),"ELF section bounds")
            return raw[h[4]:h[4]+h[5]]
    raise RuntimeError("missing ELF section "+name)
def native(path,parent_native):
    blob=p.read(path,4_000_000);need(p.sha(blob)==ZIP_SHA,"not exact uploaded B199 ZIP")
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        need(len(z.namelist())==len(PIN) and set(z.namelist())==set(PIN),"B199 members differ")
        files={n:z.read(n) for n in PIN}
        need(all(p.sha(files[n])==h for n,h in PIN.items()),"B199 member hash differs")
    prev.native(parent_native)
    with zipfile.ZipFile(parent_native) as z:
        old={n:z.read(n) for n in ("B197_PACKED_DRUM_REVIEW_ONLY_DO_NOT_FLASH.c","StageBK9_FM808_REVIEW_ONLY.elf","ram_disassembly.txt","symbols.txt")}
    need(ui.transform(old["B197_PACKED_DRUM_REVIEW_ONLY_DO_NOT_FLASH.c"].decode()).encode()==files[ui.SOURCE],"exact B197-to-B199 source transform differs")
    code=files["StageBK9_FM808_APP_LINK_ONLY.bin"];meta=json.loads(files["B199_Native_Review.json"])
    need(len(code)==167840 and code[:4]==bytes.fromhex("04818000") and code.count(p.PLACE)==2 and
         all(code.count(m)==1 for m in (b"B199 DROP TITLE UI",b"B195 PACKED BANK RESTORE REVIEW",b"B197 PACKED DRUM REVIEW",b"BB89 FULL FX PROJECT RECALL 782")) and
         meta["guards_pass"] is True and meta["free_static_ram_bytes"]==10448 and meta["gap_to_BBD1_bytes"]==184128 and meta["flash_approved"] is False,"native evidence mismatch")
    a=elf_section(old["StageBK9_FM808_REVIEW_ONLY.elf"],".ram_text")
    b=elf_section(files["StageBK9_FM808_REVIEW_ONLY.elf"],".ram_text")
    need(len(a)==len(b)==10588,"SRAM geometry differs")
    diffs=[{"offset":i,"old":x,"new":y} for i,(x,y) in enumerate(zip(a,b)) if x!=y]
    # No assertion that different bytes are safe; export both ELF/disassemblies for independent review.
    evidence={}
    for prefix,src in (("B197",old),("B199",files)):
        for n in ("StageBK9_FM808_REVIEW_ONLY.elf","ram_disassembly.txt","symbols.txt"):
            evidence[prefix+"_"+n]=src[n]
    return code,diffs,evidence
def read_parent(path):
    blob=p.read(path,4_000_000);need(p.sha(blob)==PARENT_ZIP_SHA,"not exact B198 package")
    expected={prev.CANDIDATE:PARENT_SHA,prev.ROLLBACK:prev.PARENT_SHA,
              prev.prev.ROLLBACK:prev.prev.PARENT_SHA,prev.prev.parent.ROLLBACK:prev.prev.parent.ROLLBACK_SHA}
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        need(len(z.namelist())==5 and set(z.namelist())==set(expected)|{prev.REPORT},"B198 members differ")
        result={}
        for n,h in expected.items():
            b=z.read(n);need(len(b)==699956 and p.sha(b)==h,"parent/rollback differs: "+n);result[n]=b
    return result
def build(parent_path,native_path,parent_native):
    originals=read_parent(parent_path);previous=originals.pop(prev.CANDIDATE)
    linked,diffs,evidence=native(native_path,parent_native)
    logical,parts=p.fw.parse(previous,prev.IDENTITY)
    plain=p.fw.decrypt_flash(parts[0]["raw"]);before=p.layout(plain)
    old=plain[p.APP:p.APP+167184]
    need(old.count(prev.IDENTITY.encode())==2 and p.sha(old.replace(prev.IDENTITY.encode(),p.PLACE))==prev.APP_SHA and
         plain[p.APP+167184:p.BANK]==b"\xff"*184784 and
         p.sha(plain[p.BANK:p.END])==prev.prev.parent.BANK_SHA and
         p.sha(parts[0]["raw"][p.BANK:p.END])==prev.prev.parent.RAW_SHA,"FM825 parent or bank differs")
    out=bytearray(p.splice(plain,linked,plain[p.BANK:p.END]))
    code=out[p.APP:p.APP+len(linked)]
    need(code.count(p.IDENTITY.encode())==2,"identity sites")
    out[p.APP:p.APP+len(linked)]=code.replace(p.IDENTITY.encode(),IDENTITY.encode())
    p.fw.set_jlfs_crc(out,0x4020,out[p.APP:p.CFG])
    p.fw.set_jlfs_crc(out,0x4000,out[0x4020:p.CFG+p.CFG_LEN])
    after=p.layout(out)
    need(all(before[k][f]==after[k][f] for k in before for f in ("name","offset","length","attr")),"JLFS layout changed")
    need(out[:0x4000]==plain[:0x4000] and out[p.BANK:]==plain[p.BANK:] and
         out[p.APP:p.APP+len(linked)].replace(IDENTITY.encode(),p.PLACE)==linked and
         out[p.APP+len(linked):p.BANK]==b"\xff"*184128,"protected bytes differ")
    candidate=prev.prev.parent.old.wrap(previous,logical,parts,bytes(out),parts[0]["raw"][p.BANK:p.END],IDENTITY)
    report={"status":"PACKAGED REVIEW ONLY — DO NOT FLASH","identity":IDENTITY,
        "candidate_sha256":p.sha(candidate),"parent_sha256":PARENT_SHA,"rollback_sha256":PARENT_SHA,
        "native_zip_sha256":ZIP_SHA,"native_app_sha256":PIN["StageBK9_FM808_APP_LINK_ONLY.bin"],
        "native_elf_sha256":PIN["StageBK9_FM808_REVIEW_ONLY.elf"],
        "native_app_bytes":167840,"free_static_ram_bytes":10448,"gap_to_BBD1_bytes":184128,
        "fast_sram_bytes":10588,"ram_byte_differences":diffs,"ram_relocations_independently_reviewed":False,
        "custom_BBD1_sha256":prev.prev.parent.BANK_SHA,"custom_encrypted_BBD1_sha256":prev.prev.parent.RAW_SHA,
        "protected_boot_cfg_tail_and_seven_UFW_members_unchanged":True,"both_JLFS_CRCs_valid":True,
        "song_and_ABC_DX7_not_embedded":True,"updater_VM_preservation_proven":False,
        "independent_boot_recovery_proven":False,"flash_approved":False,"device_access":False}
    payload={CANDIDATE:candidate,ROLLBACK:previous,**originals,REPORT:(json.dumps(report,indent=2,sort_keys=True)+"\n").encode(),**evidence}
    return payload,report
def publish(payload,report):
    DEST.mkdir(parents=True,exist_ok=True);need(not DEST.is_symlink() and not DEST.parent.is_symlink(),"unsafe output folder")
    path=DEST/("fwsc-"+report["candidate_sha256"]+".zip")
    with tempfile.TemporaryDirectory(prefix=".b200-",dir=DEST) as td:
        stage=Path(td)/"review.zip"
        with zipfile.ZipFile(stage,"x",zipfile.ZIP_DEFLATED) as z:
            for n,b in payload.items():z.writestr(n,b)
        if not path.exists():os.link(stage,path)
        need(not path.is_symlink(),"unsafe ZIP")
        with zipfile.ZipFile(path) as z:
            need(z.namelist()==list(payload) and all(z.read(n)==b for n,b in payload.items()),"published ZIP differs")
    return path
def find_native():
    paths=sorted(ui.DEST.glob("source-*/"+ZIPNAME))+[Path.home()/"Downloads"/ZIPNAME]
    matches=[x for x in paths if x.is_file() and not x.is_symlink() and p.sha(p.read(x,4_000_000))==ZIP_SHA]
    need(bool(matches),"exact B199 ZIP missing; use --native");return matches[0]
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--package-review-only",action="store_true",required=True)
    ap.add_argument("--native",type=Path)
    ap.add_argument("--parent-native",type=Path,default=prev.NATIVE)
    ap.add_argument("--parent",type=Path,default=prev.DEST/("fwsc-"+PARENT_SHA+".zip"))
    a=ap.parse_args()
    try:
        print("UPLOAD:",publish(*build(a.parent,a.native or find_native(),a.parent_native)))
        print("NO REBUILD / NO DEVICE ACCESS / DO NOT FLASH");return 0
    except Exception as e:print("STOP:",e,file=sys.stderr);return 1
if __name__=="__main__":raise SystemExit(main())
