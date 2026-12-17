#!/usr/bin/env python3
"""B278: exact FM855 firmware image + 4-case dual-core drum emulator gate. NO FLASH.

Uses the existing pinned B253 emulator-only overlay source and official FM1 emulator.
Runs 4 and 16 active drums in serial and parallel, checking audio and drum state.
Emulator scheduling is not a calibrated hardware speed measurement.
"""
import contextlib, hashlib, io, json, os, re, struct, subprocess, sys, tempfile, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BUILD=ROOT/'hardware/ac791n/build'
DATA=ROOT/'scripts/b278'
sys.path.insert(0,str(DATA));import b278_stageaz as fw

FWNAME='B277_FM855_DUAL_CORE_DRUM_PACKAGE_REVIEW_ONLY.zip'
FW_SHA='050dced5905c327f8aa326f94625c7f2c7a3103509dd64ccfbc57dda07bb1256'
BASE_NAME='B275_DETACHED_DRUM_NATIVE_REVIEW_ONLY.zip'
BASE_SHA='b48f50da8046d032b73fd5907c255bb565ab293a6e670c57591e2a4f0aa31cf6'
FM855_SHA='1967d6ceeeb04f4a0b861ee5404e76d9ff70291d60ff0d330a875422ebba800e'
APP_SHA='8d2d792d4d3e605994a6e1ab7e0473e38da1f1b6b414dc70c3400f6e9fd95d69'
PARENT_ELF_SHA='badce59c89261a1ec44de4e580cd9beb5c76f2660e642ce75bfffe5a1020e164'
B253_SHA='5df0e6c6481a620fbb96dcb817bfcd3a09b57e720ee6d061e6f22388ad93d840'
B253_RT_SHA='b62eb0723bc10de518c2ff55fc5a5a7f992efd9b623bcef5f8184412a486a3f5'
BASE=0x02000000;APP=BASE+0x120;OVERLAY=0x02040000;HOOK=0x0201d058
REPORT=0x01c1f2a0
STEP_BUDGET=1200000000;CASE_TIMEOUT_SECONDS=1800
FIELDS=('magic','phase','mode','started','active','audio_hash','voice_hash','prepark','seq','ack','joins','join_status','nonzero','retired','held','canary','boot_audio','stop_audio','link_disabled','drum_voice_hash','drum_gain_hash','drum_voices')
ALIASES=('bb_msfa_voice_init','bb_msfa_voice_active','bb690_note_on','bb_voice','bb47_extra_voice','bb55_voice3','bb55_voice4','bb58_voice5','bb58_voice6','bb65_voice','bb55_key','bb_master_q12','bb_abuf','bb_audio_started','b228_mb','b228_stack','bb_fm_render','bb_audio_stop','b251_start_review','b250_get_link','b251_begin_half','b250_audio_fault','BB_SAMPLE_DATA','BB_SAMPLE_LENGTH','bb_sample_voice','bb52_pad_velocity','bb52_pad_pending_velocity','bb164_velocity_full_q15','bb631_pad_gain_q8','bb53_level','bb53_mute')
TRACE=('fm1_cstart','b228_hold','bb_audio_stop','b251_start_review','b228_entry','b251_idle','b251_compute','b275_worker','b275_snapshot','bb_fm_render','b251_quiet','b250_audio_fault')
# Emulator logs at most 64 breakpoint events globally. Never trace boot-time
# b228_hold/b251_quiet (they recur before this harness runs), nor the
# indefinitely looping b253_done; they exhausted the original event budget.
TRACE_ONLY=('b253_run','bb_fm_render','b251_compute','b275_worker','b275_snapshot','b250_audio_fault')
assert len(TRACE_ONLY)==len(set(TRACE_ONLY)) and len(TRACE_ONLY)<=8

def sha(b):return hashlib.sha256(b).hexdigest()
def need(ok,msg):
 if not ok: raise ValueError('STOP B278: '+msg)
def sy(s,n):
 r=re.findall(r'^([0-9a-f]{8})\s+.*\s'+re.escape(n)+r'$',s,re.M)
 need(len(r)==1,'missing/ambiguous symbol '+n)
 return int(r[0],16)
def call(pc,target):
 d=target-pc-4;need(d%2==0 and -0x400000<=d<0x400000,'call range');v=(d//2)&0x3fffff
 return bytes((0x80|(v>>16),0xea,v&255,(v>>8)&255))
def sections(raw):
 need(raw.startswith(b'\x7fELF\x01\x01'),'ELF32 little-endian')
 off=struct.unpack_from('<I',raw,32)[0];esz,cnt,sh=struct.unpack_from('<HHH',raw,46)
 need(esz==40 and cnt>sh>0 and off+esz*cnt<=len(raw),'ELF section geometry')
 a=[struct.unpack_from('<10I',raw,off+i*esz) for i in range(cnt)]
 st=a[sh];s=raw[st[4]:st[4]+st[5]]
 return {s[r[0]:].split(b'\0',1)[0].decode():raw[r[4]:r[4]+r[5]] for r in a if r[1]!=8}

def fixture():
 zipped=DATA/FWNAME;native=DATA/BASE_NAME
 need(zipped.is_file() and sha(zipped.read_bytes())==FW_SHA,'pinned B277 package missing')
 need(native.is_file() and sha(native.read_bytes())==BASE_SHA,'pinned B275 native ZIP missing')
 with zipfile.ZipFile(zipped) as z:
  need(z.testzip() is None,'FM855 archive CRC')
  receipt=json.loads(z.read('receipt.json'))
  need(receipt['candidate_sha256']==FM855_SHA and receipt['flash_approved'] is False and receipt['protected_flash_preserved'],'B277 receipt gate')
  file=z.read('FM855_B277_DUAL_CORE_DRUM_REVIEW_ONLY_DO_NOT_FLASH.fwsc')
  need(sha(file)==FM855_SHA,'FM855 candidate pin')
  logical,rows=fw.parse(file,'FM-1_855');flash=fw.decrypt_flash(rows[0]['raw'])
  app=flash[0x4120:0x4120+203620]
  need(sha(app)==APP_SHA and app.count(b'FM-1_855')==2,'FM855 app pin and identity')
 with zipfile.ZipFile(native) as z:
  need(z.testzip() is None,'B275 ZIP CRC')
  elf=z.read('B275_FULL_NATIVE_REVIEW_ONLY.elf')
  need(sha(elf)==PARENT_ELF_SHA,'B275 linked native ELF pin')
  sym=z.read('symbols.txt').decode()
  headers={n:z.read(n) for n in ('b250_render.h','b247_protocol.h','bboy_msfa_core.h')}
 need(REPORT%4==0 and REPORT>=sy(sym,'_bss_end') and REPORT+128<=0x1c20000-3072,'test report SRAM must exceed B275 BSS yet preserve 3KiB')
 need(sy(sym,'normal_loop')==0x020176bc,'normal_loop pin')
 image=bytearray(b'\xff'*(OVERLAY-BASE));image[APP-BASE:APP-BASE+len(app)]=app
 need(bytes(image[HOOK-BASE:HOOK-BASE+4])==call(HOOK,sy(sym,'normal_loop'))==bytes.fromhex('bfea30d3'),'original boot normal_loop hook pin')
 aliases={n:sy(sym,n) for n in ALIASES};aliases['b253_report']=REPORT
 pcs={n:sy(sym,n) for n in TRACE}
 need(pcs['b275_worker']==0x02000772 and pcs['b251_compute']==0x0201e6ca,'real detached worker symbols')
 return image,headers,aliases,pcs

def enhanced_source():
 src=(ROOT/'hardware/ac791n/project/b253_lifecycle.c').read_bytes()
 need(sha(src)==B253_SHA,'exact original B253 emulator-only source required')
 s=src.decode()
 declaration='''
/* B278 emulator-only activated drum fixture, with exact B275 voice ABI. */
typedef struct {uint32_t phase_q16,step_q16,pending_step_q16,retrigger_rem;uint8_t active,pending;} b278_drum_voice;
_Static_assert(sizeof(b278_drum_voice)==20u,"drum voice ABI");
extern b278_drum_voice bb_sample_voice[16];
extern const uint8_t *BB_SAMPLE_DATA[16];
extern uint32_t BB_SAMPLE_LENGTH[16],bb164_velocity_full_q15[16];
extern uint8_t bb52_pad_velocity[16],bb52_pad_pending_velocity[16];
extern uint16_t bb631_pad_gain_q8[16];
extern uint8_t bb53_level[5],bb53_mute[5];
static const uint8_t b278_samples[320]={0x00,0x18,0x40,0x66,0x8a,0x11,0x55,0x7f};
static void b278_set_drums(unsigned n){
  for(unsigned i=0;i<16;i++){
    bb_sample_voice[i]=(b278_drum_voice){0};
    bb_sample_voice[i].active=(uint8_t)(i<n);
    bb_sample_voice[i].phase_q16=(i%3u)*65536u;
    bb_sample_voice[i].step_q16=65536u;
    bb_sample_voice[i].pending_step_q16=65536u;
    BB_SAMPLE_DATA[i]=b278_samples;
    BB_SAMPLE_LENGTH[i]=320u;
    bb164_velocity_full_q15[i]=32767u;
    bb52_pad_velocity[i]=127u;
    bb52_pad_pending_velocity[i]=127u;
    bb631_pad_gain_q8[i]=256u;
  }
  bb53_level[4]=100u;bb53_mute[4]=0u;
  Q[21]=n;
}
'''
 anchor='#define Q b253_report'
 need(s.count(anchor)==1,'headers anchor')
 s=s.replace(anchor,anchor+'\n'+declaration)
 anchor='    b250_link original;'
 need(s.count(anchor)==1,'test setup anchor')
 s=s.replace(anchor,'    b278_set_drums((b253_case==5u || b253_case==6u)?16u:4u);\n'+anchor)
 anchor='    if(b253_case){'
 need(s.count(anchor)==1,'dual-core selection anchor')
 s=s.replace(anchor,'    if(b253_case && b253_case!=5u){')
 anchor='    Q[6]=state;'
 need(s.count(anchor)==1,'state digest anchor')
 s=s.replace(anchor,anchor+'\n    Q[19]=b250_hash(2166136261u,bb_sample_voice,sizeof bb_sample_voice);\n    Q[20]=b250_hash(2166136261u,bb164_velocity_full_q15,sizeof(uint32_t)*16u);')
 # B253 checks CPU1's initialised stack canary in any nonzero mode.
 # B278 uses case 5 for serial_16: it must not start CPU1, so b251_start_review
 # never paints b228_stack with MARK. The original canary check would
 # incorrectly fail this deliberately serial case. Keep the canary check
 # in both parallel cases (1 and 6); only case 5 skips it.
 old_canary='if(b253_case)for(unsigned i=0;i<64;i++)if(b228_stack[i]!=0x43314d4bu)Q[15]=0;'
 new_canary='if(b253_case && b253_case!=5u)for(unsigned i=0;i<64;i++)if(b228_stack[i]!=0x43314d4bu)Q[15]=0;'
 need(s.count(old_canary)==1,'B253 canary check source anchor')
 s=s.replace(old_canary,new_canary)
 return s.encode()

def parse(log,pcs,mode):
 words={}
 for a,body in re.findall(r'^\s*(0x[0-9a-fA-F]+): ((?:[0-9a-fA-F]{8} ?)+)$',log,re.M):
  for i,w in enumerate(body.split()): words[int(a,16)+4*i]=int(w,16)
 q={n:words.get(REPORT+4*i) for i,n in enumerate(FIELDS)}
 hits=[(int(c),int(a,16)) for c,a in re.findall(r'^break c(\d+) pc=(0x[0-9a-fA-F]+)',log,re.M)]
 seen={n:[c for c,a in hits if a==v] for n,v in pcs.items()}
 def hit(n,c):return c in seen.get(n,[])
 mode_parallel=mode in (1,6)
 base=q['magic']==0xb253d00d and q['phase']==5 and q['mode']==mode and q['active']==7 and q['stop_audio']==0 and q['link_disabled']==1 and q['canary']==1 and q['held']==1 and (q['nonzero'] or 0)>0 and q['drum_voices']==(16 if mode>=5 else 4) and hit('bb_fm_render',0) and not hit('b250_audio_fault',0)
 ok=bool(base and (q['started']==1 and q['joins']==4 and q['seq']==q['ack']==4 and q['retired']==1 and len(seen['b275_worker'])==4 and all(c==1 for c in seen['b275_worker']) if mode_parallel else q['started']==0 and q['joins']==0 and len(seen['b275_worker'])==0))
 em=re.search(r'^time (\d+) ms, (\d+) interrupts, (\d+) audio halves',log,re.M)
 return dict(case_pass=ok,mode=mode,words=q,breakpoint_hits=seen,emulated_ms=int(em[1]) if em else None)

def tool_call(tc,work,tool,*args):
 logs=io.StringIO()
 try:
  with contextlib.redirect_stdout(logs),contextlib.redirect_stderr(logs):return tc.tc(tool,*args)
 finally:
  with (work/'native_build.log').open('a') as f:f.write(tool+' '+ ' '.join(map(str,args))+'\n'+logs.getvalue()+'\n')
  if logs.getvalue():print(logs.getvalue(),end='',flush=True)

def main():
 import argparse
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--prepare-only',action='store_true')
 args=parser.parse_args();BUILD.mkdir(parents=True,exist_ok=True)
 out=Path(tempfile.mkdtemp(prefix='B278_FM855_EMU_',dir=BUILD))
 result={'status':'START','guards_pass':False,'flash_approved':False,'device_access':False,'fwsc_generated':False,
         'hardware_timing_proven':False,'emulator_calibrated_against_hardware':False,'cases':[],
         'candidate_fm855_sha256':FM855_SHA}
 try:
  image,headers,aliases,pcs=fixture()
  source=enhanced_source();result['overlay_source_sha256']=sha(source)
  result['fixture_pins_pass']=True
  result['drum_scenario_counts']=[4,16]
  if args.prepare_only:result['status']='PREPARE ONLY PASS; EMULATOR NOT RUN'
  else:
   from beta245_emulator_review import emulator,clean_env
   sys.path.insert(0,str(ROOT/'hardware/ac791n/tools'));import build_beta01 as tc
   with tempfile.TemporaryDirectory(prefix='b278-emulator-',dir=BUILD) as t:
    d=Path(t)
    for n,v in headers.items():(d/n).write_bytes(v)
    src=d/'b278_core_drum.c';src.write_bytes(source)
    rt=ROOT/'scripts/b253_overlay_runtime.c'
    need(sha(rt.read_bytes())==B253_RT_SHA,'overlay runtime pin')
    dst=d/'runtime.c';dst.write_bytes(rt.read_bytes())
    ld=d/'overlay.ld';ld.write_text('\n'.join(f'{n} = 0x{v:08x};' for n,v in aliases.items())+'\n'+'''ENTRY(b253_run)
SECTIONS {
 .text 0x02040000 : { KEEP(*(.text.b253_run)) *(.text*) *(.rodata*) . = ALIGN(4); }
 .forbidden : { *(.data*) *(.sdata*) *(.bss*) *(.sbss*) *(COMMON) }
 /DISCARD/ : { *(.comment) *(.note*) }
}
ASSERT(SIZEOF(.forbidden) == 0, "overlay must not allocate static RAM")
''')
    (out/'overlay.ld').write_bytes(ld.read_bytes())
    obj=d/'b278.o';runtime=d/'runtime.o';elf=d/'b278.elf'
    flags=['-std=c11','-Os','-ffunction-sections','-fdata-sections','-fno-builtin','-Wall']
    tool_call(tc,out,'cc',*flags,'-I'+str(d.relative_to(ROOT)),'-c',src,'-o',obj)
    tool_call(tc,out,'cc',*flags,'-ffreestanding','-c',dst,'-o',runtime)
    tool_call(tc,out,'pi32v2/bin/ld','--gc-sections','-u','b253_run','-T',ld,obj,runtime,'-o',elf)
    symtext=tc.tc('common/bin/objdump','-t',elf)
    (out/'overlay_symbols.txt').write_text(symtext)
    (out/'overlay_disassembly.txt').write_text(tc.tc('common/bin/objdump','-d','-j','.text',elf))
    for n in ('b253_run','b253_done'):pcs[n]=sy(symtext,n)
    need(pcs['b253_run']==OVERLAY,'entry placement')
    code=sections(elf.read_bytes())['.text'];need(0<len(code)<=16384,'overlay code bounds')
    case_at=sy(symtext,'b253_case')-OVERLAY
    need(0<=case_at<=len(code)-4 and case_at%4==0 and code[case_at:case_at+4]==b'\0'*4,'case variable in overlay')
    image[HOOK-BASE:HOOK-BASE+4]=call(HOOK,pcs['b253_run'])
    # Fail closed on stale or colliding trace PCs rather than silently pass
    # an emulator session that cannot prove the worker ran on CPU1.
    chosen={n:pcs[n] for n in TRACE_ONLY}
    need(all(0x02000000<=v<0x02100000 for v in chosen.values()),'trace PC out of range')
    need(len(set(chosen.values()))==len(chosen),'trace PC collision')
    result['breakpoints_requested']=dict((n,hex(v)) for n,v in chosen.items())
    result['breakpoint_budget']=64
    binary,result['emulator']=emulator(d,BUILD/'b245_emulator_cache')
    for mode,name in ((0,'serial_4'),(1,'parallel_4'),(5,'serial_16'),(6,'parallel_16')):
     work=d/name;work.mkdir();(work/'work').mkdir()
     code_case=bytearray(code);struct.pack_into('<I',code_case,case_at,mode)
     emulated_image=bytes(image)+code_case
     fp=work/'emulator-only.xip';fp.write_bytes(emulated_image)
     env=clean_env();env['FM1_BREAK_PCS']=','.join(hex(pcs[n]) for n in TRACE_ONLY);env['FM1_DUAL_TRACE']='1'
     cmd=[str(binary),'--bin',str(fp),'--entry',hex(APP),'--steps',str(STEP_BUDGET),'--dump',hex(REPORT),'32']
     print('EMULATOR',name,flush=True);log=out/(name+'.log')
     with log.open('wb') as f:
      try:rc=subprocess.run(cmd,cwd=work,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=CASE_TIMEOUT_SECONDS).returncode
      except subprocess.TimeoutExpired:rc='timeout'
     entry=parse(log.read_text(errors='replace'),pcs,mode)
     event_count=len(re.findall(r'^break c\d+ pc=',log.read_text(errors='replace'),re.M))
     entry.update(name=name,returncode=rc,log_sha256=sha(log.read_bytes()),
                  breakpoint_events=event_count,trace_budget_exhausted=(event_count>=64))
     result['cases'].append(entry);fp.unlink()
     need(rc==0 and not entry['trace_budget_exhausted'] and entry['case_pass'],'emulator failed '+name+'; inspect log and breakpoint budget')
     if mode in (1,6):
      other=result['cases'][-2]['words'];now=entry['words']
      for field in ('audio_hash','voice_hash','drum_voice_hash','drum_gain_hash','nonzero'):
       need(now[field]==other[field],'serial/parallel '+name+' '+field+' differs')
    result['guards_pass']=True
    result['status']='EMULATOR 4/4 EXACT AUDIO/STATE AND CPU1 DRUM JOB PASS - REVIEW ONLY'
 except SystemExit as e:
  result['status']='STOP: native tool exited: '+str(e)
 except Exception as e:
  import traceback
  result['status']='STOP: '+type(e).__name__+': '+str(e)
  (out/'python_exception.log').write_text(traceback.format_exc())
 (out/'receipt.json').write_text(json.dumps(result,indent=2)+'\n')
 bundle=out/'B278_FM855_CORE_DRUM_EMULATOR_EVIDENCE.zip'
 with zipfile.ZipFile(bundle,'w',zipfile.ZIP_DEFLATED) as z:
  for f in sorted(out.iterdir()):
   if f.is_file() and f.suffix in ('.log','.json','.txt','.ld'):z.write(f,f.name)
 print('UPLOAD:',bundle,'\n'+result['status'],'\nNOT FLASHABLE; NO FIRMWARE GENERATED')
 return int(result['status'].startswith('STOP:'))
if __name__=='__main__':raise SystemExit(main())
