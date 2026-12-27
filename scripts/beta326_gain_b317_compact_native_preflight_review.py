#!/usr/bin/env python3
"""B326 review-only: integrate verified B323 gain mixer into B317 compact TIMER.

No firmware or USB commands. The candidate is a native program + emulator
source review, NOT a flashable FWSC and NOT a measured cycle improvement.

The original B317 C0HX program overlays are rebuilt with the *actual B323
parent's symbols*; never transplant stale PI32 CALLs, fixed FMUS locations,
or old overlay alias absolute addresses from B313. Original B317 display
features, original non-FMUS seven hooks, and original two direct FMUS calls
are preserved. Every unapproved target, byte, and timing claim fails closed.
"""
from __future__ import annotations
import argparse
import hashlib
import io
import json
import re
import sys
import tempfile
import traceback
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import beta314_owner_visible_timer_pretrial_review as b314
import beta317_hex_timer_compact_pretrial_review as b317
import beta321_native_chop32_target_preflight_review as b321
import beta308_two_voice_emulator_compare as b308

BUILD=ROOT/"hardware/ac791n/build"
B313_NAME="B313_NATIVE_TIMER_PROBE_EMULATOR_PREFLIGHT_REVIEW_ONLY.zip"
B313_SHA="80fc4c09781ddcecd542e3aeaadb45b7210f84951f598c679b49ef4d2fad9a32"
B323_NAME="B323_PI32V2_CHOP_GAIN_MATRIX_EMULATOR_REVIEW_ONLY.zip"
B323_SHA="9c65fae176a6b633522144473d14712d5a4ff1b90b3af6b61cfe0ecad2286264"
B317_NAME="B317_HEX_TIMER_COMPACT_FM858_FWSC_REVIEW_ONLY.zip"
B317_SHA="ae46fa6a1023eff0420dd4070ce8709cdb5670175b4363454802526c56124ae5"
B323_PARENT_SHA="06e77381ed171827afc81a6c0bc0eb59cadb8416110ab6c186a51431c594dafd"
B323_MAIN_SHA="db30f000ce11fee34fac2079a7bc1a871f01d348735ac65085ec55315d5db476"
B317_COMPACT_APP_SHA="67729a30b2313c0401e0e22cc3a1a7cc8f342034ab891f7cf5d9a268e36502f2"
B317_COMPACT_DISPLAY_SHA="f4a59e566d821044779fe7df5710ed18cff718e42ea65a16b7c2769d97bd7fb2"
B317_COMPACT_HEADER_SHA="a285196430127e6ffd328729327e7b4a4f72ff1792e9281e90a56f5bd40b6ab4"
B323_APP_NAME="B313_TIMER_PROBE_REBASED_APP_REVIEW_ONLY_DO_NOT_FLASH.bin"
B323_PARENT_NAME="B313_NATIVE_PARENT_REVIEW_ONLY.bin"
OUTPUT="B326_B323_GAIN_B317_C0HX_COMPACT_NATIVE_EMULATOR_REVIEW_ONLY.zip"
MAX_EXISTING_FM857_EXE=185180
B317_ORIGINAL_COMPACT_BYTES=185128
OPTIMIZE="-Oz"
B317_VARIANT="oz_hex_directfmus_launch"
MAIN_ORIG_GAIN=b"    return bb53_mute[channel]?0:(int32_t)(((int64_t)input*(int64_t)bb53_level[channel])/100);"
MAIN_GAIN32=(b"    if(bb53_mute[channel])return 0;\n"
             b"    int32_t level=(int32_t)bb53_level[channel];\n"
             b"    return (input*level)/100;")
def sha(b:bytes)->str:return hashlib.sha256(b).hexdigest()
def need(ok,msg):
    if not ok:raise ValueError("STOP B326: "+msg)
def locate(name:str,digest:str,explicit:Path|None=None)->Path:
    choices=([explicit] if explicit else
        [BUILD/name,Path.home()/"Downloads"/name,Path("/mnt/data")/name]+
        sorted(BUILD.glob("B3*/"+name))+
        sorted(BUILD.glob("B3*/*/"+name))+
        sorted(BUILD.glob("B2*/"+name)))
    for p in choices:
        if (p is not None and p.is_file() and not p.is_symlink() and
            0<p.stat().st_size<20_000_000 and sha(p.read_bytes())==digest):
            return p
    raise ValueError("STOP B326 exact SHA-pinned archive not found: "+name)
def safezip(path:Path)->zipfile.ZipFile:
    z=zipfile.ZipFile(path)
    names=z.namelist()
    need(z.testzip() is None and len(names)==len(set(names)) and
         all(not n.startswith("/") and ".." not in n.split("/") and
                 "\\" not in n for n in names),
         "input ZIP CRC/duplicate or unsafe name: "+path.name)
    return z
def match_receipts(original, gain, compact)->dict:
    """Strong explicit source, RAM, hook and old compact evidence gates."""
    a=json.loads(original.read("receipt.json"))
    r=json.loads(gain.read("receipt.json"))
    c=json.loads(compact.read("receipt.json"))
    need(a.get("guards_pass") is True and
         a.get("emulator_cases_passed")==9 and
         a.get("flash_approved") is False,"original B313 safety acceptance changed")
    need(r.get("guards_pass") is True and
         r.get("native_compiled") is True and
         r.get("emulator_cases_passed")==9 and
         r.get("b323_chosen_variant")=="signed32" and
         r.get("b323_original_mixer_bytes")==328 and
         r.get("b323_candidate_mixer_bytes")==324 and
         r.get("b323_candidate_mixer_instructions")==106 and
         r.get("b323_musical_hash_fields_match_B313")==45 and
         r.get("cpu1_mailbox_64byte_aligned") is True and
         r.get("original_20_byte_transport_link") is True and
         r.get("native_static_free_ram_bytes")==5856 and
         r.get("adaptive_second_voice_enabled") is False and
         r.get("firmware_generated") is False and
         r.get("flash_approved") is False,
         "B323 independently accepted target-native safety gates changed")
    need(c.get("guards_pass") is True and
         c.get("emulator_cases_passed")==9 and
         c.get("candidate_app_bytes")==B317_ORIGINAL_COMPACT_BYTES and
         c.get("chosen_variant")==B317_VARIANT and
         c.get("flash_approved") is False and
         c.get("hardware_trial_approved") is False,
         "B317 accepted FM858 C0HX wrapper/source gates changed")
    original_main=original.read("main_b300.c")
    gain_main=gain.read("main_b300.c")
    need(sha(original_main)==b314.b308.B300_MAIN_SHA and
         sha(gain_main)==B323_MAIN_SHA and
         original_main.count(MAIN_ORIG_GAIN)==1 and
         gain_main.count(MAIN_GAIN32)==1 and
         gain_main.replace(MAIN_GAIN32,MAIN_ORIG_GAIN,1)==original_main,
         "B323 main changes more than the 1 bounded A/B/C gain function")
    need(sha(gain.read(B323_PARENT_NAME))==B323_PARENT_SHA and
         r["native_parent_bytes"]==len(gain.read(B323_PARENT_NAME))==182360,
         "B323 chosen native parent source or size changed")
    need(sha(compact.read("B316_COMPACT_NATIVE_REVIEW_ONLY_DO_NOT_FLASH.bin"))==
         B317_COMPACT_APP_SHA and
         sha(compact.read(B317_VARIANT+"/b265_live.c"))==B317_COMPACT_DISPLAY_SHA and
         sha(compact.read(B317_VARIANT+"/b314_telemetry.h"))==B317_COMPACT_HEADER_SHA,
         "original B317 compact C0HX source/binary changed")
    origsy=b314.b307.prior.symbols(original.read("symbols.txt").decode())
    newsy=b314.b307.prior.symbols(gain.read("symbols.txt").decode())
    for name,where in (("b228_mb",0x01c1db40),("b228_stack",0x01c1dbc0),
                       ("b228_stack_top",0x01c1e7c0),
                       ("b251_batch",0x01c1e7c0),("link",0x01c1e8f8),
                       ("_bss_end",0x01c1e920)):
        need(b314.b307.prior.sym(origsy,name)==where and
             b314.b307.prior.sym(newsy,name)==where,
             "B323 core mailbox/stack/link RAM drift "+name)
    need(b314.b307.prior.sym(newsy,"b228_stack_top")-
         b314.b307.prior.sym(newsy,"b228_stack")==3072,
         "CPU1 stack geometry changed")
    old_hooks=a["original_nine_calls"];new_hooks=r["original_nine_calls"]
    restored=json.loads(compact.read(B317_VARIANT+"/b314_nine_hooks.json"))
    need(len(old_hooks)==len(new_hooks)==len(restored)==9 and
         len({x["address"] for x in new_hooks})==9 and
         all((u["original"],u["replacement"])==
             (v["original"],v["replacement"]) for u,v in zip(old_hooks,new_hooks)),
         "B323 source changed nine semantic call sites")
    need(sum(x["replacement"]=="bb903_text" for x in restored)==2 and
         sum(x["replacement"]=="b265_footer" for x in restored)==2 and
         sum(x["replacement"]=="bb903_text" and
             x["original"]=="bb903_text" for x in restored)==2,
         "B317 saved direct-FMUS source gates changed")
    parent=gain.read(B323_PARENT_NAME);app=gain.read(B323_APP_NAME)
    need(len(app)==185276 and sha(app)==r["candidate_native_app_sha256"],
         "B323 9-hook original rebuilt program drift")
    for h in new_hooks:
        pc=int(h["address"],16);off=pc-b314.APP
        need(parent[off:off+4].hex()==h["before"] and
             app[off:off+4].hex()==h["after"],
             "B323 native symbol/source CALL window changed "+h["address"])
    return dict(newsy=newsy,origsy=origsy,oldhooks=old_hooks,
                newhooks=new_hooks,b317hooks=restored,
                b323_parent=parent,b323_source_app=app,
                original_main_sha256=sha(original_main),
                accepted_9_case_parity=True)
def projection(original,gain,state):
    """Derive a logical read-only B313 source archive with exact B323 parent.

    Only a few *known* B313 fields are projected, not user NOR banks:
    - 182360-byte B323 native CPU0/CPU1 parent
    - 185276-byte B323 already nine-hooked app
    - B323 nine-hook manifest+real boot hook
    - 53 compiler/linker AUTO symbol aliases rebased to actual B323 ELF
    The original approved B313 music/FX source and headers are unchanged.
    """
    text=original.read("auto_overlay.ld").decode()
    aliases=re.findall(r"^([A-Za-z_]\w*) = (0x[0-9a-fA-F]+);$",text,re.M)
    need(len(aliases)>=45 and len(aliases)==len({n for n,_ in aliases}),
         "original exact AUTO alias map missing")
    repl=text
    changed=0
    for name,oldaddr in aliases:
        actual=b314.b307.prior.sym(state["newsy"],name)
        originaladdr=b314.b307.prior.sym(state["origsy"],name)
        need(int(oldaddr,16)==originaladdr,
             "old exact B313 overlay source alias map drift "+name)
        if actual!=originaladdr:changed+=1
        line=f"{name} = {oldaddr};"
        replaced=f"{name} = {hex(actual)};"
        need(repl.count(line)==1,"nonunique alias line "+name)
        repl=repl.replace(line,replaced,1)
    need(changed>0 and changed<20,
         "B323 symbol relocation unexpected, refuse original-address reuse")
    need(len(re.findall(r"^([A-Za-z_]\w*) = (0x[0-9a-fA-F]+);$",repl,re.M))==len(aliases),
         "B323 rebased original aliases lost entries")
    receipt=json.loads(gain.read("receipt.json"))
    # Source archive adapter, never mutate owner ZIP or install files.
    overrides={
        "auto_overlay.ld":repl.encode(),
        B323_PARENT_NAME:state["b323_parent"],
        B323_APP_NAME:state["b323_source_app"],
        "receipt.json":(json.dumps(receipt,sort_keys=True)+"\n").encode()
    }
    class Archive:
        def read(self,name):return overrides[name] if name in overrides else original.read(name)
    return Archive(),changed
def direct_fmus_restore(stage:Path,state:dict,build:dict)->dict:
    hooks=json.loads((stage/"b314_nine_hooks.json").read_text())
    old=state["b317hooks"];current=state["newhooks"]
    need(len(hooks)==len(old)==len(current)==9,
         "accepted 9 CALLs have changed during rebase")
    parent=state["b323_parent"]
    app=bytearray(build["_candidate_app"])
    restored=[];active=[]
    for i,(oldrow,h,original) in enumerate(zip(old,hooks,current)):
        pc=int(h["address"],16);off=pc-b314.APP
        need(h["original"]==original["original"] and
             h["replacement"]==original["replacement"] and
             h["address"]==original["address"] and
             parent[off:off+4].hex()==h["before"] and
             app[off:off+4].hex()==h["after"],
             "B326 compiler retargeted unapproved native CALL "+str(i))
        if oldrow["replacement"]=="bb903_text":
            need(oldrow["original"]==h["original"]=="bb903_text" and
                 h["replacement"]=="b265_footer",
                 "B317 restored FMUS call semantics have changed")
            app[off:off+4]=parent[off:off+4]
            h["replacement"]="bb903_text"
            h["destination"]=hex(b314.b307.prior.sym(state["newsy"],"bb903_text"))
            h["after"]=h["before"]
            restored.append((oldrow["address"],h["address"]))
        else:
            need(oldrow["replacement"]==h["replacement"],
                 "seven active C0HX/filter hooks changed")
            active.append(h["address"])
    need(len(restored)==2 and len(active)==7 and
         [int(y,16) for x,y in restored]==
         [int(x["address"],16) for x in current
             if x["original"]=="bb903_text"][2:],
         "new B323 direct-FMUS calls not mapped by semantic ordinal")
    for h in hooks:
        pc=int(h["address"],16);off=pc-b314.APP
        before=parent[off:off+4]
        if h["replacement"]=="bb903_text":
            need(app[off:off+4]==before,"FMUS direct original CALL changed")
        else:
            dest=int(h["destination"],16)
            need(app[off:off+4]==b314.b307.prior.op_call(pc,dest),
                 "JieLi PI32/ABI overlay CALL not correctly reencoded")
    allowed={int(h["address"],16)-b314.APP+j for h in hooks for j in range(4)}
    diff={i for i,(x,y) in enumerate(zip(parent,app)) if i<len(parent) and x!=y}
    need(diff<=allowed and
         not any(i in diff for _,newpc in restored for i in
                 range(int(newpc,16)-b314.APP,int(newpc,16)-b314.APP+4)),
         "B326 new main changed outside seven C0HX + filter CALL sites")
    need(len(app)<=MAX_EXISTING_FM857_EXE and
         len(app)>=len(parent) and
         app.count(b"FM-1_994")==2 and
         b"FM-1_857" not in app,
         "B326 would overrun FM857's occupied executable suffix")
    (stage/"B326_GAIN_C0HX_COMPACT_APP_REVIEW_ONLY_DO_NOT_FLASH.bin").write_bytes(app)
    # Keep B314/B317 legacy evidence names truthful after restoring the
    # two direct native FMUS calls; never leave a stale nine-patched app.
    (stage/"B314_REBASED_APP_REVIEW_ONLY_DO_NOT_FLASH.bin").write_bytes(app)
    (stage/"b314_nine_hooks.json").write_text(
        json.dumps(hooks,indent=2,sort_keys=True)+"\n")
    (stage/"b326_nine_original_sites.json").write_text(
        json.dumps(hooks,indent=2,sort_keys=True)+"\n")
    build.update(_candidate_app=app,rebased_app_sha256=sha(app),
                 rebased_app_bytes=len(app),
                 original_fmus_native_calls_preserved=2,
                 new_auto_filter_calls_applied=7,
                 original_nine_sites_verified=True)
    return dict(
       restored_old_to_new_original_fmus_calls=restored,
       original_seven_c0hx_and_filter_calls=active,
       actual_changed_native_parent_bytes=len(diff),
       native_parent_sha256=sha(parent),
       candidate_app_sha256=sha(app),
       candidate_app_bytes=len(app),
       existing_fm857_occupied_app_bytes=MAX_EXISTING_FM857_EXE,
       unclaimed_executable_suffix_bytes=MAX_EXISTING_FM857_EXE-len(app),
       zero_unauthorized_main_modifications=True)
def emu_to_B323_and_B313(stage:Path,z313,z323,proxy,build,state):
    sy=state["newsy"]
    evidence=b314.emulator(stage,proxy,bytes(build["_candidate_app"]),sy,
                           build["_boot_hook"])
    need(evidence.get("emulator_cases_passed")==9 and
         evidence.get("all_nine_audio_voice_drum_gain_state_hashes_match_b313") is True,
         "B326 emulator parity with B313 source rejected")
    with zipfile.ZipFile(io.BytesIO(z323.read(
         "B313_NINE_CASE_NATIVE_EMULATOR_REVIEW_ONLY.zip"))) as oz, \
         zipfile.ZipFile(stage/"B314_NINE_CASE_NATIVE_EMULATOR_REVIEW_ONLY.zip") as nz:
        need(oz.testzip() is None and nz.testzip() is None,
             "B323/B326 emulator ZIP CRC")
        ref=json.loads(oz.read("receipt.json"))
        new=json.loads(nz.read("receipt.json"))
        checked=b308.compare(ref,new)
        need(len(checked)==9 and sum(len(v) for v in checked.values())==45,
             "B326 emulator 45-field direct B323 parity")
        got={v["name"]:v for v in new["cases"]}
        need(got["parallel_digest_fault"]["words"]["first_failure"]==6,
             "CPU1 fault fail-closed code changed")
    (stage/"B326_DIRECT_B323_45_FIELD_MUSICAL_PARITY.json").write_text(
        json.dumps(checked,sort_keys=True,indent=2)+"\n")
    return dict(emulator_cases_passed=9,
                musical_hashes_match_B313_and_B323=45,
                digest_fault_fail_closed_code=6)
def main()->int:
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--b313-zip",type=Path)
    p.add_argument("--b323-zip",type=Path)
    p.add_argument("--b317-zip",type=Path)
    p.add_argument("--source-only",action="store_true",
                   help="Perform offline authenticated cross-archive adapter; no compiler/emulator")
    args=p.parse_args()
    paths=[
        locate(B313_NAME,B313_SHA,args.b313_zip),
        locate(B323_NAME,B323_SHA,args.b323_zip),
        locate(B317_NAME,B317_SHA,args.b317_zip)]
    result=dict(status="STOP B326 incomplete",guards_pass=False,
                firmware_generated=False,flash_approved=False,
                native_cycle_improvement_measured=False,
                physical_sample_C_crackle_fixed=False,
                adaptive_second_voice_enabled=False,
                device_access=False,hardware_timer_calibrated=False,
                physical_nor_journal_verified=False)
    BUILD.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix="B326_GAIN_C0HX_PRETRIAL_",dir=BUILD))
    try:
        with safezip(paths[0]) as z313, safezip(paths[1]) as z323, safezip(paths[2]) as z317:
            state=match_receipts(z313,z323,z317)
            proxy,moved=projection(z313,z323,state)
            result.update(
                source_B313_SHA256=B313_SHA,
                source_B323_SHA256=B323_SHA,
                source_B317_SHA256=B317_SHA,
                original_B317_C0HX_program_bytes=B317_ORIGINAL_COMPACT_BYTES,
                relocated_overlay_alias_symbols=moved,
                verified_rebased_CPU0_CPU1_parent_sha256=B323_PARENT_SHA,
                original_gain_only_source_delta=True,
                exact_B317_C0HX_source_preserved=True)
            if args.source_only:
                result.update(status="PASS B326 3 ACCEPTED ARCHIVES / B323 SYMBOL REBASE SOURCE-ONLY / NO FWSC",
                              guards_pass=True,pi32v2_compiled=False,
                              emulator_cases_passed=0)
            else:
                src=b314.patch_footer(z313.read("b265_live.c"))
                amended=b317.display_transform(src,launch=True,quiet=False,
                           label=B317_VARIANT)
                need(sha(amended)==B317_COMPACT_DISPLAY_SHA,
                     "C0HX modified gain integration would alter exact B317 display code")
                header=b317.telemetry_header(True)
                need(sha(header)==B317_COMPACT_HEADER_SHA,
                     "exact B317 hex TIMER header drift")
                build=b314.native_overlay(stage,proxy,state["newsy"],header,
                            optimize=OPTIMIZE,source_transform=lambda _:amended)
                result.update(direct_fmus_restore(stage,state,build))
                result.update(emu_to_B323_and_B313(stage,z313,z323,proxy,build,state))
                result.update(status="PASS B326 B323 GAIN + B317 C0HX 7+2 CALLS + 45 EMULATOR HASHES / NO FWSC",
                              guards_pass=True,
                              pi32v2_compiled=True,
                              original_CPU1_mailbox_64byte_aligned=True,
                              original_20byte_transport_link_preserved=True,
                              original_static_free_ram_bytes=5856)
    except (Exception,SystemExit) as exc:
        result.update(status="STOP B326: "+type(exc).__name__+": "+str(exc),
                      guards_pass=False)
        (stage/"error_traceback.txt").write_text(traceback.format_exc())
    (stage/"receipt.json").write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    (stage/"README_REVIEW_ONLY.txt").write_text(
        "B326: integrative native-code + 9-case emulator research only.\n"
        "Review binary has FM-1_994 placeholder; it is NOT firmware and\n"
        "MUST NEVER be used with M-UPGRADE. FM857 remains installed.\n"
        "No validation of current NOR, project journal or real timing.\n"
        "Even a smaller executable is NOT proof of faster Sample C playback.\n"
        "B317 185128-byte original C0HX FM858 remains separately REVIEW ONLY.\n")
    artifact=stage/OUTPUT
    allow={".txt",".log",".json",".c",".h",".elf",".ld",".bin",".zip"}
    with zipfile.ZipFile(artifact,"w",zipfile.ZIP_DEFLATED) as out:
        for source in sorted(stage.iterdir()):
            if source.is_file() and source!=artifact and source.suffix in allow:
                out.write(source,source.name)
    with zipfile.ZipFile(artifact) as z:
        need(z.testzip() is None,"B326 output CRC failure")
    print(result["status"])
    print("UPLOAD:",artifact)
    print("NO FWSC / NO FLASH / NO DEVICE ACCESS")
    return 0 if result["guards_pass"] else 1
if __name__=="__main__":raise SystemExit(main())
