#!/usr/bin/env python3
"""B323 one-run JieLi PI32v2 A/B/C channel-gain native variant matrix.

Review only: builds four exact B322 variants against the accepted B313
full dual-core native application, checks original 64-byte CPU1 mailbox,
20-byte link and stack + 5856 RAM, and extracts REAL PI32v2
bb_chop_mix_one function byte/instruction counts. Only a target-code
improving variant proceeds to one nine-case dual-core emulator run
and directly compares 45 musical hashes with accepted B313 and B308.

Source audio remains original B313 EXCEPT one byte-for-byte reversible
bb53_gain_i32 change; NO FAKE performance claim from code size, no
FWSC, no Companion edits and no physical unit access. FM857 stays.
"""
from __future__ import annotations
import argparse
import hashlib
import io
import json
import re
import shutil
import sys
import tempfile
import traceback
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import beta313_native_timer_pretrial_review as b313
import beta308_two_voice_emulator_compare as b308
import beta321_native_chop32_target_preflight_review as b321
import beta322_chop_channel_gain_source_review as b322

BUILD=ROOT/"hardware/ac791n/build"
B313_NAME="B313_NATIVE_TIMER_PROBE_EMULATOR_PREFLIGHT_REVIEW_ONLY.zip"
B313_SHA="80fc4c09781ddcecd542e3aeaadb45b7210f84951f598c679b49ef4d2fad9a32"
B313_ELF_SHA="78068c3a0225ba53da98821c29b93b6fedec51aacd9d4f84e54576b4e0524fe6"
B313_MAIN_SHA=b322.MAIN_SHA
B313_MIX_BYTES=328
B313_MIX_OPS=106
OUTPUT="B323_PI32V2_CHOP_GAIN_MATRIX_EMULATOR_REVIEW_ONLY.zip"
def sha(data:bytes)->str:return hashlib.sha256(data).hexdigest()
def need(ok:bool,msg:str):
    if not ok:raise ValueError("STOP B323: "+msg)
def baseline(path:Path)->dict:
    need(path.is_file() and sha(path.read_bytes())==B313_SHA,
         "original owner B313 archive SHA mismatch")
    with b313.safezip(path) as z:
        r=json.loads(z.read("receipt.json"))
        need(r.get("guards_pass") is True and
             r.get("emulator_cases_passed")==9 and
             r.get("cpu1_mailbox_64byte_aligned") is True and
             r.get("native_static_free_ram_bytes")==5856 and
             r.get("original_20_byte_transport_link") is True and
             r.get("firmware_generated") is False and
             r.get("flash_approved") is False,
             "original B313 native/emulator ABI acceptance changed")
        need(sha(z.read("B313_TIMER_PROBE_NATIVE_REVIEW_ONLY.elf"))==B313_ELF_SHA
             and sha(z.read("main_b300.c"))==B313_MAIN_SHA,
             "accepted B313 exact ELF/main SHA drift")
        oldbytes=b321.symbol_size(z.read("symbols.txt").decode(),"bb_chop_mix_one")
        oldops=b321.instruction_count(z.read("text_disassembly.txt").decode(),
                                   "bb_chop_mix_one")
        need(oldbytes==B313_MIX_BYTES and oldops==B313_MIX_OPS,
             "native B313 old mix function bytes/instructions changed")
        with zipfile.ZipFile(io.BytesIO(z.read(
             "B313_NINE_CASE_NATIVE_EMULATOR_REVIEW_ONLY.zip"))) as inner:
            need(inner.testzip() is None,"B313 emulator archive CRC")
            er=json.loads(inner.read("receipt.json"))
        need(er["emulator_cases_passed"]==9 and er["guards_pass"] is True
             and len(er["cases"])==9,
             "original B313 9-case emulator incomplete")
        return dict(original_mixer_bytes=oldbytes,original_mixer_instructions=oldops,
                    owner_zip_sha256=B313_SHA,
                    original_native_elf_sha256=B313_ELF_SHA,
                    original_parent_bytes=r["native_parent_bytes"],
                    original_rebased_app_bytes=r["rebased_app_bytes"])
def rank_variant(x:dict)->tuple:
    return (int(x["mixer_disasm_instructions"]),
            int(x["mixer_text_bytes"]),int(x["native_parent_bytes"]),
            x["name"])
def choose(rows:list[dict],baseline:dict):
    eligible=[x for x in rows if x.get("compiled") is True and
              (x["mixer_disasm_instructions"]<baseline["original_mixer_instructions"]
               or x["mixer_text_bytes"]<baseline["original_mixer_bytes"])]
    return min(eligible,key=rank_variant) if eligible else None
def check_nine_against_b313(owner_zip:Path,candidate_zip:Path,out:Path):
    with b313.safezip(owner_zip) as z:
        orig=z.read("B313_NINE_CASE_NATIVE_EMULATOR_REVIEW_ONLY.zip")
    with zipfile.ZipFile(io.BytesIO(orig)) as o,zipfile.ZipFile(candidate_zip) as n:
        need(o.testzip() is None and n.testzip() is None,
             "native nine-case zip CRC mismatch")
        old=json.loads(o.read("receipt.json"))
        new=json.loads(n.read("receipt.json"))
        equal=b308.compare(old,new)
        need(len(equal)==9 and sum(len(v) for v in equal.values())==45,
             "45-field direct B313/B323 emulator parity incomplete")
        ref={c["name"]:c for c in old["cases"]}
        now={c["name"]:c for c in new["cases"]}
        need(ref["parallel_digest_fault"]["words"]["first_failure"]==
             now["parallel_digest_fault"]["words"]["first_failure"]==6,
             "CPU1 digest-fault path no longer fails closed with code six")
        for case in now.values():
            need(case["case_pass"] is True and case["returncode"]==0 and
                 not case["trace_budget_exhausted"],
                 "B323 emulator case failed or exhausted trace")
        (out/"B323_DIRECT_B313_45_FIELD_MUSICAL_PARITY.json").write_text(
           json.dumps(equal,indent=2,sort_keys=True)+"\n")
        return dict(emulator_cases_passed=9,
                    b323_musical_hash_fields_match_B313=45,
                    digest_fault_first_failure=6,
                    audio_state_bit_parity_true=True)
def main()->int:
    parser=argparse.ArgumentParser(description=__doc__,add_help=False)
    parser.add_argument("--b313-zip",type=Path,default=None)
    options,remaining=parser.parse_known_args()
    old_argv=sys.argv
    old_native=b313.native_review
    old_emulate=b313.emulate
    old_output=b313.OUTPUT
    receipt_extra={}
    selected_stage=[None]
    native_rows=[]
    started=[]
    try:
        owner=b313.locate(B313_NAME,B313_SHA,options.b313_zip)
        b=baseline(owner)
        receipt_extra.update(
             b323_original_mixer_bytes=b["original_mixer_bytes"],
             b323_original_mixer_instructions=b["original_mixer_instructions"],
             b323_origin_B313_sha256=B313_SHA)
        def native_matrix(out:Path,original,prereq):
            started.append(out)
            need(selected_stage[0] is None,
                 "B323 native matrix called more than once")
            main=(out/"main_b300.c").read_bytes()
            need(sha(main)==b322.MAIN_SHA,
                 "B313's staged source is not original B322 pinned main")
            originals=[p for p in out.iterdir() if p.is_file()]
            for label in b322.VARIANTS:
                row=dict(name=label,compiled=False,status="STOP before build")
                native_rows.append(row)
                stage=out/("B323_"+label)
                stage.mkdir()
                for src in originals:
                    shutil.copy2(src,stage/src.name)
                (stage/"main_b300.c").write_bytes(b322.patch(main,label))
                need(sha((stage/"main_b300.c").read_bytes())==
                     sha(b322.patch(main,label)),
                     "B322 candidate source mismatch on staging")
                try:
                    built=old_native(stage,original,prereq)
                    sym=(stage/"symbols.txt").read_text()
                    dis=(stage/"text_disassembly.txt").read_text()
                    bytes_=b321.symbol_size(sym,"bb_chop_mix_one")
                    ops=b321.instruction_count(dis,"bb_chop_mix_one")
                    (stage/"B323_variant_native_meta.json").write_text(
                        json.dumps(built,sort_keys=True,indent=2)+"\n")
                    row.update(compiled=True,mixer_text_bytes=bytes_,
                               mixer_disasm_instructions=ops,
                               delta_bytes=bytes_-b["original_mixer_bytes"],
                               delta_instructions=ops-b["original_mixer_instructions"],
                               native_parent_bytes=built["native_parent_bytes"],
                               rebased_app_bytes=built["rebased_app_bytes"],
                               cpu1_mailbox_64byte_aligned=
                                  built["cpu1_mailbox_64byte_aligned"],
                               static_free_ram=built["native_static_free_ram_bytes"],
                               native_elf_sha256=built["native_elf_sha256"],
                               status="PASS native ABI and codegen")
                except (Exception,SystemExit) as exc:
                    row["status"]="STOP "+type(exc).__name__+": "+str(exc)
                    (stage/"error_traceback.txt").write_text(traceback.format_exc())
                for file in stage.iterdir():
                    if file.is_file() and file.suffix in (".log",".txt"):
                        (out/(label+"_"+file.name)).write_bytes(file.read_bytes())
            (out/"B323_NATIVE_VARIANT_COST_MATRIX.json").write_text(
                json.dumps(dict(original_B313=b,variants=native_rows),
                    sort_keys=True,indent=2)+"\n")
            chosen=choose(native_rows,b)
            need(chosen is not None,
                 "all four PI32 mixer variants failed to reduce native "+
                 "mixer byte size OR instruction count; no emulator or FWSC")
            label=chosen["name"]
            stage=out/("B323_"+label)
            need(stage.is_dir() and
                 sha((stage/"main_b300.c").read_bytes())==
                    sha(b322.patch(main,label)),
                 "selected source no longer exact/pinned")
            # Materialize only the chosen target artifacts to top-level
            # B313 packaging. Preserve all other variant logs and matrix.
            for file in stage.iterdir():
                if file.is_file():
                    shutil.copy2(file,out/file.name)
            native_elf=out/"B313_TIMER_PROBE_NATIVE_REVIEW_ONLY.elf"
            need(native_elf.is_file(),"selected PI32 target ELF absent")
            chosen_native=dict(
               (("native_compiled",True),("native_elf_sha256",sha(native_elf.read_bytes()))))
            # Reconstruct exact B313 native result from selected source
            # symbols/receipt rather than recompile a fifth time.
            # Store built metadata inside stage while generating row.
            meta=json.loads((stage/"B323_variant_native_meta.json").read_text())
            need(meta["native_elf_sha256"]==chosen_native["native_elf_sha256"],
                 "selected native ELF changed during matrix selection")
            selected_stage[0]=label
            receipt_extra.update(
               b323_chosen_variant=label,
               b323_original_mixer_bytes=b["original_mixer_bytes"],
               b323_original_mixer_instructions=b["original_mixer_instructions"],
               b323_candidate_mixer_bytes=chosen["mixer_text_bytes"],
               b323_candidate_mixer_instructions=chosen["mixer_disasm_instructions"],
               b323_mixer_bytes_change=chosen["delta_bytes"],
               b323_mixer_instructions_change=chosen["delta_instructions"],
               b323_native_proxy_improved=True)
            return meta
        # Patch the host-side native assembler only; use original
        # B313 accepted ELF/emulator fixture and all its original safety
        # invariants instead of introducing new linker or ARM/Mach-O logic.
        def emulator_wrapper(out,accepted,program,sy,boot,reference):
            result=old_emulate(out,accepted,program,sy,boot,reference)
            need(selected_stage[0] is not None,
                 "B323 emulator run without selected native candidate")
            result.update(check_nine_against_b313(owner,
                out/"B313_NINE_CASE_NATIVE_EMULATOR_REVIEW_ONLY.zip",out))
            return result
        b313.native_review=native_matrix
        b313.emulate=emulator_wrapper
        b313.OUTPUT=OUTPUT
        sys.argv=[old_argv[0]]+remaining
        rc=b313.main()
        # B313 creates an archive regardless of PASS/STOP; post-process the
        # exact existing archive to attach matrix and B323 disposition.
        # The original B313 runner prints its own STOP and output path.
        need(len(started)==1,"B323 native matrix not entered exactly once")
        archive=started[0]/OUTPUT
        need(archive.is_file(),"B323 output archive not produced in current native run")
        with zipfile.ZipFile(archive) as z:
            need(z.testzip() is None,"preliminary B323 ZIP corrupt")
            entries={n:z.read(n) for n in z.namelist()}
        x=json.loads(entries["receipt.json"])
        x.update(receipt_extra)
        x.update(experiment="B323 FOUR-NATIVE-VARIANT A/B/C GAIN MATRIX",
             number_of_variants=len(b322.VARIANTS),
             native_variants_compiled=sum(bool(v.get("compiled")) for v in native_rows),
             variant_costs=native_rows,
             actual_device_timer_measured=False,
             actual_sample_C_glitch_fixed=False,
             extra_second_voice_enabled=False,
             firmware_generated=False,flash_approved=False,device_access=False)
        if rc==0 and x.get("guards_pass"):
            need(x.get("emulator_cases_passed")==9 and
                 x.get("b323_musical_hash_fields_match_B313")==45 and
                 x.get("b323_native_proxy_improved") is True,
                 "B323 selected native/emulator postflight incomplete")
            x["status"]="PASS B323 NATIVE GAIN/9-CASE B313+B308 PARITY - NO FWSC"
        else:
            x["guards_pass"]=False
            x["status"]="STOP B323: "+str(x.get("status","no compiled improvement"))
        entries["receipt.json"]=(json.dumps(x,sort_keys=True,indent=2)+"\n").encode()
        entries["README_REVIEW_ONLY.txt"]=(
          "B323 four independent target-native FM857-era A/B/C chop gain "+
          "variants. Only a static-size/instruction improvement is selected "+
          "for nine-case dual-core emulator. 45/45 identical B313 hashes "+
          "including digest fault required. No FWSC, no device access, "+
          "no real cycle timing measurement. Do not flash the review image.\n").encode()
        with zipfile.ZipFile(archive,"w",zipfile.ZIP_DEFLATED) as z:
            for name,payload in sorted(entries.items()):z.writestr(name,payload)
        with zipfile.ZipFile(archive) as z:need(z.testzip() is None,"final ZIP CRC")
        print(x["status"])
        for r in native_rows:
            print("VARIANT",r["name"],r.get("mixer_text_bytes","?"),"bytes",
                  r.get("mixer_disasm_instructions","?"),"instructions",r["status"])
        print("UPLOAD:",archive)
        print("REVIEW ONLY / NO FWSC / NO DEVICE WRITES")
        return 0 if x.get("guards_pass") else 1
    except (Exception,SystemExit) as e:
        print("STOP B323:",type(e).__name__,str(e),file=sys.stderr)
        return 1
    finally:
        b313.native_review=old_native
        b313.emulate=old_emulate
        b313.OUTPUT=old_output
        sys.argv=old_argv
if __name__=="__main__":raise SystemExit(main())
