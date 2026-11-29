#!/usr/bin/env python3
"""FM825 review-only package from the exact independently audited B197 ZIP."""
from pathlib import Path
import argparse,io,json,os,sys,tempfile,zipfile
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import beta196_fm824_packed_transfer_package as prev
p=prev.p
IDENTITY="FM-1_825"
PARENT_SHA="c9af0d0410953d1300a3dc6d7797622c9b369ad987767616de03c80b82c4254d"
SOURCE_SHA="6acfbc84df5d119db2fabc42d356a9bd085fe5eb7d1e08b82d83bb50a81aea1a"
APP_SHA="365ff90a1a373ab3089a636103da0d1686f850df3b086accc9dd32253d03059b"
ELF_SHA="0b77161ee7e6424aea4b361d3f4767602408c180ac8be917113b84680c19c6a2"
ZIP_SHA="53190e1f2290d2a8f9aa4429968b651c09d34795b94cb6b1112d59339a717504"
ZIPNAME="Beta197_Packed_Drum_REVIEW_ONLY_DO_NOT_FLASH.zip"
NATIVE=ROOT/"hardware/ac791n/build/beta197_packed_drum_review"/("source-"+SOURCE_SHA)/ZIPNAME
DEST=ROOT/"hardware/ac791n/build/beta198_fm825_packed_drum_review"
CANDIDATE="FM825_Beta198_Packed_Drum_REVIEW_ONLY_DO_NOT_FLASH.fwsc"
ROLLBACK="FM824_Beta196_Exact_Rollback.fwsc"
REPORT="Beta198_FM825_Packed_Drum_Review.json"
PIN={
"B197_PACKED_DRUM_REVIEW_ONLY_DO_NOT_FLASH.c":SOURCE_SHA,
"beta197_packed_drum_native_review.inc":"9d6414dce229082ac4e847e97faeaca497e0444bbac45a8c2ea9eae0f39c5ed2",
"beta197_packed_drum_core.h":"6f637782b4d0410e79410713dfede999c7f265cdd4fd2652f86639e33273603d",
"beta195_packed_restore_native_review.inc":"6cf3b5728c49ffc225b3a9562101b73633efaff29fef435d1f076a0b05331161",
"beta195_packed_restore_core.h":"5aca72da30acb400200efd04ee00c2ed3a7080137cf324f96ae7d60dc70a93b9",
"beta195_packed_bank_native_review.inc":"2f80c02fd53cd23b6576ae69eda5d28bb91f7ef239354c7e4ee42a3aaaa0e5d5",
"StageBK9_FM808_REVIEW_ONLY.elf":ELF_SHA,
"StageBK9_FM808_APP_LINK_ONLY.bin":APP_SHA,
"sections.txt":"2fe3684fa00505de580e06ae2fb300aae6fe751b1e08a0fc957480703b14397b",
"symbols.txt":"424f296d6b3594b6e299702e2f6f23b33af0a261a9869c9c9eb83172281b21e6",
"ram_disassembly.txt":"a9c6beb9b4a693cf0234bd6306d4f16267d53cf94ff19a5638a5532f5fb046a6",
"Beta197_Packed_Drum_Review.json":"90a9ea3e6b367ba6455b2f25f0b9db7fc75f8aa381dde175e2ce0129a59127b6"}
def need(ok,msg):
    if not ok:raise RuntimeError("STOP B198: "+msg)
def native(path):
    blob=p.read(path,4_000_000)
    need(p.sha(blob)==ZIP_SHA,"not exact uploaded B197 review ZIP")
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        need(len(z.namelist())==len(PIN) and set(z.namelist())==set(PIN),"B197 members differ")
        for name,digest in PIN.items():
            need(z.getinfo(name).file_size<=2_000_000 and p.sha(z.read(name))==digest,"B197 member changed: "+name)
        code=z.read("StageBK9_FM808_APP_LINK_ONLY.bin")
        meta=json.loads(z.read("Beta197_Packed_Drum_Review.json"))
    need(len(code)==167184 and code[:4]==bytes.fromhex("04818000") and code.count(p.PLACE)==2 and
        all(code.count(m)==1 for m in (b"B195 PACKED BANK RESTORE REVIEW",b"B197 PACKED DRUM REVIEW",b"BB89 FULL FX PROJECT RECALL 782")) and
        meta["fast_sram_code_bytes"]==10588 and meta["native_budget"]["passes_both_hard_gates"] is True and
        meta["native_budget"]["actual_static_RAM_free_bytes"]==10464 and
        meta["native_budget"]["actual_gap_to_original_BBD1_bytes"]==184784 and
        meta["flash_approved"] is False,"native evidence mismatch")
    return code
def read_parent(path):
    with zipfile.ZipFile(io.BytesIO(p.read(path,4_000_000))) as z:
        expected={prev.CANDIDATE:PARENT_SHA,prev.ROLLBACK:prev.PARENT_SHA,prev.parent.ROLLBACK:prev.parent.ROLLBACK_SHA}
        need(len(z.namelist())==4 and set(z.namelist())==set(expected)|{prev.REPORT},"unexpected B196 package")
        result=[]
        for n,h in expected.items():
            need(z.getinfo(n).file_size==699956,"parent size")
            b=z.read(n);need(p.sha(b)==h,"parent/rollback differs: "+n);result.append(b)
        return result
def build(parent_path,native_path):
    previous,older,original=read_parent(parent_path)
    linked=native(native_path)
    logical,parts=p.fw.parse(previous,prev.IDENTITY)
    plain=p.fw.decrypt_flash(parts[0]["raw"]);before=p.layout(plain)
    old=plain[p.APP:p.APP+164768]
    need(old.count(prev.IDENTITY.encode())==2 and
        p.sha(old.replace(prev.IDENTITY.encode(),p.PLACE))==prev.APP_SHA and
        plain[p.APP+164768:p.BANK]==b"\xff"*187200 and
        p.sha(plain[p.BANK:p.END])==prev.parent.BANK_SHA and
        p.sha(parts[0]["raw"][p.BANK:p.END])==prev.parent.RAW_SHA,"FM824 parent or bank changed")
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
        out[p.APP+len(linked):p.BANK]==b"\xff"*184784,"protected bytes differ")
    candidate=prev.parent.old.wrap(previous,logical,parts,bytes(out),parts[0]["raw"][p.BANK:p.END],IDENTITY)
    report={"status":"PACKAGED REVIEW ONLY — DO NOT FLASH","identity":IDENTITY,
        "candidate_sha256":p.sha(candidate),"parent_sha256":PARENT_SHA,"rollback_sha256":PARENT_SHA,
        "FM823_rollback_sha256":p.sha(older),"FM821_rollback_sha256":p.sha(original),
        "native_zip_sha256":ZIP_SHA,"native_source_sha256":SOURCE_SHA,"native_elf_sha256":ELF_SHA,
        "native_sha256":APP_SHA,"native_app_bytes":167184,"fast_sram_bytes":10588,
        "free_static_ram_bytes":10464,"gap_to_BBD1_bytes":184784,
        "sram_exception":"exact audited B197 only; entire .ram_text differs from B195 by one relocation byte at offset 0x7e (bb66_raw +16); no generic guard relaxation",
        "custom_BBD1_sha256":prev.parent.BANK_SHA,"custom_encrypted_BBD1_sha256":prev.parent.RAW_SHA,
        "both_JLFS_CRCs_valid":True,"protected_boot_cfg_tail_and_seven_UFW_members_unchanged":True,
        "physical_packed_drum_write_proven":False,"browser_drum_writer_enabled":False,
        "single_copy_drum_write_power_loss_atomic":False,"independent_boot_recovery_proven":False,
        "updater_VM_preservation_proven":False,"song_and_ABC_DX7_not_embedded":True,
        "flash_approved":False,"device_access":False}
    return candidate,previous,older,original,report
def publish(candidate,rollback,older,original,report):
    DEST.mkdir(parents=True,exist_ok=True)
    need(not DEST.is_symlink() and not DEST.parent.is_symlink(),"unsafe output folder")
    path=DEST/("fwsc-"+report["candidate_sha256"]+".zip")
    payload={CANDIDATE:candidate,ROLLBACK:rollback,prev.ROLLBACK:older,prev.parent.ROLLBACK:original,REPORT:(json.dumps(report,indent=2,sort_keys=True)+"\n").encode()}
    with tempfile.TemporaryDirectory(prefix=".b198-",dir=DEST) as td:
        stage=Path(td)/"review.zip"
        with zipfile.ZipFile(stage,"x",zipfile.ZIP_DEFLATED) as z:
            for n,b in payload.items():z.writestr(n,b)
        if not path.exists():os.link(stage,path)
        need(not path.is_symlink(),"unsafe output ZIP")
        with zipfile.ZipFile(path) as z:
            need(z.namelist()==list(payload) and all(z.read(n)==b for n,b in payload.items()),"published ZIP differs")
    return path
def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--package-review-only",action="store_true",required=True)
    ap.add_argument("--native",type=Path,default=NATIVE)
    ap.add_argument("--parent",type=Path,default=prev.DEST/("fwsc-"+PARENT_SHA+".zip"))
    a=ap.parse_args(argv)
    try:
        print("UPLOAD:",publish(*build(a.parent,a.native)))
        print("NO REBUILD / NO DEVICE ACCESS / DO NOT FLASH");return 0
    except (OSError,ValueError,RuntimeError,KeyError,TypeError,zipfile.BadZipFile) as e:
        print("STOP:",e,file=sys.stderr);return 1
if __name__=="__main__":raise SystemExit(main())
