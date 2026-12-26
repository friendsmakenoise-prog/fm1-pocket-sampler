#!/usr/bin/env python3
"""B321 target-native (JieLi PI32v2) Sample C chop32 preflight, NO FWSC.

Build actual B313 CPU0/CPU1 source with ONLY B320's reversible chop-voice
arithmetic changes; reuse all of B313's strict mailbox/stack/link/BSS/linker
gates, nine original native call-site relinks, and real dual-core emulator.

Independently compare ALL nine musical case hashes to both B308 and B313
and record BEFORE/AFTER PI32v2 chop render function code sizes. Code size
is only a static proxy, NOT a measured speedup or hardware deadline proof.
Never send this review artifact to M-UPGRADE. FM857 stays installed.

Exactly one Mac SDK run is required after portable CI and preflight. There
is no flashable firmware, and no attempt to change Companion or USB.
"""
from __future__ import annotations
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import beta313_native_timer_pretrial_review as b313
import beta320_sample_c_mix32_source_review as b320
import beta308_two_voice_emulator_compare as b308

OUTPUT="B321_PI32V2_CHOP32_NATIVE_NINE_CASE_REVIEW_ONLY.zip"
B313_NAME="B313_NATIVE_TIMER_PROBE_EMULATOR_PREFLIGHT_REVIEW_ONLY.zip"
B313_SHA="80fc4c09781ddcecd542e3aeaadb45b7210f84951f598c679b49ef4d2fad9a32"
B313_ELF_SHA="78068c3a0225ba53da98821c29b93b6fedec51aacd9d4f84e54576b4e0524fe6"
B313_APP_SHA="8e472bba7bf63a61188e911f00bcf16cadcd4992c1667d0faadc21a6b95367eb"
B313_VOICE_BYTES=0x1b2
B320_HEADER=ROOT/"hardware/ac791n/review/b320/b320_chop32.h"
B320_HEADER_SHA="8746558d411d8cafa70ec899ea184f0854e9209b93ed7d61dd70648aa918cd3d"
SOURCE_APPLIED_MARKER="    x = b320_interp32(s0,s1,frac);"
B320_EXPECTED_MAC_SOURCE_SHA="655167c2424427cb0f87b7b68c80635b1eb15864c2917c3211eacff05ea752dc"
def sha(data:bytes)->str:return hashlib.sha256(data).hexdigest()
def need(ok:bool,msg:str):
    if not ok:raise ValueError("STOP B321: "+msg)
def baseline(path:Path)->dict:
    need(path.is_file() and sha(path.read_bytes())==B313_SHA,
         "original B313 owner ZIP SHA mismatch")
    with b313.safezip(path) as z:
        r=json.loads(z.read("receipt.json"))
        need(r.get("guards_pass") is True and
             r.get("native_compiled") is True and
             r.get("emulator_cases_passed")==9 and
             r.get("cpu1_mailbox_64byte_aligned") is True and
             r.get("original_20_byte_transport_link") is True and
             r.get("native_static_free_ram_bytes")==5856 and
             r.get("adaptive_second_voice_enabled") is False and
             r.get("firmware_generated") is False and
             r.get("flash_approved") is False,
             "accepted B313 safety gates changed")
        need(sha(z.read("B313_TIMER_PROBE_NATIVE_REVIEW_ONLY.elf"))==B313_ELF_SHA,
             "original native B313 ELF changed")
        need(sha(z.read("B313_TIMER_PROBE_REBASED_APP_REVIEW_ONLY_DO_NOT_FLASH.bin"))==B313_APP_SHA,
             "B313 native rebase program changed")
        main=z.read("main_b300.c")
        need(sha(main)==b320.MAIN_SHA,"B313 original main source drift")
        patched=b320.patch(main)
        need(sha(patched)==B320_EXPECTED_MAC_SOURCE_SHA,
             "host-proven exact B320 candidate source drift")
        old=z.read("symbols.txt").decode()
        original_size=symbol_size(old,"bb_chop_render_voice")
        need(original_size==B313_VOICE_BYTES,
             "accepted B313 native chop function size differs from source evidence")
        inner=z.read("B313_NINE_CASE_NATIVE_EMULATOR_REVIEW_ONLY.zip")
        with zipfile.ZipFile(io.BytesIO(inner)) as i:
            need(i.testzip() is None,"B313 reference nine-case emulator ZIP CRC")
            oldcases=json.loads(i.read("receipt.json"))
        need(oldcases.get("emulator_cases_passed")==9 and
             len(oldcases.get("cases",[]))==9,
             "B313 physical reference scenarios incomplete")
        return dict(original_elf_sha256=B313_ELF_SHA,
                    original_parent_bytes=r.get("native_parent_bytes"),
                    original_rebased_bytes=r.get("rebased_app_bytes"),
                    original_voice_function_bytes=original_size,
                    source_candidate_sha256=sha(patched),
                    original_source_sha256=b320.MAIN_SHA)
def symbol_size(symbols:str,name:str)->int:
    rows=[int(n,16) for n in re.findall(
        r"^[0-9a-f]{8}\s+[lg]\s+F\s+\.text\s+([0-9a-f]{8})\s+"+
        re.escape(name)+r"\s*$",symbols,re.M)]
    need(len(rows)==1 and 0<rows[0]<4096,
         "native function absent/ambiguous in PI32 ELF: "+name)
    return rows[0]
def instruction_count(disasm:str,name:str)->int:
    tag="\n"+name+":\n"
    need(disasm.count(tag)==1,"PI32v2 chop disassembly label not unique "+name)
    part=disasm.split(tag,1)[1]
    part=part.split("\n\n",1)[0]
    lines=[s for s in part.splitlines() if re.match(r"^\s*[0-9a-f]+:\s+",s)]
    need(len(lines)>30,"native chop disassembly unexpectedly short "+name)
    return len(lines)
def validate_candidate(result:dict,out:Path,base:dict):
    sy=(out/"symbols.txt").read_text()
    newbytes=symbol_size(sy,"bb_chop_render_voice")
    original_disasm=owner_disasm[0]
    new_disasm=(out/"text_disassembly.txt").read_text()
    ori_instr=instruction_count(original_disasm,"bb_chop_render_voice")
    new_instr=instruction_count(new_disasm,"bb_chop_render_voice")
    need(result["cpu1_mailbox_64byte_aligned"] and
         result["original_20_byte_transport_link"] and
         result["native_static_free_ram_bytes"]==5856 and
         result["original_filter_overlay_rebased"] and
         result["original_auto_overlay_rebased"] and
         len(result["original_nine_calls"])==9 and
         len({h["address"] for h in result["original_nine_calls"]})==9,
         "B313 native memory and nine rebase hooks changed")
    native=(out/"main_b300.c").read_bytes()
    need(sha(native)==B320_EXPECTED_MAC_SOURCE_SHA and
         native.count(SOURCE_APPLIED_MARKER.encode())==1,
         "native compiler did not receive exact host-proven B320 source")
    result.update(b321_review_only=True,
         b321_exact_b320_source=True,
         b321_original_voice_bytes=base["original_voice_function_bytes"],
         b321_candidate_voice_bytes=newbytes,
         b321_voice_text_bytes_change=newbytes-base["original_voice_function_bytes"],
         b321_original_voice_disasm_instructions=ori_instr,
         b321_candidate_voice_disasm_instructions=new_instr,
         b321_voice_instruction_count_change=new_instr-ori_instr,
         b321_native_size_proxy_improved=(newbytes<base["original_voice_function_bytes"]),
         b321_native_instruction_count_proxy_improved=(new_instr<ori_instr),
         b321_real_hardware_time_proven=False,
         b321_actual_sample_C_deadlines_measured=False,
         b321_emulator_ABC_load_stress_calibrated=False,
         b321_parent_bytes_delta_vs_B313=result["native_parent_bytes"]-base["original_parent_bytes"],
         b321_rebased_bytes_delta_vs_B313=result["rebased_app_bytes"]-base["original_rebased_bytes"])
    metric={
        "original_native_B313_elf_sha256":base["original_elf_sha256"],
        "original_B313_voice_function_bytes":base["original_voice_function_bytes"],
        "candidate_B321_voice_function_bytes":newbytes,
        "function_bytes_change":newbytes-base["original_voice_function_bytes"],
        "original_B313_voice_disasm_instruction_count":ori_instr,
        "candidate_B321_voice_disasm_instruction_count":new_instr,
        "instruction_count_change":new_instr-ori_instr,
        "native_static_ram_free":5856,
        "cpu1_shared_64byte_mailbox":True,
        "cpu1_transport_link_bytes":20,
        "original_nine_call_sites_rebuilt":9,
        "host_sample_math_exact":True,
        "real_sample_C_time_saved_proven":False,
        "real_cpu_deadline_reduction_proven":False,
        "target_execution_cycle_count_calibrated":False
    }
    (out/"B321_NATIVE_COST_PROXY_NOT_HARDWARE_TIMING.json").write_text(
        json.dumps(metric,indent=2,sort_keys=True)+"\n")
    return result

owner_disasm=[]
owner_archive=[]
native_stage=[]
def main():
    ap=argparse.ArgumentParser(description=__doc__,add_help=False)
    ap.add_argument("--b313-zip",type=Path,default=None)
    opts,rem=ap.parse_known_args()
    # B313 already accepts --b307-zip / --b308-zip / --b312-zip /
    # --b288-zip and --native-only. Preserve exact verified behaviour.
    originals=sys.argv
    try:
        p=b313.locate(B313_NAME,B313_SHA,opts.b313_zip)
        source=baseline(p)
        with b313.safezip(p) as z:
            owner_disasm.append(z.read("text_disassembly.txt").decode())
        owner_archive.append(p)
        header=B320_HEADER.read_bytes()
        need(sha(header)==B320_HEADER_SHA and
             header.count(b"b320_interp32")==1 and
             header.count(b"b320_output32")==1 and
             header.count(b"uint32_t product")==2 and
             b"int64_t" not in header,
             "review-only B320 arithmetic header drift")
        native_old=b313.native_review
        emulate_old=b313.emulate
        def native_changed(out,original,prereq):
            # Compile B313 immutable main plus ONLY four bit-exact B320
            # arithmetic replacements. Stage header in original SDK -I out.
            pre=(out/"main_b300.c").read_bytes()
            need(sha(pre)==b320.MAIN_SHA,
                 "B313 stage isn't the independently pinned native source")
            new=b320.patch(pre)
            need(sha(new)==B320_EXPECTED_MAC_SOURCE_SHA,
                 "B320 host-accepted source SHA drift")
            (out/"main_b300.c").write_bytes(new)
            (out/"b320_chop32.h").write_bytes(header)
            native_stage.append(out)
            built=native_old(out,original,prereq)
            return validate_candidate(built,out,source)
        def emulate_changed(out,accepted,newapp,sy,boot,b308p):
            evidence=emulate_old(out,accepted,newapp,sy,boot,b308p)
            # Original B313 was already nine-case equal to B308.
            # This performs an *independent direct B313-vs-B321* check.
            with b313.safezip(owner_archive[0]) as z:
                old=z.read("B313_NINE_CASE_NATIVE_EMULATOR_REVIEW_ONLY.zip")
            with zipfile.ZipFile(io.BytesIO(old)) as a:
                need(a.testzip() is None,"B313 baseline emulator input CRC")
                oldr=json.loads(a.read("receipt.json"))
            with zipfile.ZipFile(out/"B313_NINE_CASE_NATIVE_EMULATOR_REVIEW_ONLY.zip") as b:
                need(b.testzip() is None,"B321 emulator result CRC")
                newr=json.loads(b.read("receipt.json"))
            matched=b308.compare(oldr,newr)
            need(len(matched)==9 and
                 sum(len(v) for v in matched.values())==45,
                 "direct B313/B321 nine-case 45-field parity incomplete")
            byname={r["name"]:r for r in newr["cases"]}
            oldby={r["name"]:r for r in oldr["cases"]}
            for name in ("parallel_digest_fault",):
                need(byname[name]["case_pass"] is True and
                     byname[name]["words"]["first_failure"]==oldby[name]["words"]["first_failure"]==6,
                     "B321 fail-closed CPU1 digest-fault path changed")
            (out/"B321_DIRECT_B313_45_FIELD_MUSICAL_PARITY.json").write_text(
                 json.dumps(matched,indent=2,sort_keys=True)+"\n")
            evidence.update(b321_cases_directly_match_B313=9,
                            b321_musical_hash_fields_match_B313=45,
                            b321_digest_fault_first_failure_preserved=True)
            return evidence
        b313.native_review=native_changed
        b313.emulate=emulate_changed
        b313.OUTPUT=OUTPUT
        sys.argv=[originals[0]]+rem
        ret=b313.main()
        if not native_stage:
            return 1  # existing B313 STOP receipt was printed by the runner
        out=native_stage[0]
        archive=out/OUTPUT
        need(archive.is_file(),"B321 native test report missing")
        # Update the exact result receipt to clearly identify B321 instead
        # of inheriting a B313 PASS label. No source or image bytes altered.
        with zipfile.ZipFile(archive) as z:
            need(z.testzip() is None,"B321 ZIP CRC damaged")
            members={n:z.read(n) for n in z.namelist()}
        receipt=json.loads(members["receipt.json"])
        receipt.update(
            experiment="B321 NATIVE SAMPLE C CHOP32 BIT-EXACT SOURCE",
            original_B313_owner_sha256=B313_SHA,
            B320_original_main_sha256=b320.MAIN_SHA,
            B320_candidate_main_sha256=B320_EXPECTED_MAC_SOURCE_SHA,
            exact_B313_previous_function_bytes=B313_VOICE_BYTES,
            physical_sample_C_glitch_resolved=False,
            hardware_timing_calibrated=False,
            real_time_deadline_reduction_proven=False,
            adaptive_second_voice_enabled=False,
            device_access=False,firmware_generated=False,flash_approved=False)
        if ret==0 and receipt.get("guards_pass"):
            need(receipt.get("emulator_cases_passed")==9 and
                 receipt.get("b321_musical_hash_fields_match_B313")==45 and
                 receipt.get("b321_candidate_voice_bytes",0)>0,
                 "B321 native target/result gates incomplete")
            receipt["status"]="PASS B321 NATIVE CHOP32 / 9-CASE B313+B308 MUSICAL PARITY / NO FWSC"
        else:
            receipt["guards_pass"]=False
            receipt["status"]="STOP B321: "+receipt.get("status","incomplete")
        members["receipt.json"]=(json.dumps(receipt,sort_keys=True,indent=2)+"\n").encode()
        members["README_REVIEW_ONLY.txt"]=(
            "B321 is a strict native source experiment, NOT firmware.\n"
            "No M-UPGRADE, no hardware writes, no RAM/DSP feature removal.\n"
            "CPU1 mailbox/stack/link unchanged, 9-case emulator parity.\n"
            "Native function bytes and instructions are STATIC PROXIES ONLY,\n"
            "not actual PI32v2 cycle counts or Sample C glitch resolution.\n"
            "Even a full PASS needs separate current device FM857 baseline,\n"
            "offline FM858 packaging, audio deadline and owner flash approval.\n").encode()
        with zipfile.ZipFile(archive,"w",zipfile.ZIP_DEFLATED) as z:
            for name,payload in sorted(members.items()):
                z.writestr(name,payload)
        with zipfile.ZipFile(archive) as z:
            need(z.testzip() is None,"B321 post-audit archive CRC")
        print(receipt["status"])
        print("UPLOAD:",archive)
        print("REVIEW ONLY / NO FWSC / FM857 INSTALLED")
        return 0 if receipt.get("guards_pass") else 1
    except (Exception,SystemExit) as exc:
        print("STOP B321:",type(exc).__name__,str(exc),file=sys.stderr)
        return 1
    finally:
        sys.argv=originals

if __name__=="__main__":raise SystemExit(main())
