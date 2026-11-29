#!/usr/bin/env python3
"""FM824 B195 exact-artifact review package, not approval to install.
The generic native build SRAM guard remains unchanged. Only the owner-linked
and independently reviewed binary/ELF/source/disassembly hashes are accepted.
"""
from pathlib import Path
import argparse,io,json,sys,zipfile,os,tempfile
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import beta192_fm823_project_repair_package as parent
p=parent.p
IDENTITY="FM-1_824"
PARENT_SHA="5f35628cb9e4c2a694b0a1420890f7c439954475a498d1b59ae50cec67f009f6"
SOURCE_SHA="6974307d6530e553ce700e37561f07fc36d2c7484d2aca84b03155b879710c60"
ELF_SHA="8ec017b814ec075329365e78a569cb913ae3120bd3dbc37a9176fee91cf57461"
APP_SHA="951e9b366f954f933e94a12af4dd745d0e8863a8f1fa98ff0d124050366f929f"
DIS_PIN={
    "B191.elf":parent.PIN["StageBK9_FM808_REVIEW_ONLY.elf"],
    "B195.elf":ELF_SHA,
    "B191_ram_disassembly.txt":"11c70721fd2decaaafeff4923bea9136dde662a293776e4eab2dec89d405d08a",
    "B195_ram_disassembly.txt":"7f6e658468cb51d3ae8ef702d987f4106b8091a8cfc696076b449833394c2439",
    "B191_sections.txt":"bc2f8dafa32d9c34efcca02f88f05306f5c9b9ee605b77e9f323b077e75989e5",
    "B195_sections.txt":"23ff0731713dde7ee26f8bf9a9d0842d3a84fd383ba74fdffa12014bdb0ad934",
    "B191_symbols.txt":"273cd1c152617803104abe974182ff96ba9c5834e9554f5aa4bd49625bc7215b",
    "B195_symbols.txt":"accd4408ff64df0e852925e25545a46494b50f2042fc921601db2835d9164cfd",
    "manifest.json":"292beb0c1119723e5592886bbb780ad9ba96ca431a60e3ea09ef95846496f26c"}
NATIVE=ROOT/"hardware/ac791n/build/beta195_packed_restore_review"/("source-"+SOURCE_SHA)
DIS=ROOT/"hardware/ac791n/build/beta195_sram_diagnostic/Beta195_SRAM_Disassembly_REVIEW_ONLY.zip"
DEST=ROOT/"hardware/ac791n/build/beta196_fm824_packed_transfer_review"
CANDIDATE="FM824_Beta196_Packed_Transfer_REVIEW_ONLY_DO_NOT_FLASH.fwsc"
ROLLBACK="FM823_Beta192_Exact_Rollback.fwsc"
REPORT="Beta196_FM824_Packed_Transfer_Review.json"
def need(ok,msg):
    if not ok:raise RuntimeError("STOP B196: "+msg)
def pinned(path,digest,limit=2_000_000):
    b=p.read(path,limit);need(p.sha(b)==digest,"reviewed bytes changed: "+str(path));return b
def native(folder,dis):
    with zipfile.ZipFile(io.BytesIO(p.read(dis,4_000_000))) as z:
        need(len(z.namelist())==len(DIS_PIN) and set(z.namelist())==set(DIS_PIN),"unexpected disassembly members")
        for n,h in DIS_PIN.items():
            need(z.getinfo(n).file_size<=1_000_000 and p.sha(z.read(n))==h,"disassembly evidence differs: "+n)
    pinned(folder/"B195_PACKED_RESTORE_REVIEW_ONLY_DO_NOT_FLASH.c",SOURCE_SHA)
    pinned(folder/"beta191_bb71_stage_d_fx.c",parent.PIN["beta191_bb71_stage_d_fx.c"])
    pinned(folder/"StageBK9_FM808_REVIEW_ONLY.elf",ELF_SHA)
    code=pinned(folder/"StageBK9_FM808_APP_LINK_ONLY.bin",APP_SHA)
    need(len(code)==164768 and code[:4]==bytes.fromhex("04818000") and
         code.count(b"B195 PACKED BANK RESTORE REVIEW")==1 and
         code.count(b"BB89 FULL FX PROJECT RECALL 782")==1 and code.count(p.PLACE)==2 and
         p.BANK-p.APP-len(code)==187200 and 10480>=3072 and 187200>=4096,
         "audited application/geometry mismatch")
    return code
def read_parent(path):
    with zipfile.ZipFile(io.BytesIO(p.read(path,4_000_000))) as z:
        need(len(z.namelist())==3 and set(z.namelist())=={parent.CANDIDATE,parent.ROLLBACK,parent.REPORT},"unexpected B192 package")
        result=[]
        for n,h in ((parent.CANDIDATE,PARENT_SHA),(parent.ROLLBACK,parent.ROLLBACK_SHA)):
            need(z.getinfo(n).file_size==699956,"parent size")
            b=z.read(n);need(p.sha(b)==h,"parent firmware hash mismatch");result.append(b)
    return result
def build(parent_path,folder,dis):
    previous,original=read_parent(parent_path)
    linked=native(folder,dis)
    logical,parts=p.fw.parse(previous,parent.IDENTITY)
    plain=p.fw.decrypt_flash(parts[0]["raw"]);before=p.layout(plain)
    old=plain[p.APP:p.APP+162496]
    need(old.count(parent.IDENTITY.encode())==2 and
         p.sha(old.replace(parent.IDENTITY.encode(),p.PLACE))==parent.PIN["StageBK9_FM808_APP_LINK_ONLY.bin"] and
         plain[p.APP+162496:p.BANK]==b"\xff"*189472 and
         p.sha(plain[p.BANK:p.END])==parent.BANK_SHA and
         p.sha(parts[0]["raw"][p.BANK:p.END])==parent.RAW_SHA,"FM823 parent code/custom kit differs")
    out=bytearray(p.splice(plain,linked,plain[p.BANK:p.END]))
    code=out[p.APP:p.APP+len(linked)]
    need(code.count(p.IDENTITY.encode())==2,"identity site count")
    out[p.APP:p.APP+len(linked)]=code.replace(p.IDENTITY.encode(),IDENTITY.encode())
    p.fw.set_jlfs_crc(out,0x4020,out[p.APP:p.CFG])
    p.fw.set_jlfs_crc(out,0x4000,out[0x4020:p.CFG+p.CFG_LEN])
    after=p.layout(out)
    need(all(before[k][f]==after[k][f] for k in before for f in ("name","offset","length","attr")),"JLFS layout changed")
    need(out[:0x4000]==plain[:0x4000] and out[p.BANK:]==plain[p.BANK:] and
         out[p.APP:p.APP+len(linked)].replace(IDENTITY.encode(),p.PLACE)==linked and
         out[p.APP+len(linked):p.BANK]==b"\xff"*187200,"protected bytes changed")
    candidate=parent.old.wrap(previous,logical,parts,bytes(out),parts[0]["raw"][p.BANK:p.END],IDENTITY)
    report={"status":"PACKAGED REVIEW ONLY — DO NOT FLASH","identity":IDENTITY,
        "candidate_sha256":p.sha(candidate),"parent_sha256":PARENT_SHA,"rollback_sha256":PARENT_SHA,
        "original_FM821_rollback_sha256":p.sha(original),"native_sha256":APP_SHA,"native_elf_sha256":ELF_SHA,
        "native_source_sha256":SOURCE_SHA,"native_app_bytes":164768,"fast_sram_bytes":10588,
        "free_static_ram_bytes":10480,"gap_to_BBD1_bytes":187200,
        "sram_exception":"exact B195 ELF/source/app/disassembly hashes only; merged global relocation and input scanner code generation +16 bytes; cycle timing unproven",
        "generic_sram_guard_unchanged":True,"custom_BBD1_sha256":parent.BANK_SHA,
        "custom_encrypted_BBD1_sha256":parent.RAW_SHA,"both_JLFS_CRCs_valid":True,
        "protected_boot_cfg_tail_and_seven_UFW_members_unchanged":True,
        "rollback_exact_FM823":True,"song_and_ABC_DX7_not_embedded":True,
        "physical_packed_write_proven":False,"updater_VM_preservation_proven":False,
        "independent_boot_recovery_proven":False,"flash_approved":False,"device_access":False}
    return candidate,previous,original,report
def publish(candidate,rollback,original,report):
    DEST.mkdir(parents=True,exist_ok=True)
    need(not DEST.is_symlink() and not DEST.parent.is_symlink(),"unsafe output folder")
    path=DEST/("fwsc-"+report["candidate_sha256"]+".zip")
    payload={CANDIDATE:candidate,ROLLBACK:rollback,parent.ROLLBACK:original,REPORT:(json.dumps(report,indent=2,sort_keys=True)+"\n").encode()}
    with tempfile.TemporaryDirectory(prefix=".b196-",dir=DEST) as td:
        stage=Path(td)/"review.zip"
        with zipfile.ZipFile(stage,"x",zipfile.ZIP_DEFLATED) as z:
            for n,b in payload.items():z.writestr(n,b)
        if not path.exists():os.link(stage,path)
        need(not path.is_symlink(),"unsafe published ZIP")
        with zipfile.ZipFile(path) as z:
            need(z.namelist()==list(payload) and all(z.read(n)==b for n,b in payload.items()),"published ZIP differs")
    return path
def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--package-review-only",action="store_true",required=True)
    ap.add_argument("--parent",type=Path,default=parent.DEST/("fwsc-"+PARENT_SHA+".zip"))
    ap.add_argument("--native-dir",type=Path,default=NATIVE)
    ap.add_argument("--disassembly",type=Path,default=DIS)
    a=ap.parse_args(argv)
    try:
        print("UPLOAD:",publish(*build(a.parent,a.native_dir,a.disassembly)))
        print("NO REBUILD / NO DEVICE ACCESS / DO NOT FLASH");return 0
    except (OSError,ValueError,RuntimeError,KeyError,TypeError,zipfile.BadZipFile) as e:
        print("STOP:",e,file=sys.stderr);return 1
if __name__=="__main__":raise SystemExit(main())
