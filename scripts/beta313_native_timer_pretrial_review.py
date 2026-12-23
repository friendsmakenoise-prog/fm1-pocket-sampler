#!/usr/bin/env python3
"""B313: build/read-only-audit an ABI-safe native CPU timer probe, then emulate.

Exact B307 musical DSP/filter/auto parent; original B288 transport source
(recompiled, no opaque incompatible transport.o); B312 20-byte b250_link ABI.
Read-only CPU1 ACK snapshot and first-voice TIMER profiler, with the extra
prejoin voice HARD DISABLED (WCET=0). This is NOT calibrated or flashable.
Full native link + nine-case real two-core emulator require the Mac SDK.
"""
from __future__ import annotations
import argparse
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import traceback
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import beta307_two_voice_native_review as b307
import beta308_two_voice_emulator_compare as b308
import beta312_abi_safe_readiness_review as b312
import beta300_drum_fast32_native_review as b300
import beta310_ack_deadline_emulator_review as b310

BUILD=ROOT/"hardware/ac791n/build"
OUTPUT="B313_NATIVE_TIMER_PROBE_EMULATOR_PREFLIGHT_REVIEW_ONLY.zip"
B308="B308_B301_VS_B307_TWO_CORE_EMULATOR_REVIEW_ONLY.zip"
B308_SHA="52b338af242de8a3f00b5b3b28ce961bb6432b625dad8e3d3d86b7018c267862"
APP=b307.APP
BANK=b307.BANK
FLASH_APP=b307.FLASH_APP
HEAD_OLD="""    b250_voice(v[0],o[0]);
    unsigned b312_prejoin=1u;"""
HEAD_NEW="""    if(sent)b313_voice_begin();
    b250_voice(v[0],o[0]);
    if(sent)b313_voice_end();
    unsigned b312_prejoin=1u;"""
HEAD_DECL="""/* B313 CPU0 TIMER profiler; no worker writes or new link fields. */
extern void b313_voice_begin(void),b313_voice_end(void);
"""
TARGET_APPEND=r'''
/* B313 CPU0-only observer. 0 WCET forbids adaptive overlap.
 * No UART, SysEx, USB, mailbox write or timeout change.
 */
#include "b312_probe.h"
volatile uint32_t b313_peak_voice_ticks __attribute__((section(".b313_diag"),aligned(4),used));
volatile uint32_t b313_last_voice_ticks __attribute__((section(".b313_diag"),aligned(4),used));
volatile uint32_t b313_voice_count __attribute__((section(".b313_diag"),aligned(4),used));
volatile uint32_t b313_probe_count __attribute__((section(".b313_diag"),aligned(4),used));
static uint32_t b313_start_tick __attribute__((section(".b313_diag"),aligned(4),used));
void __attribute__((noinline,used)) b313_voice_begin(void){
    b313_start_tick=TIMER;
}
void __attribute__((noinline,used)) b313_voice_end(void){
    uint32_t elapsed=(uint32_t)(TIMER-b313_start_tick);
    b313_last_voice_ticks=elapsed;
    if(elapsed>b313_peak_voice_ticks)b313_peak_voice_ticks=elapsed;
    if(b313_voice_count!=0xffffffffu)b313_voice_count++;
}
int __attribute__((noinline,used)) b312_probe_pending(void){
    b313_probe_count++;
    SYNC();
    b312_probe_view v={0};
    v.now=TIMER;v.job_start=job_start;v.half_start=half_start;
    v.sequence=sequence;
    v.published_sequence=M.seq;
    v.published_sequence_inverse=M.seq_inv;
    v.ack=M.ack;v.bad=M.bad;
    v.enabled=enabled;v.failed=failed;v.inflight=inflight;
    v.next_voice_wcet_ticks=0u; /* NO calibrated FM WCET: always reject */
    v.join_reserve_ticks=0u;    /* NO calibrated join reserve */
    SYNC();
    if(v.published_sequence!=M.seq ||
       v.published_sequence_inverse!=M.seq_inv ||
       v.ack!=M.ack || v.bad!=M.bad)return 0;
    return (int)b312_probe_can_add_voice(&v);
}
'''
MOCK_INSERT=r'''
/* Host-only ordering assertions, no device TIMER. */
static unsigned b313_active_timer, b313_begin_count, b313_end_count;
void b313_voice_begin(void){
    assert(!b313_active_timer && rendered==0u);
    b313_active_timer=1u; ++b313_begin_count;
}
void b313_voice_end(void){
    assert(b313_active_timer && rendered==1u);
    b313_active_timer=0u; ++b313_end_count;
}
'''
def sha(data:bytes)->str:
    return hashlib.sha256(data).hexdigest()
def need(ok,why):
    if not ok:raise ValueError("STOP B313: "+why)
def one(s,a,b):
    need(s.count(a)==1,"ambiguous pinned source anchor "+a[:70])
    return s.replace(a,b,1)
def locate(name,digest,explicit=None):
    roots=([explicit] if explicit is not None else
           [BUILD/name,Path.home()/"Downloads"/name]+
           sorted(BUILD.glob("B2*/"+name))+
           sorted(BUILD.glob("B2*/*/"+name))+
           sorted(BUILD.glob("B3*/"+name))+
           sorted(BUILD.glob("B3*/*/"+name)))
    for p in roots:
        if p and p.is_file() and not p.is_symlink() and 0<p.stat().st_size<20_000_000:
            if sha(p.read_bytes())==digest:return p
    raise ValueError("STOP B313 missing SHA-pinned "+name)
def safezip(path):
    z=zipfile.ZipFile(path)
    names=z.namelist()
    need(z.testzip() is None and len(names)==len(set(names))
         and not any(n.startswith("/") or ".." in n.split("/") for n in names),
         "archive integrity/path: "+path.name)
    return z
def render_source(b312_header:bytes)->bytes:
    need(b312_header==b312.candidate(
            safe_header_source()),"B312 header does not invert to B307")
    s=b312_header.decode()
    s=one(s,HEAD_OLD,HEAD_NEW)
    s=one(s,"extern int b312_probe_pending(void);",
          "extern int b312_probe_pending(void);\n"+HEAD_DECL.rstrip())
    need(s.count(b312.OLD_TYPE)==1 and s.count("b312_probe_pending()==1")==1,
         "original 20-byte link changed or readiness repeated")
    inverse=one(s,"extern int b312_probe_pending(void);\n"+HEAD_DECL.rstrip(),
                "extern int b312_probe_pending(void);")
    inverse=one(inverse,HEAD_NEW,HEAD_OLD)
    need(inverse.encode()==b312_header,"B313 renderer changes unrelated source")
    return s.encode()
B307_HEADER=None
def safe_header_source():
    need(B307_HEADER is not None,"B307 header not pinned")
    return B307_HEADER
def transport_source(b288_transport:bytes)->bytes:
    s=b288_transport.decode()
    for marker in ("#define TIMER R(0x10804u)",
                   "#define JOB_TICKS 24000u",
                   "#define HALF_TICKS 120000u",
                   "static b250_link link;",
                   "M.result=result;M.result_inv=~result;M.completed=seq;last=seq;",
                   "SYNC();M.ack=seq;SYNC();",
                   "static int join(void *unused,uint32_t *digest)",
                   "return b251_quiet()?B250_QUIESCENT:B250_FATAL;"):
        need(marker in s,"B288 transport safety marker missing "+marker)
    need("b312_probe_pending" not in s and "b313_voice_" not in s,
         "pre-existing B313 symbols")
    return (s+"\n"+TARGET_APPEND).encode()
def stage_exact_bass_validator(out:Path)->str:
    """Regenerate the exact B242-used FM812 DX7/Bass generated include.

    The old B242 source-* build tree is unnecessary: the pinned FM812
    generator and its BK11B core source remain tracked in Git.
    """
    import beta123_fm812_with_bass as b123
    name="Beta123_BK11B_DX7_BASS_VALIDATOR.c"
    need(b123.INCLUDE==name,"FM812 validator name drift")
    main=(out/"main_b300.c").read_bytes()
    need(main.count(('#include "'+name+'"').encode())==1,
         "exact B307 main FM812 validator include drift")
    core=ROOT/"hardware/ac791n/project/bk11b_bank.c"
    need(core.is_file() and not core.is_symlink(),
         "original BK11B validator input missing")
    raw=core.read_bytes()
    need(sha(raw)==b123.BK11_SRC_SHA,"BK11B source SHA drift")
    generated=b123.validator(raw.decode("utf-8")).encode("utf-8")
    historical=BUILD/"beta123_dx7_bass_nor"/name
    if historical.exists() or historical.is_symlink():
        need(historical.is_file() and not historical.is_symlink()
             and historical.read_bytes()==generated,
             "historical FM812 validator differs from pinned generator")
    dest=out/name
    need(not dest.exists() and not dest.is_symlink(),
         "unexpected pre-existing B313 validator")
    dest.write_bytes(generated)
    need(dest.read_bytes()==generated,"generated validator roundtrip mismatch")
    return sha(generated)


def stage_exact_sampler_mode_codec(out:Path)->str:
    """Reproduce B242's modified FM830 sampler-mode codec byte-for-byte.

    B207's original codec source has an independent hard SHA pin; B237's
    preview transform enforces that SHA and restores the exact preview reset.
    Both generators are tracked; no missing old B242 directory is required.
    """
    import beta191_fm822_project_fx_repair as fx
    import beta207_fm830_sampler_modes_review as b207
    import beta242_filter_controls as b242
    name=b207.CODEC
    need(name=="beta207_bb71_stage_d_modes.c",
         "historical generated codec file name drift")
    main=(out/"main_b300.c").read_bytes()
    need(main.count(('#include "'+name+'"').encode())==1,
         "exact B307 main generated sampler-mode include drift")
    original=b207.codec(fx.module()).encode("utf-8")
    need(sha(original)==b207.B207_CODEC_SHA,
         "original B207 sample-mode codec SHA drift")
    generated=b242.preview_codec(original)
    need(isinstance(generated,bytes) and generated!=original
         and b'bb237_reset();' in generated,
         "B242 sampler/filter preview codec transform missing")
    historical=BUILD/"beta242_fm846_filter_characters_review"
    for old in sorted(historical.glob("source-*/"+name)):
        need(old.is_file() and not old.is_symlink()
             and old.read_bytes()==generated,
             "historical B242 generated sample codec differs")
    dest=out/name
    need(not dest.exists() and not dest.is_symlink(),
         "unexpected pre-existing B313 sampler-mode codec")
    dest.write_bytes(generated)
    need(dest.read_bytes()==generated,"sample codec roundtrip mismatch")
    return sha(generated)


def mock_source(b312_host:bytes)->bytes:
    s=b312_host.decode()
    s=one(s,"int b312_probe_pending(void){",MOCK_INSERT+"\nint b312_probe_pending(void){")
    need(s.count("for(int p=0;p<=6;p++)for(int m=1;m<=8;m++)one(p,m);")==1
         and "PASS B312 %u ABI-safe host handoff cases" in s,
         "57-case C harness missing")
    s=one(s,"PASS B312 %u ABI-safe host handoff cases",
          "PASS B313 %u ABI-safe timed host handoff cases")
    return s.encode()
def host(cmd,root,name):
    p=subprocess.run([str(x) for x in cmd],cwd=root,
                     capture_output=True,text=True,timeout=240)
    log="COMMAND: "+" ".join(map(str,cmd))+"\n"+p.stdout+p.stderr+f"\nEXIT: {p.returncode}\n"
    (root/(name+".log")).write_text(log)
    need(p.returncode==0,name+" "+log[-1800:])
    return log
def stage_timer_diag_linker(out:Path)->str:
    """Place all B313-only variables AFTER the original mailbox/stack/link.

    B247's CPU0 and CPU1 writers occupy distinct 64-byte mailbox lines.
    Allocating new globals as COMMON shifts b228_mb from 0x01c1db40 to
    0x01c1db50 and BREAKS this 64-byte alignment. Keep every original
    B307 .bss* and COMMON placement intact; add an explicit NOLOAD
    output slice only AFTER all legacy .bss sections and before _bss_end.
    """
    path=out/"B252_review.ld"
    original=path.read_text()
    need(sha(original.encode())=="1d91e46a99fcc6a9ac82f68b625064efdc310a7851530d3237c075832ac093fb",
         "exact B307 original linker SHA drift")
    anchor="        *(.sbss*)\n        . = ALIGN(4);\n        _bss_end = .;"
    change=("        *(.sbss*)\n"
            "        . = ALIGN(4);\n"
            "        /* B313 only: diagnostic RAM after all B307 shared structs. */\n"
            "        *(.b313_diag)\n"
            "        . = ALIGN(4);\n"
            "        _bss_end = .;")
    need(original.count(anchor)==1 and ".b313_diag" not in original,
         "B307 linker BSS slice anchor drift")
    updated=original.replace(anchor,change,1)
    need(updated.replace(change,anchor,1)==original,
         "B313 linker modified unrelated source")
    path.write_text(updated)
    return sha(updated.encode())


def native_review(out,original,prereq):
    diag_linker_sha=stage_timer_diag_linker(out)
    sys.path.insert(0,str(ROOT/"hardware/ac791n/tools"))
    import build_beta01 as tc
    from beta253_lifecycle_emulator import build_tool
    validator_sha=stage_exact_bass_validator(out)
    sampler_codec_sha=stage_exact_sampler_mode_codec(out)
    # Regenerate both missing B242 source includes in out, preserving their
    # SHA-verified FM812 origin rather than requiring stale build directories.
    dirs=[ROOT/"hardware/ac791n/.deps/sloop-fm1/firmware/hal",
          ROOT/"hardware/ac791n/.deps/sloop-fm1/firmware/src",
          BUILD/"beta43_src",ROOT/"hardware/ac791n/project",out]
    absent=[p for p in dirs if not p.is_dir()]
    if absent:
        details="; ".join(str(p.relative_to(ROOT)) for p in absent)
        note=("; restore pinned SLOOP with "
              "'bash scripts/setup-hardware-beta01-macos.sh' "
              "(requires Docker) if .deps/sloop-fm1 is absent. "
              "The beta43_src folder is generated/ignored by Git; "
              "restore its original inputs if missing. The B242 source-* "
              "folder is NOT needed: B313 now regenerates its SHA-pinned "
              "FM812 validator in its temporary directory. "
              "DO NOT substitute unpinned SDK headers.")
        raise ValueError("STOP B313 MISSING NATIVE INCLUDE DIRS: "+details+note)
    includes=["-I"+str(p.relative_to(ROOT)) for p in dirs]
    flags=["-std=c11","-Os","-ffunction-sections","-fno-builtin",
           "-Wall","-Wno-unused-function"]
    build_tool(tc,out,"cc",*flags,*includes,"-DB250_REVIEW_PARALLEL",
               "-DB275_REVIEW_DRUM","-c",out/"main_b300.c","-o",out/"main.o")
    build_tool(tc,out,"cc",*flags,*includes,"-DB275_REVIEW_DRUM",
               "-c",out/"b251_transport.c","-o",out/"transport.o")
    objects=[out/n for n in ("crt0.o","main.o","bboy_msfa_core.o",
             "b237_state.o","entry.o","hold.o","transport.o","remote.o","guard.o")]
    elf=out/"B313_TIMER_PROBE_NATIVE_REVIEW_ONLY.elf"
    build_tool(tc,out,"pi32v2/bin/ld","--gc-sections",
               "-u","b251_start_review","-T",out/"B252_review.ld",
               *objects,"-o",elf)
    sytext=tc.tc("common/bin/objdump","-t",elf)
    dis=tc.tc("common/bin/objdump","-d","-j",".text",elf)
    rdis=tc.tc("common/bin/objdump","-d","-j",".ram_text",elf)
    (out/"symbols.txt").write_text(sytext)
    (out/"text_disassembly.txt").write_text(dis)
    (out/"ram_disassembly.txt").write_text(rdis)
    (out/"sections.txt").write_text(tc.tc("common/bin/objdump","-h",elf))
    sy=b307.prior.symbols(sytext)
    base=b307.section_image(elf.read_bytes(),sy)
    free=b307.RAM_TOP-b307.prior.sym(sy,"_bss_end")
    need(free>=b307.RESERVE,"SRAM reserve regressed")
    need(b307.prior.sym(sy,"b228_stack_top")-b307.prior.sym(sy,"b228_stack")==3072
         and b307.prior.sym(sy,"b251_batch")==b307.prior.sym(sy,"b228_stack_top"),
         "CPU1 original stack/batch geometry")
    mailbox=b307.prior.sym(sy,"b228_mb")
    stack=b307.prior.sym(sy,"b228_stack")
    batch=b307.prior.sym(sy,"b251_batch")
    link_addr=b307.prior.sym(sy,"link")
    need(mailbox==0x01c1db40 and mailbox%64==0 and
         stack==mailbox+128 and stack==0x01c1dbc0 and
         batch==stack+3072 and batch==0x01c1e7c0 and
         link_addr==0x01c1e8f8,
         "original B307 64-byte mailbox / 128-byte lines / stack / link layout drift")
    need(b307.prior.sym(sy,"_bss_end")==0x01c1e920
         and free==5856,
         "B313 diagnostics must add exactly 20 post-link BSS bytes")
    for name in ("b313_peak_voice_ticks","b313_last_voice_ticks",
                 "b313_voice_count","b313_probe_count","b313_start_tick"):
        addr=b307.prior.sym(sy,name)
        need(addr>=link_addr+20 and addr+4<=b307.prior.sym(sy,"_bss_end")
             and addr%4==0,
             "B313 observer variable allocated before CPU1 mailbox/link: "+name)
    for name in ("b312_probe_pending","b313_voice_begin","b313_voice_end",
                 "b313_peak_voice_ticks","b313_last_voice_ticks",
                 "b313_voice_count","b313_probe_count"):
        need(b307.prior.sym(sy,name)!=0,"missing linked timer/probe "+name)
    size=re.findall(r"^.*\s+\.bss\s+([0-9a-fA-F]{8})\s+link\s*$",sytext,re.M)
    need(len(size)==1 and int(size[0],16)==20,"b250_link must remain exactly 20 bytes")
    need("b251_compute" in dis and "b275_worker" in dis and
         "b312_probe_pending" in dis and "b313_voice_end" in dis,
         "native CPU0/CPU1 timer flow not linked")
    hooks=b307.hook_sites(base,sy,dis)
    (out/"B313_NATIVE_PARENT_REVIEW_ONLY.bin").write_bytes(base)
    # Source-pinned B307 overlay aliases; only relocate symbols moved by
    # recompiling transport/main. Other fixed stock/app symbols stay pinned.
    alias_text=original.read("auto_overlay.ld").decode()
    aliases={name:int(addr,16) for name,addr in re.findall(
        r"^([A-Za-z_]\w*) = (0x[0-9a-fA-F]+);$",alias_text,re.M)}
    need(len(aliases)>=30,"B307 accepted overlay alias map missing")
    missing_aliases=[k for k in aliases if len(sy.get(k,[]))!=1]
    need(not missing_aliases,
         "native rebuild lost/duplicated overlay aliases: "+
         ",".join(missing_aliases))
    for k in aliases:aliases[k]=b307.prior.sym(sy,k)
    # Auto/filter overlays are recompiled and rebased to the new parent.
    start=APP+len(base)
    b307.prior.write_ld(out/"auto_overlay.ld",aliases,start,"b265_prepare")
    aflags=["-std=c11","-Os","-ffunction-sections","-fdata-sections",
            "-fno-builtin","-Wall","-Werror"]
    b307.prior.native_tool(tc,out,"cc",*aflags,"-I",out,
             "-c",out/"b265_live.c","-o",out/"auto_overlay.o")
    b307.prior.native_tool(tc,out,"cc",*aflags,"-ffreestanding","-I",out,
             "-c",out/"runtime.c","-o",out/"runtime.o")
    roots=[v for n in b307.prior.AUTO_ROOTS for v in ("-u",n)]
    aelf=out/"B313_AUTO_REVIEW_ONLY.elf"
    b307.prior.native_tool(tc,out,"pi32v2/bin/ld","--gc-sections",
             *roots,"-T",out/"auto_overlay.ld",
             out/"auto_overlay.o",out/"runtime.o","-o",aelf)
    ase=b307.prior.elf_sections(aelf.read_bytes())
    need(ase[".text"][0]==start and 0<len(ase[".text"][1])<16384
         and all(not ase.get(x,(0,b""))[1] for x in
                 (".data",".bss",".sdata",".sbss",".ram_text",".forbidden")),
         "auto overlay moved/added RAM")
    asy=b307.prior.symbols(b307.prior.native_tool(
          tc,out,"common/bin/objdump","-t",aelf))
    start_filter=start+len(ase[".text"][1])
    b307.prior.write_ld(out/"fast_overlay.ld",
             {"b237_run":b307.prior.sym(sy,"b237_run")},
             start_filter,"b271_filter")
    b307.prior.native_tool(tc,out,"cc",*aflags,"-I",out,
             "-c",out/"b271_fast.c","-o",out/"fast_overlay.o")
    felf=out/"B313_FILTER_REVIEW_ONLY.elf"
    b307.prior.native_tool(tc,out,"pi32v2/bin/ld","--gc-sections",
             "-u","b271_filter","-T",out/"fast_overlay.ld",
             out/"fast_overlay.o","-o",felf)
    fs=b307.prior.elf_sections(felf.read_bytes())
    need(fs[".text"][0]==start_filter and 0<len(fs[".text"][1])<=8192
         and all(not fs.get(x,(0,b""))[1] for x in
                  (".data",".bss",".sdata",".sbss",".ram_text",".forbidden")),
         "filter overlay moved/added RAM")
    fsy=b307.prior.symbols(b307.prior.native_tool(
          tc,out,"common/bin/objdump","-t",felf))
    final=bytearray(base)
    for h in hooks:
        at=int(h["address"],16)
        dest=b307.prior.sym(fsy if h["replacement"]=="b271_filter" else asy,
                            h["replacement"])
        offset=at-APP
        need(final[offset:offset+4].hex()==h["before"],
             "native hook before-state drift "+h["address"])
        data=b307.prior.op_call(at,dest)
        final[offset:offset+4]=data
        h["destination"]=hex(dest);h["after"]=data.hex()
    final.extend(ase[".text"][1]);final.extend(fs[".text"][1])
    need(len(final)<0x40000 and BANK-FLASH_APP-len(final)>=4096,
         "protected ROM sound bank margin insufficient")
    app=out/"B313_TIMER_PROBE_REBASED_APP_REVIEW_ONLY_DO_NOT_FLASH.bin"
    app.write_bytes(final)
    boot=re.findall(
        r"^\s*([0-9a-f]+):[^\n]*\bcall\b[^\n]*<normal_loop\s*:",dis,re.M)
    need(len(boot)==1 and final[int(boot[0],16)-APP:int(boot[0],16)-APP+4]==
         b307.prior.op_call(int(boot[0],16),
                            b307.prior.sym(sy,"normal_loop")),
         "emulator boot hook not unique/unaltered")
    return {"native_compiled":True,
            "diag_only_post_B307_bss_linker_sha256":diag_linker_sha,
            "cpu1_mailbox_exact_address":hex(mailbox),
            "cpu1_mailbox_64byte_aligned":True,
            "cpu1_stack_exact_address":hex(stack),
            "transport_link_exact_address":hex(link_addr),
            "diags_only_20_extra_BSS_bytes":True,
            "pinned_fm812_generated_validator_sha256":validator_sha,
            "pinned_b242_sampler_mode_codec_sha256":sampler_codec_sha,
            "native_elf_sha256":sha(elf.read_bytes()),
            "candidate_native_app_sha256":sha(app.read_bytes()),
            "native_static_free_ram_bytes":free,
            "original_20_byte_transport_link":True,
            "b313_timer_peak_symbol":hex(b307.prior.sym(sy,"b313_peak_voice_ticks")),
            "b313_timer_count_symbol":hex(b307.prior.sym(sy,"b313_voice_count")),
            "b313_probe_symbol":hex(b307.prior.sym(sy,"b312_probe_pending")),
            "boot_hook":int(boot[0],16),
            "native_parent_bytes":len(base),
            "rebased_app_bytes":len(final),
            "original_nine_calls":hooks,
            "original_filter_overlay_rebased":True,
            "original_auto_overlay_rebased":True}
def emulate(out,accepted,newapp,sy,boot,b308p):
    # B308's original B307 fixture is the accepted physical-layout reference.
    def fixture():
        image,headers,aliases,pcs=b308.candidate_fixture()
        with safezip(b308.locate()) as z:
            old_len=len(z.read("B307_TWO_VOICE_REBASED_APP_REVIEW_ONLY_DO_NOT_FLASH.bin"))
        begin=APP-b308.layout.BASE
        end=begin+max(old_len,len(newapp))
        need(end<=len(image),"B313 app extends beyond emulator flash image")
        image[begin:end]=b"\xff"*(end-begin)
        image[begin:begin+len(newapp)]=newapp
        for n in b308.layout.ALIASES:aliases[n]=b307.prior.sym(sy,n)
        for n in b308.layout.TRACE:pcs[n]=b307.prior.sym(sy,n)
        pcs["b283_note_digest"]=b307.prior.sym(sy,"b283_note_digest")
        pcs["normal_loop"]=b307.prior.sym(sy,"normal_loop")
        aliases["b253_report"]=b308.layout.REPORT
        headers["b250_render.h"]=(out/"b250_render.h").read_bytes()
        return image,headers,aliases,pcs
    with safezip(b308p) as z:
        need(json.loads(z.read("receipt.json"))["emulator_cases_passed"]==18,
             "B308 reference 18-case acceptance missing")
        nested=z.read("B308_B307_TWO_VOICE_NINE_CASE_EMULATOR_REVIEW_ONLY.zip")
    with zipfile.ZipFile(io.BytesIO(nested)) as z:
        need(z.testzip() is None,"B308 matched B307 inner emulator CRC")
        baseline=json.loads(z.read("receipt.json"))
        need(baseline.get("emulator_cases_passed")==9,
             "B308 B307 reference nine-case receipt")
    new,p,_=b308.emulator_pass(fixture,sha(newapp),boot,
         "B313_NINE_CASE_NATIVE_EMULATOR_REVIEW_ONLY.zip","B313_WCET_DISABLED")
    checked=b308.compare(baseline,new)
    shutil.copyfile(p,out/"B313_NINE_CASE_NATIVE_EMULATOR_REVIEW_ONLY.zip")
    (out/"matched_audio_state_hashes.json").write_text(
        json.dumps(checked,indent=2,sort_keys=True)+"\n")
    return {"emulator_cases_passed":9,
            "nine_case_audio_state_bit_parity":True,
            "nine_case_emulator_evidence_sha256":sha(p.read_bytes())}
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ("b307","b308","b312","b288"):
        ap.add_argument("--"+n+"-zip",type=Path)
    ap.add_argument("--native-only",action="store_true",
        help="Stop after native link; still source-only/no hardware approval")
    args=ap.parse_args()
    BUILD.mkdir(parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix="B313_NATIVE_PREFLIGHT_",dir=BUILD))
    result={"status":"STOP B313 incomplete","guards_pass":False,
            "device_access":False,"firmware_generated":False,
            "flash_approved":False,"hardware_timer_calibrated":False,
            "adaptive_second_voice_enabled":False}
    global B307_HEADER
    try:
        paths={k:locate(*v) for k,v in {
            "b307":(b307.OUTPUT if hasattr(b307,"OUTPUT") else b308.NAME,
                   b308.ZIP_SHA,args.b307_zip),
            "b308":(B308,B308_SHA,args.b308_zip),
            "b312":("B312_ABI_SAFE_CPU1_READINESS_SOURCE_REVIEW_ONLY.zip",
                    "da373cacba0d5c692f6b4c2eeaee26e50779c25043babb6160004232865727f9",
                    args.b312_zip),
            "b288":(b300.B288,b300.B288_SHA,args.b288_zip)
        }.items()}
        with safezip(paths["b307"]) as z:
            b308.SOURCE_PATH=paths["b307"]
            b308.validated_new()
            B307_HEADER=z.read("b250_render.h")
            for n in ("main_b300.c","bboy_msfa_core.h","bboy_msfa_core.o",
                      "B252_review.ld","crt0.o","b237_state.o","entry.o",
                      "hold.o","remote.o","guard.o","b251_entry.S",
                      "b237_filter.h","b237_coeff.h","b237_state.c",
                      "b247_protocol.h","b265_live.c","b265_policy.h",
                      "b265_policy_host.c","b259_power.h","runtime.c",
                      "b271_fast.c","b271_fast.h","b271_fast_host.c"):
                (out/n).write_bytes(z.read(n))
            original=paths["b307"]
        with safezip(paths["b312"]) as z:
            receipt=json.loads(z.read("receipt.json"))
            need(receipt["guards_pass"] is True and
                 receipt["candidate_link_ABI_identical_to_B307"] is True and
                 receipt["native_compiled"] is False,
                 "pinned B312 evidence source-only and ABI safe")
            header=z.read("b250_render.h")
            (out/"b312_probe.h").write_bytes(z.read("b312_probe.h"))
            host_c=z.read("b312_host.c")
        with safezip(paths["b288"]) as z:
            r=json.loads(z.read("receipt.json"))
            need(r["guards_pass"] is True and
                 r["native_full_link_elf_sha256"]==b300.B288_ELF_SHA,
                 "B288 authentic native source acceptance")
            with safezip(paths["b307"]) as parent:
                need(z.read("transport.o")==parent.read("transport.o"),
                     "B288 source is NOT the actual B307 native transport object")
            transport=z.read("b251_transport.c")
        render=render_source(header)
        (out/"b250_render.h").write_bytes(render)
        (out/"b251_transport.c").write_bytes(transport_source(transport))
        (out/"b313_host.c").write_bytes(mock_source(host_c))
        cc=shutil.which("cc")
        need(cc is not None,"host compiler unavailable")
        host([cc,"-std=c11","-O2","-Wall","-Wextra","-Werror",
              "-fsanitize=undefined","-fno-sanitize-recover=all",
              "-I",out,out/"b313_host.c","-o",out/"b313_host_bin"],
             out,"host_compile")
        log=host([out/"b313_host_bin"],out,"host_run")
        need("PASS B313 57 ABI-safe timed host handoff cases" in log,
             "57-case handoff host PASS absent")
        (out/"b313_host_bin").unlink()
        with safezip(original) as z:
            accepted=z
            # Native toolchain available only on owner's Mac.
            native=native_review(out,z,paths)
        result.update(native)
        if args.native_only:
            result.update(status="INCOMPLETE B313: native TIMER/ABI review passed; 9-case emulator still required",
                          native_stage_pass=True,guards_pass=False,
                          emulator_cases_passed=0)
        else:
            sy=b307.prior.symbols((out/"symbols.txt").read_text())
            app=(out/"B313_TIMER_PROBE_REBASED_APP_REVIEW_ONLY_DO_NOT_FLASH.bin").read_bytes()
            result.update(emulate(out,z,app,sy,native["boot_hook"],paths["b308"]))
            result.update(status="PASS B313 NATIVE ABI/TIMER SOURCE + 57 HOST + 9 EMULATOR AUDIO/STATE - REVIEW ONLY",
                          guards_pass=True)
        result.update(source_B307_SHA=b308.ZIP_SHA,
                      source_B288_SHA=b300.B288_SHA,
                      source_B308_SHA=B308_SHA,
                      second_voice_WCET_ticks=0,
                      join_reserve_calibrated=False,
                      target_timer_accessed_read_only=True,
                      hardware_timing_proven=False,
                      physical_distortion_resolved=False)
    except (Exception,SystemExit) as e:
        result.update(guards_pass=False,status="STOP B313: "+type(e).__name__+": "+str(e))
        (out/"error_traceback.txt").write_text(traceback.format_exc())
    (out/"receipt.json").write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    (out/"README_REVIEW_ONLY.txt").write_text(
      "B313 ONLY prepares a native development application + two-core emulator.\n"
      "The requested TIMER peak is stored as a volatile CPU0 BSS scalar, but\n"
      "no physical device reading/display interface is implemented here.\n"
      "WCET=0, reserve=0: adaptive second voice cannot be enabled. The native\n"
      "candidate is not a flashable FWSC. No USB/device writes. FM857 stays.\n"
      "Any STOP result is evidence of incomplete pre-hardware acceptance.\n")
    final=out/OUTPUT
    with zipfile.ZipFile(final,"w",zipfile.ZIP_DEFLATED) as z:
        for p in sorted(out.iterdir()):
            if (p.is_file() and p!=final and p.suffix in
                (".json",".txt",".log",".h",".c",".S",".ld",".elf",".bin",".zip")):
                z.write(p,p.name)
    with zipfile.ZipFile(final) as z:need(z.testzip() is None,"final ZIP CRC")
    print(result["status"])
    print("UPLOAD:",final)
    print("NO FWSC / NO FLASH / FM857 INSTALLED")
    return 0 if result.get("guards_pass") else 1
if __name__=="__main__":raise SystemExit(main())
