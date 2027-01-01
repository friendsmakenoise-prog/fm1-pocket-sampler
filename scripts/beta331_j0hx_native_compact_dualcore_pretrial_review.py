#!/usr/bin/env python3
"""B331: native J0HX join-wait TIMER observer + B323 original gain, REVIEW ONLY.

Rebuild exact accepted B313 CPU0/CPU1 program with:
  (a) only previously proven B323 signed32 chop channel gain;
  (b) only previously host-proven B330 TIMER-hook relocation to CPU0 join.
Rebuild original B326 compact -Oz AUTO/fast overlays from actual NEW symbols,
preserving the original 2 direct FMUS and other 7 approved CALL hooks.

Run original B313 nine-case musical emulator plus direct B323 and B326 45
audio/state hash comparisons, with CPU1 digest fault preserved. Hard stop if
new application exceeds the original FM857 occupied 185180-byte executable.

This script NEVER constructs a FWSC, writes a device, touches any live
Companion or enables adaptive second voices. Compiler available only in
owner's pinned JieLi Mac environment. CI source gates are NOT native PASS.
"""
from __future__ import annotations
import argparse
from contextlib import ExitStack
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import tempfile
import traceback
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import beta313_native_timer_pretrial_review as b313
import beta314_owner_visible_timer_pretrial_review as b314
import beta308_two_voice_emulator_compare as b308
import beta322_chop_channel_gain_source_review as b322
import beta330_join_wait_timer_source_review as b330

BUILD=ROOT/"hardware/ac791n/build"
INPUTS={
    "b313":("B313_NATIVE_TIMER_PROBE_EMULATOR_PREFLIGHT_REVIEW_ONLY.zip",
             "80fc4c09781ddcecd542e3aeaadb45b7210f84951f598c679b49ef4d2fad9a32"),
    "b323":("B323_PI32V2_CHOP_GAIN_MATRIX_EMULATOR_REVIEW_ONLY.zip",
             "9c65fae176a6b633522144473d14712d5a4ff1b90b3af6b61cfe0ecad2286264"),
    "b326":("B326_B323_GAIN_B317_C0HX_COMPACT_NATIVE_EMULATOR_REVIEW_ONLY.zip",
             "327183a2917350d20a0232a621727995735cd14fab2dad7dbe5e310c0fa7c2ec"),
}
B330_ARCHIVE_NAME="B330_CPU0_JOIN_WAIT_TIMER_SOURCE_REVIEW_ONLY.zip"
B330_ARCHIVE_SHA="9dca0514df221e8cd25458c763bad96e2dbc9c2db3d544b4f83ac7333bbe8031"
ORIG_MAIN_SHA="87a9d81c7df1a3d89ae649ae05734170b3250459db2dae573aae40a45c8aad98"
B323_MAIN_SHA="db30f000ce11fee34fac2079a7bc1a871f01d348735ac65085ec55315d5db476"
B330_JOIN_HEADER_SHA="51a1cd2b4eb87309386b89dc2acff8521ee590efead9838d5c595923149bcf1e"
B330_J0HX_OVERLAY_SHA="fba48b5715f817c4796d4704b45553d2df9853266b200464640b2f7ab3d7ce7a"
B326_COMPACT_APP_SHA="e84cc0b02ee298da13c80732342ab8336eb02ed63c4482b852362f6ee1b8cc7f"
ORIGINAL_EXE_LIMIT=185180
REFERENCE_PARENT_BYTES=182360
APP_BASE=b313.APP
OUTPUT="B331_NATIVE_B323_GAIN_J0HX_JOIN_WAIT_EMULATOR_REVIEW_ONLY.zip"
def sha(data:bytes)->str:return hashlib.sha256(data).hexdigest()
def need(ok:bool,msg:str):
    if not ok:raise ValueError("STOP B331: "+msg)
def locate(label:str,explicit:Path|None=None)->Path:
    name,digest=INPUTS[label]
    def valid(p:Path)->bool:
        return (p.is_file() and not p.is_symlink() and
                0<p.stat().st_size<20_000_000 and sha(p.read_bytes())==digest)
    if explicit is not None:
        # Explicit evidence must be verified AS SPECIFIED. Silently falling
        # back to another valid ZIP would hide a corrupt or wrong owner path.
        need(valid(explicit),
             "explicit SHA-pinned source missing or mismatched: "+str(explicit))
        return explicit
    places=([BUILD/name,Path.home()/"Downloads"/name,Path("/mnt/data")/name]+
            sorted(BUILD.glob("B3*/"+name)))
    for p in places:
        if valid(p):
            return p
    raise ValueError("SHA-pinned accepted owner input not found: "+name)
def safezip(path:Path):
    z=zipfile.ZipFile(path)
    names=z.namelist()
    need(z.testzip() is None and len(names)==len(set(names)) and
         all(name and not name.startswith("/") and "\\" not in name and
             ".." not in name.split("/") for name in names),
         "input ZIP damaged, duplicate or unsafe member "+path.name)
    return z
def authenticate(z313,z323,z326,z330=None)->dict:
    for label,z in zip(INPUTS,(z313,z323,z326)):
        r=json.loads(z.read("receipt.json"))
        need(r.get("guards_pass") is True and
             r.get("emulator_cases_passed")==9 and
             r.get("flash_approved") is False,
             label+" musical parity or no-flash gate missing")
    # The exact B330 source transformation is recreated from SHA-pinned
    # B313/B326 C files. B330 ZIP is optional extra provenance, not a
    # fourth required Mac download or an independent native dependency.
    if z330 is not None:
        r330=json.loads(z330.read("receipt.json"))
        need(r330.get("host_C_ABI_safe_tests_passed") is True,
             "optional original B330 host acceptance changed")
    old=z313.read("main_b300.c")
    modified=z323.read("main_b300.c")
    need(sha(old)==ORIG_MAIN_SHA and
         sha(modified)==B323_MAIN_SHA and
         b322.patch(old,"signed32")==modified,
         "B323 actual main isn't exactly the originally bounded gain replacement")
    raw_h=z313.read("b250_render.h")
    h=b330.patch_header(raw_h)
    raw_overlay=z326.read("b265_live.c")
    overlay=b330.patch_overlay(raw_overlay)
    need(sha(h)==B330_JOIN_HEADER_SHA and
         sha(overlay)==B330_J0HX_OVERLAY_SHA,
         "B330 exact independently host-proven J0HX transformation drift")
    if z330 is not None:
        need(h==z330.read("b250_render_B330_join_wait_REVIEW_ONLY.h") and
             overlay==z330.read("b265_live_B330_J0HX_REVIEW_ONLY.c"),
             "optional original B330 ZIP disagrees with pinned J0HX source")
    need(sha(z326.read(
         "B326_GAIN_C0HX_COMPACT_APP_REVIEW_ONLY_DO_NOT_FLASH.bin"))==
         B326_COMPACT_APP_SHA,
         "B326 reference compact app changed")
    r326=json.loads(z326.read("receipt.json"))
    hooks=json.loads(z326.read("b326_nine_original_sites.json"))
    need(len(hooks)==9 and len({v["address"] for v in hooks})==9 and
         sum(v["replacement"]=="bb903_text" for v in hooks)==2 and
         sum(v["replacement"]=="b265_footer" for v in hooks)==2 and
         sum(v["replacement"]=="b271_filter" for v in hooks)==1 and
         r326["candidate_app_bytes"]==185128 and
         r326["original_static_free_ram_bytes"]==5856 and
         r326["original_CPU1_mailbox_64byte_aligned"] is True,
         "B326 original 7+2 call or memory baseline changed")
    return dict(main_source=modified,join_header=h,join_overlay=overlay,
                original_hooks=hooks,original_B326_app=z326.read(
                    "B326_GAIN_C0HX_COMPACT_APP_REVIEW_ONLY_DO_NOT_FLASH.bin"))
def mapped_aliases(z313,z323,new_sy):
    """Use real NEW native ELF symbols, never stale B326 overlay addresses."""
    original=z313.read("auto_overlay.ld").decode()
    entries=re.findall(r"^([A-Za-z_]\w*) = (0x[0-9a-fA-F]+);$",original,re.M)
    need(len(entries)>=45 and len(entries)==len({x for x,_ in entries}),
         "original 53 AUTO alias values missing or duplicate")
    original_sy=b313.b307.prior.symbols(z313.read("symbols.txt").decode())
    result=original
    relocated=[]
    for name,old in entries:
        need(b313.b307.prior.sym(original_sy,name)==int(old,16),
             "B313 exact original linker alias changed: "+name)
        current=b313.b307.prior.sym(new_sy,name)
        line=f"{name} = {old};"
        need(result.count(line)==1,"alias name ambiguity: "+name)
        result=result.replace(line,f"{name} = {hex(current)};",1)
        if current!=int(old,16):relocated.append(name)
    need(len(relocated)>0,
         "relocated main with B330 timer change unexpectedly has zero moved aliases")
    return result.encode(),relocated
def overlay_proxy(z313,out,linked,alias_text,join_header):
    source_receipt={
        "original_nine_calls":linked["original_nine_calls"],
        "boot_hook":linked["boot_hook"],
        "native_static_free_ram_bytes":linked["native_static_free_ram_bytes"],
        "flash_approved":False}
    overrides={
      "B313_NATIVE_PARENT_REVIEW_ONLY.bin":
         (out/"B313_NATIVE_PARENT_REVIEW_ONLY.bin").read_bytes(),
      "B313_TIMER_PROBE_REBASED_APP_REVIEW_ONLY_DO_NOT_FLASH.bin":
         (out/"B313_TIMER_PROBE_REBASED_APP_REVIEW_ONLY_DO_NOT_FLASH.bin").read_bytes(),
      "auto_overlay.ld":alias_text,
      "b250_render.h":join_header,
      "receipt.json":json.dumps(source_receipt,sort_keys=True).encode(),
    }
    class View:
        def read(self,name):return overrides[name] if name in overrides else z313.read(name)
    return View()
def restore_original_fmus_calls(out,linked,build,reference_hooks):
    original=bytearray((out/"B313_NATIVE_PARENT_REVIEW_ONLY.bin").read_bytes())
    candidate=bytearray(build["_candidate_app"])
    hooks=json.loads((out/"b314_nine_hooks.json").read_text())
    actual=linked["original_nine_calls"]
    need(len(hooks)==len(actual)==len(reference_hooks)==9,
         "native compiler generated different count of original CALL sites")
    restored=[]
    selected=[]
    for index,(h,orig,reference) in enumerate(zip(hooks,actual,reference_hooks)):
        pc=int(h["address"],16)
        off=pc-APP_BASE
        need(h["original"]==orig["original"]==reference["original"] and
             h["address"]==orig["address"] and
             h["replacement"]==orig["replacement"] and
             original[off:off+4].hex()==h["before"]==orig["before"] and
             candidate[off:off+4].hex()==h["after"],
             "B331 native compiler changed original source CALL window "+str(index))
        if reference["replacement"]=="bb903_text":
            need(reference["original"]=="bb903_text" and
                 h["replacement"]=="b265_footer",
                 "original direct FMUS CALL semantics drift")
            candidate[off:off+4]=original[off:off+4]
            h["replacement"]="bb903_text"
            h["destination"]=hex(b313.b307.prior.sym(
                b313.b307.prior.symbols((out/"symbols.txt").read_text()),
                "bb903_text"))
            h["after"]=h["before"]
            restored.append(h["address"])
        else:
            need(h["replacement"]==reference["replacement"],
                 "unknown new redirect, refusing "+str(index))
            expected=b313.b307.prior.op_call(pc,int(h["destination"],16))
            need(candidate[off:off+4]==expected,
                 "new JMP/CALL opcode did not match reloc symbol")
            selected.append(h["address"])
    need(len(restored)==2 and len(selected)==7 and
         len(candidate)<=ORIGINAL_EXE_LIMIT and
         len(candidate)>=len(original) and
         candidate.count(b"FM-1_994")==2 and
         b"FM-1_857" not in candidate,
         "FM857 occupied executable headroom exceeded, or identity drift")
    authorized={int(h["address"],16)-APP_BASE+i
                for h in hooks for i in range(4)}
    changed={i for i,(before,after) in enumerate(zip(original,candidate))
             if before!=after}
    need(changed<=authorized and
         all(int(h["address"],16)-APP_BASE not in changed
             for h in hooks if h["replacement"]=="bb903_text"),
         "B331 unexpectedly changed main-code bytes outside seven redirected CALLs")
    result=bytes(candidate)
    (out/"B331_J0HX_JOIN_WAIT_APP_REVIEW_ONLY_DO_NOT_FLASH.bin").write_bytes(result)
    # Legacy B314 intermediate is a nine-redirect staged image. The final
    # B331 program restores two original direct FMUS calls; retain exactly
    # ONE authoritative binary under every legacy packaging filename.
    (out/"B314_REBASED_APP_REVIEW_ONLY_DO_NOT_FLASH.bin").write_bytes(result)
    (out/"B313_TIMER_PROBE_REBASED_APP_REVIEW_ONLY_DO_NOT_FLASH.bin").write_bytes(result)
    (out/"b314_nine_hooks.json").write_text(
        json.dumps(hooks,indent=2,sort_keys=True)+"\n")
    (out/"B331_REAL_NINE_NATIVE_CALLS.json").write_text(
        json.dumps(hooks,indent=2,sort_keys=True)+"\n")
    return dict(
        selected_final_app=result,
        native_application_bytes=len(result),
        final_app_sha256=sha(result),
        original_FM857_executable_bytes=ORIGINAL_EXE_LIMIT,
        preserved_original_executable_suffix_bytes=ORIGINAL_EXE_LIMIT-len(result),
        original_CPU1_mailbox_64byte_aligned=True,
        original_20byte_CPU1_link=True,
        original_direct_FMUS_calls_preserved=2,
        original_filter_and_auto_redirects=7,
        changed_parent_code_bytes_in_authorized_sites=len(changed),
        source_and_join_telemetry_semantics_only=True)
def verify_emulator(out,z313,z323,z326,proxy,linked,build):
    sy=b313.b307.prior.symbols((out/"symbols.txt").read_text())
    native_result=b314.emulator(
        out,proxy,build["selected_final_app"],sy,linked["boot_hook"])
    need(native_result["emulator_cases_passed"]==9,
         "B331 nine native emulator cases failed")
    new=out/"B314_NINE_CASE_NATIVE_EMULATOR_REVIEW_ONLY.zip"
    with zipfile.ZipFile(new) as z:
        need(z.testzip() is None,"new nine-case ZIP CRC")
        actual=json.loads(z.read("receipt.json"))
    matches={}
    for family,archive,member in (
        ("B313",z313,"B313_NINE_CASE_NATIVE_EMULATOR_REVIEW_ONLY.zip"),
        ("B323",z323,"B313_NINE_CASE_NATIVE_EMULATOR_REVIEW_ONLY.zip"),
        ("B326",z326,"B314_NINE_CASE_NATIVE_EMULATOR_REVIEW_ONLY.zip")):
        with zipfile.ZipFile(io.BytesIO(archive.read(member))) as z:
            need(z.testzip() is None,"reference emulator ZIP CRC "+family)
            old=json.loads(z.read("receipt.json"))
            equal=b308.compare(old,actual)
            need(len(equal)==9 and sum(len(x) for x in equal.values())==45,
                 family+" direct 9-case, 45 musical hash parity incomplete")
            matches[family]=equal
    for row in actual["cases"]:
        need(row["case_pass"] is True and row["returncode"]==0 and
             not row["trace_budget_exhausted"],
             "B331 emulator case failed or trace budget exhausted")
    fault={r["name"]:r for r in actual["cases"]}["parallel_digest_fault"]
    need(fault["words"]["first_failure"]==6,
         "CPU1 digest fault fail-closed code changed")
    (out/"B331_THREE_REFERENCE_45_HASH_MUSICAL_PARITY.json").write_text(
        json.dumps(matches,indent=2,sort_keys=True)+"\n")
    return dict(emulator_cases_passed=9,
                emulator_matches_B313_B323_B326_45_fields_each=True,
                cpu1_digest_fault_first_failure=6,
                simulated_cpu1_join_software_behaviour_unchanged=True)
def main():
    ap=argparse.ArgumentParser(description=__doc__,add_help=False)
    for label in INPUTS:
        ap.add_argument("--"+label+"-zip",type=Path)
    ap.add_argument("--b330-zip",type=Path,
                    help="optional source evidence ZIP; not needed for target build")
    ap.add_argument("--source-only",action="store_true",
                    help="PIN + exact source reversion + reference ZIP gates; do not compile")
    args,original_b313_args=ap.parse_known_args()
    chosen={key:locate(key,getattr(args,key+"_zip")) for key in INPUTS}
    b313_original_native=b313.native_review
    b313_original_emu=b313.emulate
    original_output=b313.OUTPUT
    old_argv=sys.argv
    staging=[]
    outcome=dict(status="STOP B331 not attempted",
        guards_pass=False,native_compiled=False,
        emulator_cases_passed=0,firmware_generated=False,
        flash_approved=False,hardware_trial_approved=False,
        device_access=False,physical_CPU1_join_WCET_measured=False,
        actual_hardware_TIMER_calibrated=False,
        adaptive_second_voice_enabled=False,
        original_FM857_occupied_executable_bytes=ORIGINAL_EXE_LIMIT)
    try:
        with ExitStack() as stack:
            z313=stack.enter_context(safezip(chosen["b313"]))
            z323=stack.enter_context(safezip(chosen["b323"]))
            z326=stack.enter_context(safezip(chosen["b326"]))
            z330=None
            if args.b330_zip is not None:
                candidate=args.b330_zip
                need(candidate.is_file() and not candidate.is_symlink() and
                     sha(candidate.read_bytes())==B330_ARCHIVE_SHA,
                     "optional original B330 source ZIP SHA mismatch")
                z330=stack.enter_context(safezip(candidate))
            state=authenticate(z313,z323,z326,z330)
            outcome.update(source_sha256={k:v[1] for k,v in INPUTS.items()},
                           original_B330_source_evidence_zip_sha256=B330_ARCHIVE_SHA,
                           B330_binary_zip_download_required=False,
                           exact_B323_gain_only_source_verified=True,
                           B330_exact_reversible_join_relocation_verified=True,
                           B326_full_CPU1_linked_J0HX_source_derived_exactly=True)
            if args.source_only:
                outcome.update(status="PASS B331 THREE NATIVE ARCHIVES + EXACT B330 SOURCE / NO FWSC",
                               guards_pass=True)
                print(json.dumps(outcome,indent=2,sort_keys=True))
                return 0
            proxy_box=[]
            build_info=[]
            def native_review_modified(out,original,prereq):
                staging.append(out)
                staged_main=(out/"main_b300.c").read_bytes()
                need(sha(staged_main)==ORIG_MAIN_SHA,
                     "B313 stage original main changed before safe B323 gain patch")
                staged_header=(out/"b250_render.h").read_bytes()
                need(sha(staged_header)==b330.HEADER_SHA,
                     "B313 generated header not exact original B330 parent")
                need(b322.patch(staged_main,"signed32")==state["main_source"],
                     "B323 bounded mixer transform mismatch")
                need(b330.patch_header(staged_header)==state["join_header"],
                     "B330 join instrumentation transform mismatch")
                (out/"main_b300.c").write_bytes(state["main_source"])
                (out/"b250_render.h").write_bytes(state["join_header"])
                linked=b313_original_native(out,original,prereq)
                sy=b313.b307.prior.symbols((out/"symbols.txt").read_text())
                need(linked["cpu1_mailbox_64byte_aligned"] is True and
                     linked["original_20_byte_transport_link"] is True and
                     linked["native_static_free_ram_bytes"]==5856,
                     "B331 native CPU1 mail, stack, link or RAM drift")
                maptext,relocated=mapped_aliases(z313,z323,sy)
                proxy=overlay_proxy(z313,out,linked,maptext,state["join_header"])
                proxy_box.append(proxy)
                overlay_source=state["join_overlay"]
                auto=b314.native_overlay(
                    out,proxy,sy,z326.read("b314_telemetry.h"),
                    optimize="-Oz",source_transform=lambda _:overlay_source)
                selected=restore_original_fmus_calls(
                    out,linked,auto,state["original_hooks"])
                build_info.append(dict(selected))
                # The unchanged/host-proven original 57-case test was run in
                # B330. The completed native program's musical parity still
                # has to pass 9 native emulator cases AFTER linking.
                original_uncompacted_app_sha=linked["candidate_native_app_sha256"]
                linked.update(
                    candidate_native_app_sha256=selected["final_app_sha256"],
                    rebased_app_bytes=selected["native_application_bytes"],
                    b331_original_precompact_B313_app_sha256=original_uncompacted_app_sha,
                    b331_integrated_JOIN_WAIT=True,
                    b331_original_9_native_calls=len(linked["original_nine_calls"]),
                    b331_compact_auto_bytes=auto["auto_overlay_bytes"],
                    b331_filter_bytes=auto["filter_overlay_bytes"],
                    b331_relocated_alias_names=relocated,
                    b331_native_parent_bytes=linked["native_parent_bytes"],
                    b331_compact_app_bytes=selected["native_application_bytes"],
                    b331_compact_app_sha256=selected["final_app_sha256"],
                    original_CPU1_mailbox_64byte_aligned=True,
                    original_20byte_CPU1_link=True)
                return linked
            def emulator_modified(out,accepted,newapp,sy,boot,reference_b308):
                need(len(proxy_box)==len(build_info)==1 and
                     newapp==build_info[0]["selected_final_app"],
                     "B331 new/emulated program not exact 7+2 native candidate")
                evidence=verify_emulator(
                    out,z313,z323,z326,proxy_box[0],
                    {"boot_hook":boot},build_info[0])
                return evidence
            b313.native_review=native_review_modified
            b313.emulate=emulator_modified
            b313.OUTPUT=OUTPUT
            sys.argv=[old_argv[0]]+original_b313_args
            rc=b313.main()
            need(len(staging)==1 and (staging[0]/OUTPUT).is_file(),
                 "B331 incomplete prior to exact native archive")
            stage=staging[0]
            artifact=stage/OUTPUT
            with zipfile.ZipFile(artifact) as z:
                need(z.testzip() is None,"new B331 native review archive CRC failed")
                allfiles={n:z.read(n) for n in z.namelist()}
            receipt=json.loads(allfiles["receipt.json"])
            # Do not overwrite the B313 runner's ACTUAL native/emulator result
            # with our initial STOP defaults. Preserve PASS only when real
            # nine-case evidence is already in the generated archive.
            receipt.update({key:value for key,value in outcome.items()
                            if key not in ("status","guards_pass",
                                           "native_compiled","emulator_cases_passed")})
            receipt.update(native_compiled=bool(receipt.get("native_elf_sha256")),
                           source_parent_B323_gain=True,
                           J0HX_existing_TIMER_join_observer=True,
                           CPU1_mailbox_unchanged=True,
                           no_additional_static_RAM=True,
                           no_new_FM_voices=True,
                           physical_timer_calibrated=False,
                           no_FWSC=True)
            if rc==0 and len(build_info)==1:
                final=build_info[0]
                need(receipt.get("emulator_cases_passed")==9 and
                     receipt.get("emulator_matches_B313_B323_B326_45_fields_each") is True and
                     final["native_application_bytes"]<=ORIGINAL_EXE_LIMIT,
                     "new native J0HX final acceptance gate incomplete")
                receipt["guards_pass"]=True
                receipt["status"]="PASS B331 J0HX JOIN TIMER NATIVE + 9x3 MUSICAL PARITY / NO FWSC"
            else:
                receipt["guards_pass"]=False
                receipt["status"]="STOP B331: "+str(
                    json.loads(allfiles["receipt.json"]).get("status","native incomplete"))
            receipt["firmware_generated"]=False
            receipt["flash_approved"]=False
            receipt["hardware_trial_approved"]=False
            receipt["device_access"]=False
            receipt["adaptive_second_voice_enabled"]=False
            allfiles["receipt.json"]=(json.dumps(receipt,indent=2,sort_keys=True)+"\n").encode()
            allfiles["README_REVIEW_ONLY.txt"]=(
                "B331 native FM-1_994 J0HX review APP is NOT firmware.\n"
                "NO FWSC, M-UPGRADE, USB, NOR, Companion restart or device write.\n"
                "Output measures CPU0 JOIN wait, not CPU1 total execution time.\n"
                "Even native 9/9 musical parity is NOT hardware-time acceptance.\n"
                "B328 M-Flasher full-NOR acquisition remains blocked on bespoke FM857.\n"
            ).encode()
            with zipfile.ZipFile(artifact,"w",zipfile.ZIP_DEFLATED) as z:
                for name,data in sorted(allfiles.items()):
                    z.writestr(name,data)
            with zipfile.ZipFile(artifact) as z:
                need(z.testzip() is None,"B331 final rewritten ZIP CRC")
            print(receipt["status"])
            print("UPLOAD:",artifact)
            print("NO FWSC / NO FLASH / CURRENT FM857 UNCHANGED")
            return 0 if receipt["guards_pass"] else 1
    except (Exception,SystemExit) as e:
        outcome["status"]="STOP B331: "+type(e).__name__+": "+str(e)
        print(outcome["status"],file=sys.stderr)
        if staging:
            stage=staging[0]
            (stage/"B331_error_traceback.txt").write_text(traceback.format_exc())
            # Preserve existing B313 STOP artifact; no firmware was generated.
            print("UPLOAD:",stage/OUTPUT)
        return 1
    finally:
        b313.native_review=b313_original_native
        b313.emulate=b313_original_emu
        b313.OUTPUT=original_output
        sys.argv=old_argv

if __name__=="__main__":
    raise SystemExit(main())
