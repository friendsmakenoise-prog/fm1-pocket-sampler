#!/usr/bin/env python3
"""B314 OWNER-VISIBLE CPU0 TIMER - exact B313 native-parent overlay review.

DO NOT FLASH: rebuild only B265 performance-display AUTO and B271 filter
overlays, keeping the exact accepted B313 native CPU0/CPU1 parent ELF, BSS,
20-byte transport ABI, original 64-byte CPU1 mailbox and 9 call windows.
The readout occupies the already intercepted HPEK slot (x75/114, y220):
CPU0 first-voice peak TIMER ticks, with FMUS (x144/185), VPEK, TOT,
CTL/OPS/MIX, LATE/FLIP retained. Render work happens on UI strips, never
inside a FM voice or CPU1 worker. Low-priority refresh nominally ~1Hz.
Full 9-case emulator comparison runs against the B313 owner baseline.
This generates ONLY a review ZIP, no FWSC or flashable firmware.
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
import beta307_two_voice_native_review as b307
import beta308_two_voice_emulator_compare as b308
import beta313_native_timer_pretrial_review as b313

BUILD=ROOT/"hardware/ac791n/build"
B313_NAME="B313_NATIVE_TIMER_PROBE_EMULATOR_PREFLIGHT_REVIEW_ONLY.zip"
B313_SHA="80fc4c09781ddcecd542e3aeaadb45b7210f84951f598c679b49ef4d2fad9a32"
B313_MAIN_ELF_SHA="78068c3a0225ba53da98821c29b93b6fedec51aacd9d4f84e54576b4e0524fe6"
B313_APP_SHA="8e472bba7bf63a61188e911f00bcf16cadcd4992c1667d0faadc21a6b95367eb"
B313_PARENT_SHA="e615a4f60435548b6190b8148f862c2cace57a1dd7e71317c983540ad9c8079e"
B313_B265_SHA="2bd26c9662b4a4408ba7750163e466e12ea83b3ea3c549838944f32d5293e67a"
OUTPUT="B314_OWNER_VISIBLE_TIMER_NATIVE_EMULATOR_REVIEW_ONLY.zip"
APP=b307.APP
OLD_POLL='''    if(perf_page()&&!bb903_prepared&&!bb903_dirty_mask){
        unsigned current=state();
        if(DISPLAYED!=current+1u){DISPLAYED=current+1u;bb903_dirty_mask|=0x6000u;}
    }'''
NEW_POLL='''    if(perf_page()&&!bb903_prepared&&!bb903_dirty_mask){
        unsigned current=state();
        uint32_t now=T;
        uint32_t displayed=DISPLAYED; /* CPU0-owned pad0[5], 3 state bits. */
        if(b314_footer_due(displayed,current+1u,now,b313_voice_count)){
            DISPLAYED=b314_footer_stamp(current+1u,now);
            bb903_dirty_mask|=0x6000u; /* only existing footer strips */
        }
    }'''
FOOTER_START="void __attribute__((noinline,used)) b265_footer("
NEW_FOOTER='''/* B314: restore original FMUS x144/185, repurpose B313's HPEK
 * x75/114 as CPU0 first-voice PEAK TIMER ticks. No audio DSP changed.
 * '-----' means not sampled, 'OVER!' means >99999 raw TIMER ticks.
 * 5-digit formatting happens only while painting the footer strip. */
void __attribute__((noinline,used)) b265_footer(uint16_t *px,uint32_t sy,int32_t x,int32_t y,const char *s,uint16_t color,uint32_t scale){
    unsigned current;
    if(x==144||x==185){ /* Original FMUS label and 4-digit value. */
        bb903_text(px,sy,x,y,s,color,scale);
        return;
    }
    if(x!=75&&x!=114)return;
    current=state();
    if(x==75){
        const char *label=current==B265_ON?"C0PK":
            current==B265_FLASH?"FLASH":
            current==B265_WORK?"WORK":
            current==B265_AUDIO?"AUDIO":
            current==B265_POWER?"POWER":"SING";
        bb903_text(px,sy,75,220,label,current==B265_ON?0x07e0u:0xffe0u,1);
    }else{
        char digits[6];
        if(current==B265_ON)
            b314_footer_decimal5(digits,b313_peak_voice_ticks,b313_voice_count!=0u);
        else if(current==B265_WORK)
            b314_footer_decimal5(digits,gate()[6],1u);
        else b314_footer_decimal5(digits,0u,0u);
        bb903_text(px,sy,114,220,digits,0xffffu,1);
    }
}
'''
def sha(data:bytes)->str:return hashlib.sha256(data).hexdigest()
def need(v,msg):
    if not v:raise ValueError("STOP B314: "+msg)
def single(s,a,b):
    need(s.count(a)==1,"ambiguous B313 source anchor "+a[:70])
    return s.replace(a,b,1)
def locate(name,digest,specified=None):
    paths=([specified] if specified is not None else
           [BUILD/name,Path.home()/"Downloads"/name]+
           sorted(BUILD.glob("B3*/"+name))+
           sorted(BUILD.glob("B3*/*/"+name)))
    for path in paths:
        if (path and path.is_file() and not path.is_symlink()
                and 0<path.stat().st_size<20_000_000 and
                sha(path.read_bytes())==digest):
            return path
    raise ValueError("STOP B314: missing exact SHA-pinned "+name)
def readzip(path):
    z=zipfile.ZipFile(path)
    names=z.namelist()
    need(z.testzip() is None and len(names)==len(set(names))
         and all(n and not n.startswith("/") and ".." not in n.split("/") for n in names),
         "unsafe ZIP/CRC "+str(path))
    return z
def patch_footer(raw:bytes)->bytes:
    need(sha(raw)==B313_B265_SHA,"B313 B265 display source SHA drift")
    source=raw.decode("utf-8")
    header='#include "b265_policy.h"'
    alias='extern b247_mb_t b228_mb;'
    s=single(source,header,header+'\n#include "b314_telemetry.h"')
    s=single(s,alias,alias+'\nextern volatile uint32_t b313_peak_voice_ticks,b313_voice_count;')
    s=single(s,OLD_POLL,NEW_POLL)
    start=s.find(FOOTER_START)
    need(start>=0 and s.count(FOOTER_START)==1 and
         s.endswith('\n}\n') and
         'if(x!=75)return;' in s[start:] and
         s[:start].count('b314_footer_due')==1,
         "B313 original footer trailing function/drift")
    old=s[start:]
    s=s[:start]+NEW_FOOTER
    inverse=single(s,NEW_FOOTER,old)
    inverse=single(inverse,NEW_POLL,OLD_POLL)
    inverse=single(inverse,alias+'\nextern volatile uint32_t b313_peak_voice_ticks,b313_voice_count;',alias)
    inverse=single(inverse,header+'\n#include "b314_telemetry.h"',header)
    need(inverse==source,"B314 altered unrelated audio/worker/UI source")
    need(s.count('bb903_text(px,sy,x,y,s,color,scale);')==1 and
         s.count('bb903_dirty_mask|=0x6000u;')==1,
         "FMUS pass-through or bounded-footer refresh not unique")
    return s.encode("utf-8")
def ensure_b313(z):
    r=json.loads(z.read("receipt.json"))
    need(r.get("guards_pass") is True and
         r.get("native_compiled") is True and
         r.get("emulator_cases_passed")==9 and
         r.get("nine_case_audio_state_bit_parity") is True and
         r.get("cpu1_mailbox_64byte_aligned") is True and
         r.get("original_20_byte_transport_link") is True and
         r.get("adaptive_second_voice_enabled") is False and
         r.get("firmware_generated") is False,
         "B313 owner acceptance gates incomplete")
    pins={
      "B313_TIMER_PROBE_NATIVE_REVIEW_ONLY.elf":B313_MAIN_ELF_SHA,
      "B313_NATIVE_PARENT_REVIEW_ONLY.bin":B313_PARENT_SHA,
      "B313_TIMER_PROBE_REBASED_APP_REVIEW_ONLY_DO_NOT_FLASH.bin":B313_APP_SHA,
      "b265_live.c":B313_B265_SHA
    }
    for name,expected in pins.items():
        need(sha(z.read(name))==expected,name+" exact B313 original SHA drift")
    # Pin real 5x7 glyph advance: five value glyphs at x114 end
    # *exactly* at original FMUS x144, with zero pixel overlap.
    main=z.read("main_b300.c")
    need(b"x+=(int32_t)(6u*scale); txt++" in main and
         114+5*6==144 and 75+5*6<114,
         "B314 diagnostic footer would overlap existing FMUS strip")
    sy=b307.prior.symbols(z.read("symbols.txt").decode())
    need(b307.prior.sym(sy,"b228_mb")==0x01c1db40 and
         b307.prior.sym(sy,"b228_stack")==0x01c1dbc0 and
         b307.prior.sym(sy,"b251_batch")==0x01c1e7c0 and
         b307.prior.sym(sy,"link")==0x01c1e8f8 and
         b307.prior.sym(sy,"_bss_end")==0x01c1e920 and
         b307.prior.sym(sy,"b313_peak_voice_ticks")>=0x01c1e90c,
         "original B313 CPU1/mailbox/diagnostic native geometry changed")
    return r,sy
def native_overlay(out,z,sy,header:bytes,optimize:str="-Os",source_transform=None)->dict:
    sys.path.insert(0,str(ROOT/"hardware/ac791n/tools"))
    import build_beta01 as tc
    source=patch_footer(z.read("b265_live.c"))
    # Optional B316 optimization applies strictly AFTER authentic B314
    # source validation and is independently inverted/reviewed by caller.
    if source_transform is not None:
        need(callable(source_transform),"B316 source transformer must be callable")
        source=source_transform(source)
        need(isinstance(source,bytes) and source.count(b'b265_footer(')==1
             and source.count(b'b265_poll(')==1,
             "B316 optimizer changed entry points or source shape")
    out.joinpath("b265_live.c").write_bytes(source)
    out.joinpath("b314_telemetry.h").write_bytes(header)
    # The B271 native filter includes b237_filter.h, which in turn includes
    # b237_coeff.h. Stage BOTH from accepted B313, not an unpinned project
    # include directory; their SHAs match exact B307 predecessors.
    pinned_filter_headers={
        "b237_filter.h":"d3dadb7cd54b8d30dcfbd176c40f12c2db691abd397f0e5d3727d23014b8ea2c",
        "b237_coeff.h":"fad826ded3f29607ee8ce16ab99b11fb9297f3a6e084871d205ffd0fd9a721a0",
    }
    for name in ("runtime.c","b271_fast.c","b271_fast.h","b265_policy.h",
                 "b250_render.h","b247_protocol.h","bboy_msfa_core.h",
                 "b259_power.h",*pinned_filter_headers):
        raw=z.read(name)
        if name in pinned_filter_headers:
            need(sha(raw)==pinned_filter_headers[name],
                 "exact B307/B313 filter header checksum mismatch "+name)
        out.joinpath(name).write_bytes(raw)
    need(all((out/name).read_bytes()==z.read(name)
             for name in pinned_filter_headers),
         "B314 staged native filter dependency drift")
    original_map=z.read("auto_overlay.ld").decode()
    a={key:int(val,16) for key,val in re.findall(
       r"^([A-Za-z_]\w*) = (0x[0-9a-fA-F]+);$",original_map,re.M)}
    need(len(a)>=45 and
         "b313_peak_voice_ticks" not in a and
         "b313_voice_count" not in a,
         "unexpected B313 AUTO aliases")
    for key,addr in a.items():
        need(b307.prior.sym(sy,key)==addr,
             "accepted B313 overlay base alias mismatch "+key)
    a["b313_peak_voice_ticks"]=b307.prior.sym(sy,"b313_peak_voice_ticks")
    a["b313_voice_count"]=b307.prior.sym(sy,"b313_voice_count")
    base=z.read("B313_NATIVE_PARENT_REVIEW_ONLY.bin")
    start=APP+len(base)
    b307.prior.write_ld(out/"auto_overlay.ld",a,start,"b265_prepare")
    need(optimize in ("-Os","-Oz"),"B316 unapproved compiler flag")
    flags=["-std=c11",optimize,"-ffunction-sections","-fdata-sections",
           "-fno-builtin","-Wall","-Werror"]
    b307.prior.native_tool(tc,out,"cc",*flags,"-I",out,
                           "-c",out/"b265_live.c","-o",out/"auto_overlay.o")
    b307.prior.native_tool(tc,out,"cc",*flags,"-ffreestanding","-I",out,
                           "-c",out/"runtime.c","-o",out/"runtime.o")
    roots=[v for key in b307.prior.AUTO_ROOTS for v in ("-u",key)]
    ae=out/"B314_AUTO_READOUT_REVIEW_ONLY.elf"
    b307.prior.native_tool(tc,out,"pi32v2/bin/ld","--gc-sections",
                           *roots,"-T",out/"auto_overlay.ld",
                           out/"auto_overlay.o",out/"runtime.o","-o",ae)
    sections=b307.prior.elf_sections(ae.read_bytes())
    auto=sections[".text"][1]
    need(sections[".text"][0]==start and 0<len(auto)<16384 and
         all(not sections.get(n,(0,b""))[1] for n in
             (".bss",".data",".sdata",".sbss",".ram_text",".forbidden")),
         "AUTO display overlay grew RAM or has wrong placement")
    asy=b307.prior.symbols(
        b307.prior.native_tool(tc,out,"common/bin/objdump","-t",ae))
    for symbol in ("b265_prepare","b265_poll","b265_footer","b265_audio_quiet",
                   "b265_flash_quiet"):
        need(b307.prior.sym(asy,symbol)>0,symbol+" missing from AUTO link")
    start_filter=start+len(auto)
    b307.prior.write_ld(out/"fast_overlay.ld",
        {"b237_run":b307.prior.sym(sy,"b237_run")},
        start_filter,"b271_filter")
    b307.prior.native_tool(tc,out,"cc",*flags,"-I",out,
        "-c",out/"b271_fast.c","-o",out/"fast_overlay.o")
    fe=out/"B314_FILTER_REBASED_REVIEW_ONLY.elf"
    b307.prior.native_tool(tc,out,"pi32v2/bin/ld","--gc-sections",
        "-u","b271_filter","-T",out/"fast_overlay.ld",
        out/"fast_overlay.o","-o",fe)
    fs=b307.prior.elf_sections(fe.read_bytes())
    filt=fs[".text"][1]
    need(fs[".text"][0]==start_filter and 0<len(filt)<=8192 and
         all(not fs.get(n,(0,b""))[1] for n in
             (".bss",".data",".sdata",".sbss",".ram_text",".forbidden")),
         "original resonant filter overlay layout/RAM drift")
    fsy=b307.prior.symbols(
        b307.prior.native_tool(tc,out,"common/bin/objdump","-t",fe))
    r=json.loads(z.read("receipt.json"))
    hooks=r["original_nine_calls"]
    need(len(hooks)==9 and len({x["address"] for x in hooks})==9,
         "exact B313 nine hook set missing/duplicate")
    candidate=bytearray(base)
    patches=[]
    for h in hooks:
        pc=int(h["address"],16)
        offset=pc-APP
        need(0<=offset<len(base)-4 and
             candidate[offset:offset+4].hex()==h["before"],
             "original B313 parent instruction mismatch "+h["address"])
        sym=fsy if h["replacement"]=="b271_filter" else asy
        dest=b307.prior.sym(sym,h["replacement"])
        opcode=b307.prior.op_call(pc,dest)
        candidate[offset:offset+4]=opcode
        patches.append(dict(address=h["address"],original=h["original"],
                            replacement=h["replacement"],
                            before=h["before"],after=opcode.hex(),
                            destination=hex(dest)))
    candidate.extend(auto);candidate.extend(filt)
    need(candidate.count(b"FM-1_994")==2 and
         b"FM-1_857" not in candidate and
         len(candidate)<0x40000 and
         b307.BANK-b307.FLASH_APP-len(candidate)>=4096,
         "app identity/sound-bank protected flash margin")
    before=z.read("B313_TIMER_PROBE_REBASED_APP_REVIEW_ONLY_DO_NOT_FLASH.bin")
    original_offsets={int(h["address"],16)-APP for h in hooks}
    need(all(i in {offset+j for offset in original_offsets for j in range(4)}
             or b==candidate[i] for i,b in enumerate(before[:len(base)])),
         "B314 changed native app outside nine accepted patch windows")
    out.joinpath("B314_REBASED_APP_REVIEW_ONLY_DO_NOT_FLASH.bin").write_bytes(candidate)
    out.joinpath("B313_NATIVE_PARENT_UNCHANGED_REVIEW_ONLY.bin").write_bytes(base)
    need(out.joinpath("B313_NATIVE_PARENT_UNCHANGED_REVIEW_ONLY.bin").read_bytes()==base,
         "source app parent unexpectedly changed")
    out.joinpath("b314_nine_hooks.json").write_text(
         json.dumps(patches,indent=2)+"\n")
    return dict(native_original_elf_unchanged=True,
                original_cpu1_mailbox_64byte_aligned=True,
                original_20_byte_link_unchanged=True,
                original_static_free_ram=5856,
                native_parent_sha256=sha(base),
                overlay_source_sha256=sha(source),
                auto_overlay_bytes=len(auto),filter_overlay_bytes=len(filt),
                parent_program_bytes=len(base),rebased_app_bytes=len(candidate),
                rebased_app_sha256=sha(candidate),hooks_exact=9,
                protected_sound_bank_gap=b307.BANK-b307.FLASH_APP-len(candidate),
                display_footer_hook=hex(b307.prior.sym(asy,"b265_footer")),
                render_peak_symbol=hex(a["b313_peak_voice_ticks"]),
                render_count_symbol=hex(a["b313_voice_count"]),
                _candidate_app=candidate,_sy=sy,
                _boot_hook=r["boot_hook"])
def emulator(out,original_z,candidate:bytes,sy:dict,boot:int):
    with zipfile.ZipFile(io.BytesIO(original_z.read(
            "B313_NINE_CASE_NATIVE_EMULATOR_REVIEW_ONLY.zip"))) as z:
        need(z.testzip() is None,"B313 inner emulator CRC")
        reference=json.loads(z.read("receipt.json"))
        need(reference["emulator_cases_passed"]==9,"B313 reference 9-case receipt")
    def fixture():
        image,headers,aliases,pcs=b308.candidate_fixture()
        begin=APP-b308.layout.BASE
        end=begin+max(len(candidate),
            len(original_z.read(
             "B313_TIMER_PROBE_REBASED_APP_REVIEW_ONLY_DO_NOT_FLASH.bin")))
        need(end<=len(image),"B314 native app exceeds emulator flash")
        image[begin:end]=b"\xff"*(end-begin)
        image[begin:begin+len(candidate)]=candidate
        for n in b308.layout.ALIASES:
            aliases[n]=b307.prior.sym(sy,n)
        for n in b308.layout.TRACE:
            pcs[n]=b307.prior.sym(sy,n)
        pcs["b283_note_digest"]=b307.prior.sym(sy,"b283_note_digest")
        pcs["normal_loop"]=b307.prior.sym(sy,"normal_loop")
        aliases["b253_report"]=b308.layout.REPORT
        headers["b250_render.h"]=original_z.read("b250_render.h")
        return image,headers,aliases,pcs
    new,archive,_=b308.emulator_pass(
         fixture,sha(candidate),boot,
         "B314_NINE_CASE_NATIVE_EMULATOR_REVIEW_ONLY.zip",
         "B314_DISPLAY_TELEMETRY_ONLY")
    hashes=b308.compare(reference,new)
    shutil.copyfile(archive,
        out/"B314_NINE_CASE_NATIVE_EMULATOR_REVIEW_ONLY.zip")
    out.joinpath("matched_b313_audio_state_hashes.json").write_text(
        json.dumps(hashes,indent=2,sort_keys=True)+"\n")
    return dict(emulator_cases_passed=9,
                all_nine_audio_voice_drum_gain_state_hashes_match_b313=True,
                emulator_evidence_sha256=sha(archive.read_bytes()))
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--b313-zip",type=Path)
    ap.add_argument("--b307-zip",type=Path)
    ap.add_argument("--native-only",action="store_true",
                    help="Native overlay only, incomplete preflight (no approval)")
    args=ap.parse_args()
    BUILD.mkdir(parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix="B314_DISPLAY_PRETRIAL_",dir=BUILD))
    receipt=dict(guards_pass=False,native_overlay_compiled=False,
                 emulator_cases_passed=0,device_access=False,
                 physical_timer_observed=False,
                 real_time_deadline_calibrated=False,
                 adaptive_second_voice_enabled=False,
                 firmware_generated=False,flash_approved=False,
                 status="STOP B314 incomplete")
    try:
        b313_path=locate(B313_NAME,B313_SHA,args.b313_zip)
        b307_path=b308.locate() if args.b307_zip is None else args.b307_zip
        need(b308.sha(b307_path.read_bytes())==b308.ZIP_SHA,
             "B307 emulator reference exact SHA drift")
        b308.SOURCE_PATH=b307_path
        with readzip(b313_path) as z:
            r,sy=ensure_b313(z)
            header=(ROOT/"hardware/ac791n/review/b314/b314_telemetry.h").read_bytes()
            need(header.count(b"b314_footer_due")==1 and
                 header.count(b"b314_footer_decimal5")==1 and
                 b"B314_REFRESH_PHASES 24u" in header,
                 "pure B314 telemetry source guards missing")
            result=native_overlay(out,z,sy,header)
            candidate=result.pop("_candidate_app")
            symbols=result.pop("_sy")
            boot=result.pop("_boot_hook")
            receipt.update(result,native_overlay_compiled=True,
                           b313_source_zip_sha256=B313_SHA,
                           b307_source_zip_sha256=b308.ZIP_SHA)
            if args.native_only:
                receipt["status"]="INCOMPLETE B314: native display overlays linked, emulator not run"
            else:
                receipt.update(emulator(out,z,candidate,symbols,boot))
                receipt.update(guards_pass=True,
                  status="PASS B314 READ-ONLY VISIBLE TIMER + 9/9 DUAL-CORE AUDIO/STATE PARITY - NO FWSC")
    except (Exception,SystemExit) as exc:
        receipt.update(guards_pass=False,
            status="STOP B314: "+type(exc).__name__+": "+str(exc))
        out.joinpath("error_traceback.txt").write_text(traceback.format_exc())
    out.joinpath("receipt.json").write_text(
         json.dumps(receipt,sort_keys=True,indent=2)+"\n")
    out.joinpath("README_REVIEW_ONLY.txt").write_text(
        "B314 modifies ONLY auto/display/footer and rebased filter overlay.\n"
        "Native parent, CPU1 mailbox, BSS, stack, transport link and FM DSP\n"
        "are unchanged from exact accepted B313. The 5-digit C0PK readout\n"
        "at x75/114 is raw TIMER ticks for first CPU0 FM voice PEAK (boot\n"
        "lifetime); HPEK is temporarily replaced for diagnostic, VPEK and\n"
        "FMUS x144/185, TOT/CTL/OPS/MIX/LATE/FLIP are preserved.\n"
        "One low-priority dirty-footer redraw nominally every ~1 second.\n"
        "The 24MHz assumption is NOT hardware calibrated. No FWSC, device\n"
        "writes, USB protocol or permission to flash. Current FM857 stays.\n")
    package=out/OUTPUT
    with zipfile.ZipFile(package,"w",zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.iterdir()):
            if (f!=package and f.is_file() and
                    f.suffix in (".h",".c",".json",".txt",".log",
                                 ".elf",".bin",".ld",".zip")):
                z.write(f,f.name)
    with zipfile.ZipFile(package) as z:
        need(z.testzip() is None,"result archive CRC")
    print(receipt["status"])
    print("UPLOAD:",package)
    print("REVIEW ONLY / NO FWSC / FM857 UNTOUCHED")
    return 0 if receipt["guards_pass"] else 1
if __name__=="__main__":
    raise SystemExit(main())
