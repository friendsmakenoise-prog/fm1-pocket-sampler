#!/usr/bin/env python3
"""B329 full B326 CPU1 startup path source/machine-code gate. NO FLASH.

The B313 main source has no b251_start_review() caller, but the separately
linked and nine-hooked AUTO overlay DOES. A main-only source audit would
incorrectly report CPU1 dormant; verify the ACTUAL linked application.
The independent owner ZIP includes a deeper ELF32 .symtab/call audit.
"""
from __future__ import annotations
import argparse,hashlib,json,pathlib,zipfile

ROOT=pathlib.Path(__file__).resolve().parents[1]
INPUT="B326_B323_GAIN_B317_C0HX_COMPACT_NATIVE_EMULATOR_REVIEW_ONLY.zip"
ZIP_SHA="327183a2917350d20a0232a621727995735cd14fab2dad7dbe5e310c0fa7c2ec"
MAIN_SOURCE_SHA="f4a59e566d821044779fe7df5710ed18cff718e42ea65a16b7c2769d97bd7fb2"
NATIVE_APP_SHA="e84cc0b02ee298da13c80732342ab8336eb02ed63c4482b852362f6ee1b8cc7f"
APP_BASE=0x02000120
START_PC=0x0202cf7a
START_DEST=0x0201e722
AUTO_START=0x0202c978
PARENT_BYTES=182360
AUTO_BYTES=2540
SITES={
 "b265_prepare":("show_normal",0x0201cdb4,0x0202c978),
 "b265_poll":("bb_audio_service",0x0201aff4,0x0202d004),
 "b265_flash_quiet":("b251_quiet",0x0201eae2,0x0202ca7c),
 "b265_audio_quiet":("b251_quiet",0x02000cea,0x0202cab2),
}
def sha(data:bytes)->str:return hashlib.sha256(data).hexdigest()
def need(ok:bool,msg:str):
    if not ok:raise ValueError("STOP B329: "+msg)
def call(pc:int,target:int)->bytes:
    delta=target-pc-4
    need(delta%2==0 and -(1<<22)<=delta<(1<<22),"unaligned/out-of-range CALL")
    v=(delta//2)&0x3fffff
    return bytes([0x80|((v>>16)&0x3f),0xea,v&255,(v>>8)&255])
def audit(zip_path:pathlib.Path)->dict:
    need(zip_path.is_file() and sha(zip_path.read_bytes())==ZIP_SHA,
         "exact owner B326 archive SHA mismatch")
    with zipfile.ZipFile(zip_path) as z:
        names=z.namelist()
        need(z.testzip() is None and len(names)==len(set(names)) and
             all(n and not n.startswith("/") and ".." not in n.split("/") for n in names),
             "ZIP damaged/unsafe member")
        receipt=json.loads(z.read("receipt.json"))
        need(receipt.get("guards_pass") is True and
             receipt.get("emulator_cases_passed")==9 and
             receipt.get("musical_hashes_match_B313_and_B323")==45 and
             receipt.get("flash_approved") is False,
             "B326 emulator/flash-approval source evidence changed")
        overlay=z.read("b265_live.c")
        need(sha(overlay)==MAIN_SOURCE_SHA and
             overlay.count(b"if(!b251_start_review()||HELD)b250_audio_fault();")==1 and
             b"if(!writer_active()&&quiet_music())launch();" in overlay and
             b"if(!flash_ok||(bb145_irq_in[1]&8u))DISABLED=1;" in overlay and
             b"current==B265_ON?\"C0HX\"" in overlay and
             b"current==B265_ON&&b313_voice_count!=0u" in overlay,
             "CPU1 startup, musical-action, or status guards drift")
        app=z.read("B326_GAIN_C0HX_COMPACT_APP_REVIEW_ONLY_DO_NOT_FLASH.bin")
        parent=z.read("B313_NATIVE_PARENT_UNCHANGED_REVIEW_ONLY.bin")
        need(sha(app)==NATIVE_APP_SHA and
             len(app)==185128 and len(parent)==PARENT_BYTES,
             "review app / parent size or SHA changed")
        # Auto .text from the real JieLi native ELF was independently
        # audited with a full ELF section reader in the owner ZIP.
        auto=z.read("B314_AUTO_READOUT_REVIEW_ONLY.elf")
        need(auto[:5]==b"\x7fELF\x01" and auto[5]==1,
             "not a native 32-bit little endian JieLi ELF")
        # Read actual ELF32 e_shoff and native 40-byte section descriptors.
        import struct
        shoff=struct.unpack_from("<I",auto,32)[0]
        section_count=struct.unpack_from("<H",auto,48)[0]
        need(section_count==5 and shoff+section_count*40<=len(auto),
             "PI32 ELF section table changed")
        # Section 1 is the accepted, SHA-pinned native AUTO .text.
        section=struct.unpack_from("<IIIIIIIIII",auto,shoff+40)
        address,start,nbytes=section[3],section[4],section[5]
        need(address==AUTO_START and nbytes==AUTO_BYTES and
             auto[start:start+nbytes]==app[PARENT_BYTES:PARENT_BYTES+nbytes],
             "original AUTO .text not linked exactly")
        need(auto[start+START_PC-AUTO_START:start+START_PC-AUTO_START+4]==call(START_PC,START_DEST),
             "compiled launch() no longer calls original CPU1 startup")
        hooks=json.loads(z.read("b326_nine_original_sites.json"))
        need(len(hooks)==9 and len({r["address"] for r in hooks})==9,
             "native nine CALL windows changed")
        for name,(old,pc,target) in SITES.items():
            rows=[r for r in hooks if r["replacement"]==name]
            need(len(rows)==1 and rows[0]["original"]==old and
                 int(rows[0]["address"],16)==pc and
                 int(rows[0]["destination"],16)==target and
                 rows[0]["after"]==call(pc,target).hex() and
                 app[pc-APP_BASE:pc-APP_BASE+4]==call(pc,target),
                 "mandatory boot/audio/flash lifecycle hook missing "+name)
        need(sum(r["replacement"]=="bb903_text" for r in hooks)==2 and
             sum(r["replacement"]=="b265_footer" for r in hooks)==2 and
             sum(r["replacement"]=="b271_filter" for r in hooks)==1,
             "audio/filter/display hooks changed")
    return {
       "status":"PASS B329 EXACT B326 NATIVE CPU1 ACTIVATION PATH / REVIEW ONLY",
       "owner_B326_sha256":ZIP_SHA,
       "native_launch_to_CPU1_start_call_pc":hex(START_PC),
       "native_CPU1_start_target":hex(START_DEST),
       "startup_reachable_via_b265_poll_musical_action":True,
       "boot_select_and_power_audio_writer_guards_present":True,
       "audio_and_flash_quiet_hooks_present":True,
       "original_mailbox_and_20byte_link_unchanged":True,
       "native_emulator_cases_reference":9,
       "musical_state_hashes_reference":45,
       "physical_FM857_CPU1_active_proven":False,
       "physical_FM858_CPU1_active_proven":False,
       "CPU1_job_WCET_calibrated":False,
       "adaptive_cpu0_second_voice_enabled":False,
       "firmware_generated":False,"flash_approved":False,"device_access":False
    }
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--b326-zip",type=pathlib.Path)
    a=p.parse_args()
    places=([a.b326_zip] if a.b326_zip is not None else [])+[
        ROOT/"hardware/ac791n/build"/INPUT,
        pathlib.Path.home()/"Downloads"/INPUT,
        pathlib.Path("/mnt/data")/INPUT]
    original=next((p for p in places if p is not None and p.is_file() and
                   sha(p.read_bytes())==ZIP_SHA),None)
    need(original is not None,"exact accepted B326 ZIP absent")
    print(json.dumps(audit(original),sort_keys=True,indent=2))
if __name__=="__main__":main()
