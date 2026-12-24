#!/usr/bin/env python3
"""B316 compact overlay + FM858 FWSC offline source review; NEVER FLASH.

B315 correctly STOPped: the 188 bytes after the original 185,180-byte
FM857 executable are nonblank and must never be overwritten. B316 only
optimizes B314's existing DISPLAY AUTO/filter overlays against the byte-exact
B313 native CPU0/CPU1 parent. It tries several non-audio codegen variants in
one Mac run, rejects anything beyond FM857's original code byte budget,
replays all nine original dual-core emulator cases/45 hashes, and ONLY then
repacks a distinct FM-1_858 firmware wrapper from SHA-pinned original FM857
with independent CRC/NOR preservation and no flash approval.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import shutil
import sys
import tempfile
import traceback
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import beta307_two_voice_native_review as b307
import beta308_two_voice_emulator_compare as b308
import beta314_owner_visible_timer_pretrial_review as b314
import beta315_fm858_timer_fwsc_candidate_review as b315

BUILD=ROOT/"hardware/ac791n/build"
OUTPUT="B316_COMPACT_FM858_TIMER_NATIVE_FWSC_REVIEW_ONLY.zip"
REVIEW_FWSC="FM858_B316_COMPACT_CPU0_TIMER_REVIEW_ONLY_DO_NOT_FLASH.fwsc"
TARGET_BYTES=b315.B304_NATIVE_CODE_BYTES # original FM857 code, not the full JLFS slot
B314_B265_SHA="dc4137cac443bc6f55d30cff7d2227873cd0cfea517d7f0c7693a5f005e9bbbe"
NORMAL_H="#include \"b314_telemetry.h\""
COMPACT_FOOTER=r'''/* B316: identical text/coordinates/statuses, one shared drawing call. */
void __attribute__((noinline,used)) b265_footer(uint16_t *px,uint32_t sy,int32_t x,int32_t y,const char *s,uint16_t color,uint32_t scale){
    if(x==144||x==185){bb903_text(px,sy,x,y,s,color,scale);return;}
    if(x!=75&&x!=114)return;
    unsigned current=state();
    const char *message;
    uint16_t tint=0xffffu;
    char digits[6];
    if(x==75){
        message=current==B265_ON?"C0PK":
            current==B265_FLASH?"FLASH":
            current==B265_WORK?"WORK":
            current==B265_AUDIO?"AUDIO":
            current==B265_POWER?"POWER":"SING";
        tint=current==B265_ON?0x07e0u:0xffe0u;
    }else{
        b314_footer_decimal5(digits,
            current==B265_ON?b313_peak_voice_ticks:gate()[6],
            current==B265_ON?b313_voice_count!=0u:current==B265_WORK);
        message=digits;
    }
    bb903_text(px,sy,x,220,message,tint,1u);
}
'''
# Variants are tried in order, only up to the FM857 original executable size.
# The conservative FIRST variant has byte-identical C source to B314 except
# for the native compiler's -Oz size flag. All later transforms are inverted
# and checked against the accepted B314 display-only source SHA.
VARIANTS=(
    ("oz_original",   "-Oz",False,False,False),
    ("oz_retire_once","-Oz",True, False,False),
    ("os_retire_once","-Os",True, False,False),
    ("oz_shared_footer","-Oz",False,True, False),
    ("oz_shared_retire","-Oz",True, True, False),
    ("os_shared_retire","-Os",True, True, False),
    ("oz_bcd_retire", "-Oz",True, True, True),
    ("os_bcd_retire", "-Os",True, True, True),
)
def sha(raw:bytes)->str:return hashlib.sha256(raw).hexdigest()
def need(ok,msg):
    if not ok:raise ValueError("STOP B316: "+msg)
def display_transform(raw:bytes,retire:bool,compact:bool,variant:str="")->bytes:
    need(sha(raw)==B314_B265_SHA,"B314 accepted display source SHA drift")
    s=raw.decode("utf-8")
    original=s
    if retire:
        anchor="static int retired_clean(void){"
        need(s.count(anchor)==1,"B265 retirement predicate source anchor drift")
        s=s.replace(anchor,
          "static __attribute__((noinline)) int retired_clean(void){",1)
    if compact:
        need(s.count(b314.NEW_FOOTER)==1,"B314 exact footer source not unique")
        s=s.replace(b314.NEW_FOOTER,COMPACT_FOOTER,1)
    # Strong and reversible: the exact B314 C source may change ONLY in the
    # text footer and a noninline qualifier on an existing source predicate.
    inverse=s
    if compact:inverse=inverse.replace(COMPACT_FOOTER,b314.NEW_FOOTER,1)
    if retire:inverse=inverse.replace(
        "static __attribute__((noinline)) int retired_clean(void){",
        "static int retired_clean(void){",1)
    need(inverse==original and
         s.count("bb_audio_service();")==1 and
         s.count("void __attribute__((noinline,used)) b265_footer(")==1 and
         s.count("void __attribute__((noinline,used)) b265_poll(")==1 and
         s.count("b314_footer_due(")==1 and
         s.count("bb903_dirty_mask|=0x6000u;")==1,
         "B316 display-only transform changed unrelated program or safety logic")
    return s.encode("utf-8")
def telemetry_header(bcd:bool)->bytes:
    path=(ROOT/"hardware/ac791n/review/b316/b316_bcd_telemetry.h"
          if bcd else ROOT/"hardware/ac791n/review/b314/b314_telemetry.h")
    raw=path.read_bytes()
    need(raw.count(b"b314_footer_due")==1 and
         raw.count(b"b314_footer_decimal5")==1 and
         b"#define B314_REFRESH_PHASES 24u" in raw and
         b"B314_PHASE_BITS 20u" in raw,
         "B316 invalid wrap-safe TIMER policy header")
    if bcd:need(b"uint32_t bcd=0u" in raw and
                b"unsigned bit=0u;bit<17u" in raw,
                "B316 BCD bounded formatter source drift")
    return raw
def emulator_input(z):
    r=json.loads(z.read("receipt.json"))
    need(r.get("guards_pass") is True and
         r.get("emulator_cases_passed")==9 and
         r.get("native_overlay_compiled") is True and
         r.get("native_original_elf_unchanged") is True and
         r.get("original_20_byte_link_unchanged") is True and
         r.get("original_cpu1_mailbox_64byte_aligned") is True and
         r.get("original_static_free_ram")==5856 and
         r.get("adaptive_second_voice_enabled") is False and
         r.get("firmware_generated") is False and
         sha(z.read(b315.B314_APP_NAME))==b315.B314_APP_SHA,
         "exact B314 offline native/emulator acceptance changed")
    return r
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--b313-zip",type=Path)
    ap.add_argument("--b314-zip",type=Path)
    ap.add_argument("--b304-zip",type=Path)
    ap.add_argument("--b307-zip",type=Path)
    args=ap.parse_args()
    BUILD.mkdir(parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix="B316_COMPACT_REVIEW_",dir=BUILD))
    review_name=OUTPUT.split("_",1)[0]
    result=dict(review_name=review_name,
        guards_pass=False,firmware_generated=False,flash_approved=False,
        hardware_trial_approved=False,device_access=False,
        current_device_sample_banks_verified=False,
        companion_fm858_supported_verified=False,
        hardware_timer_calibrated=False,
        adaptive_second_voice_enabled=False,
        variants=[],emulator_cases_passed=0,
        original_fm857_app_code_bytes=TARGET_BYTES,
        status="STOP B316 not started")
    selected=None
    try:
        p313=b314.locate(b314.B313_NAME,b314.B313_SHA,args.b313_zip)
        p314=b315.locate(b315.B314_NAME,b315.B314_SHA,args.b314_zip)
        p304=b315.locate(b315.B304_NAME,b315.B304_SHA,args.b304_zip)
        p307=b308.locate() if args.b307_zip is None else args.b307_zip
        need(sha(p307.read_bytes())==b308.ZIP_SHA,
             "original B307 reference ZIP SHA drift")
        b308.SOURCE_PATH=p307
        with b314.readzip(p313) as z313, b315.safezip(p314) as z314, b315.safezip(p304) as z304:
            # Accepted B313 remains the only native program and layout source.
            _,sy=b314.ensure_b313(z313)
            emulator_input(z314)
            with b315.safezip(p304) as z304_check:
                # The original B315 STOP was correct: changing ANY of the
                # nonblank 188 suffix bytes is forbidden. Reuse its parser,
                # but first verify the saved FM857 wrapper with a candidate
                # no larger than the original approved FM857 executable.
                parent=b315.parent_inputs(z304_check,
                    candidate_app_bytes=TARGET_BYTES)
            first=parent["old"][b315.APP+TARGET_BYTES:
                                  b315.APP+b315.B314_APP_BYTES]
            result.update(
                b315_stop_reason="188-byte extension is not entirely erased FF",
                b315_occupied_following_bytes=len(first),
                b315_occupied_nonff_bytes=sum(x!=255 for x in first),
                b315_occupied_sha256=sha(first),
                source_owner_b314_sha256=b315.B314_SHA,
                source_fm857_b304_sha256=b315.B304_SHA,
                native_parent_sha256=b315.B313_PARENT_SHA,
                original_20_byte_transport_link=True,
                cpu1_mailbox_64byte_aligned=True)
            for label,opt,retire,compact,bcd in VARIANTS:
                stage=out/label
                stage.mkdir()
                v=dict(name=label,compile_flag=opt,
                       retirement_qualifier_only=retire,
                       same_status_compact_footer=compact,
                       alternative_exact_bcd_formatter=bcd and "bcd" in label,
                       alternative_exact_hex_formatter=bcd and "hex" in label,
                       hardware_flash_approved=False,
                       status="STOP / not yet attempted")
                result["variants"].append(v)
                try:
                    header=telemetry_header(bcd)
                    transform=lambda raw,r=retire,c=compact,label=label: display_transform(raw,r,c,label)
                    review=b314.native_overlay(stage,z313,sy,header,
                         optimize=opt,source_transform=transform)
                    candidate=bytes(review.pop("_candidate_app"))
                    symbols=review.pop("_sy")
                    boot=review.pop("_boot_hook")
                    n=len(candidate)
                    v.update(rebased_app_bytes=n,
                             savings_vs_b314=b315.B314_APP_BYTES-n,
                             change_vs_fm857=TARGET_BYTES-n,
                             rebased_app_sha256=sha(candidate),
                             auto_overlay_bytes=review["auto_overlay_bytes"],
                             filter_overlay_bytes=review["filter_overlay_bytes"],
                             source_sha256=review["overlay_source_sha256"])
                    if n>TARGET_BYTES:
                        v["status"]="TOO LARGE, refuses original FM857 non-FF suffix"
                        # Reject a binary even if otherwise valid; never
                        # mislabel this as a FWSC packaging PASS.
                        continue
                    v["status"]="NATIVE SIZE FIT; running full nine-case emulator"
                    parity=b314.emulator(stage,z313,candidate,symbols,boot)
                    need(parity.get("emulator_cases_passed")==9 and
                         parity.get("all_nine_audio_voice_drum_gain_state_hashes_match_b313") is True,
                         "compact candidate emulator 9-case hash parity")
                    v.update(parity)
                    v["status"]="PASS NATIVE SIZE + 9-CASE EMULATOR"
                    selected=(label,candidate,review,parity,stage)
                    break
                except (Exception,SystemExit) as exc:
                    v["status"]="STOP "+type(exc).__name__+": "+str(exc)
                    stage.joinpath("error_traceback.txt").write_text(traceback.format_exc())
            need(selected is not None,
                 "none of eight size-conserving overlay variants met the "+
                 "original 185180-byte FM857 executable ceiling with "+
                 "strict 9/9 emulator parity")
            label,compact,review,parity,stage=selected
            # Independently re-parse the original FM857 wrapper at the exact
            # selected executable extent; ensure 0 bytes of protected suffix
            # are consumed, and rewrap the full FM858 outer file with all
            # B315's independent UFW/SFC/JLFS checks.
            with b315.safezip(p304) as z304_checked:
                verified_parent=b315.parent_inputs(z304_checked,
                    candidate_app_bytes=len(compact))
            fwsc,pack=b315.package(compact,verified_parent,
                                   app_bytes=len(compact))
            need(pack["candidate_fwsc_bytes"]==699956 and
                 pack["candidate_version"]=="FM-1_858" and
                 pack["expanded_into_exact_FF_suffix_bytes"]==0 and
                 pack["protected_first_bank_gap_bytes"]>=166600 and
                 pack["flash_approved"] is False and
                 pack["device_access"] is False and
                 pack["fwsc_outer_and_inner_crcs_valid"] is True,
                 "B316 packed FWSC violated original FM857 code boundary or guard")
            # Retain source input, native 9-case emulator, original FM857
            # wrapper and review-only candidate in same final ZIP.
            (out/REVIEW_FWSC).write_bytes(fwsc)
            (out/"FM857_ACCEPTED_ORIGINAL_DO_NOT_FLASH.fwsc").write_bytes(
                  verified_parent["parent"])
            (out/"FM854_HISTORICAL_ROLLBACK_DO_NOT_FLASH.fwsc").write_bytes(
                  verified_parent["rollback"])
            (out/"B316_COMPACT_NATIVE_REVIEW_ONLY_DO_NOT_FLASH.bin").write_bytes(compact)
            result.update(pack)
            result.update(
                source_native_b314_reference_sha256=b315.B314_APP_SHA,
                actual_compact_native_sha256=sha(compact),
                chosen_variant=label,
                native_compiled=True,
                all_nine_case_musical_hashes_match=True,
                emulator_cases_passed=9,
                original_FM857_non_ff_suffix_preserved=True,
                firmware_generated=True,flash_approved=False,
                hardware_trial_approved=False,device_access=False,
                current_device_sample_banks_verified=False,
                companion_fm858_supported_verified=False,
                guards_pass=True,
                status="PASS "+review_name+" COMPACT FM858 FWSC REVIEW ONLY / "+
                       "STRICT ORIGINAL FM857 CODE SIZE / 9-CASE EMULATOR / NOT FLASH APPROVED")
    except (Exception,SystemExit) as exc:
        result.update(
            status="STOP B316: "+type(exc).__name__+": "+str(exc),
            guards_pass=False,firmware_generated=False,flash_approved=False)
        (out/"error_traceback.txt").write_text(traceback.format_exc())
    (out/"receipt.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    (out/"README_REVIEW_ONLY.txt").write_text(
       "B316 explores ONLY C compiler optimization, noninline retirement "+
       "predicate and UI footer/5-digit formatter. Musical source, mixer, "+
       "CPU1 mailbox, CPU0 synth/CPU1 drums, 20-byte link and resonant filter "+
       "algorithm remain untouched. Every variant must independently link "+
       "without RAM, fit the original FM857 native executable size 185180, "+
       "pass 9/9 emulator cases/45 hashes, and pass exact saved FM857/UFW "+
       "repackaging. A STOP is NOT permission to overwrite non-FF app suffix. "+
       "No device access. FM857 remains installed. Even a PASS is review-only; "+
       "independent B317 binary/Companion backup checks and explicit approval "+
       "of FWSC SHA still required before any hardware trial.\n")
    output=out/OUTPUT
    with zipfile.ZipFile(output,"w",zipfile.ZIP_DEFLATED,compresslevel=7) as z:
        for p in sorted(out.rglob("*")):
            if (p.is_file() and p!=output and
                    p.suffix in (".json",".txt",".log",".h",".c",
                                 ".elf",".bin",".fwsc",".ld",".zip")):
                z.write(p,p.relative_to(out))
    with zipfile.ZipFile(output) as z:
        need(z.testzip() is None,"B316 review ZIP CRC")
    print(result["status"])
    for v in result["variants"]:
        print("VARIANT",v["name"],"BYTES",v.get("rebased_app_bytes","N/A"),
              v["status"])
    print("UPLOAD:",output)
    print("NO DEVICE WRITES / REVIEW-ONLY / NO FLASH APPROVAL")
    return 0 if result.get("guards_pass") else 1
if __name__=="__main__":raise SystemExit(main())
