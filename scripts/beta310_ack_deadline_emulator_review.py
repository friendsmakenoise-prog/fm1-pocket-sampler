#!/usr/bin/env python3
"""B310: trace CPU1's ACK-store instruction versus CPU0's guarded join.

Two exact B301/B307 native applications; same B286 9-case two-core emulator,
with no changes to firmware source, runtime DSP, mailbox, or deadline guards.
The ACK breakpoint fires BEFORE executing the store: a breakpoint is neither
proof of SRAM visibility nor calibrated hardware TIMER timing. Review only.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import shutil
import sys
import tempfile
import traceback
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import beta309_join_timing_emulator_review as previous
import beta308_two_voice_emulator_compare as baseline
import beta306_cpu_overlap_source_matrix_review as model

BUILD=ROOT/'hardware/ac791n/build'
OUTPUT='B310_CPU1_ACK_CPU0_GUARDED_JOIN_EMULATOR_REVIEW_ONLY.zip'
# Six original B286 functional and fault trace markers are indispensable.
# Keep eight total: the CPU0 join entry and the CPU1 ACK-store instruction.
TRACE=('bb_fm_render','b251_compute','b275_worker','b275_snapshot',
       'b283_note_digest','b250_audio_fault','b309_join','b310_ack_store')
CASES=previous.CASES
EVENT=previous.EVENT
RESULTS={}

def sha(data:bytes)->str:
    return hashlib.sha256(data).hexdigest()

def need(condition:bool,reason:str):
    if not condition:
        raise ValueError('STOP B310: '+reason)

def block(disassembly:str,name:str)->str:
    m=re.search(r'^'+re.escape(name)+r':\s*$([\s\S]*?)(?=^\S[^\n]*:\s*$|\Z)',
                disassembly,re.M)
    need(m is not None,'missing native disassembly block '+name)
    return m.group(1)

def instruction_lines(body:str):
    return [(int(m.group(1),16),m.group(2).strip())
            for m in re.finditer(
                r'^\s*([0-9a-f]+):\s+(?:[0-9a-f]{2}\s+)+(.+)$',
                body,re.M)]

def ack_store_pc(disassembly:str,entry:int,size:int=256)->int:
    """Find CPU1 ACK publication by exact linked PC, not an objdump label.

    The JieLi objdump can omit a local symbol heading in .ram_text even when
    b251_idle has a valid ELF symbol and its instructions are disassembled.
    Pin the SRAM function's address and size from the actual linked ELF and
    select instructions inside that range; never guess by nearby functions.
    """
    need(0<size<=512,'invalid native b251_idle function extent')
    instructions=[(pc,asm) for pc,asm in instruction_lines(disassembly)
                  if entry<=pc<entry+size]
    need(len(instructions)>20 and instructions[0][0]==entry,
         'missing native b251_idle instructions at linked SRAM PC '+
         hex(entry)+'; inspect B310 saved RAM disassembly')
    # Source order: result (+76), inverse (+80), completed (+96),
    # barrier, ACK (+72), barrier. Only one ACK publisher is allowed.
    stores={}
    for offset in (76,80,96,72):
        found=[(i,pc) for i,(pc,asm) in enumerate(instructions)
               if re.search(r'\[r\d+\+'+str(offset)+r'\]\s*=\s*r\d+\b',
                            asm)]
        need(len(found)==1,'missing or duplicate CPU1 mailbox store +'+str(offset))
        stores[offset]=found[0]
    need(stores[76][0]<stores[80][0]<stores[96][0]<stores[72][0],
         'CPU1 result/completed/ACK publication order changed')
    index,pc=stores[72]
    need(any('csync' in a for _,a in instructions[index+1:index+4]),
         'ACK store not followed immediately by memory fence')
    return pc


def native_function_size(symbol_table:str,section:str,symbol:str)->int:
    """Get a single exact ELF symbol extent; never infer function boundaries."""
    escaped=re.escape(symbol)
    found=re.findall(
        r'^\s*[0-9a-fA-F]{8}\s+\S+\s+F\s+'+re.escape(section)+
        r'\s+([0-9a-fA-F]{8})\s+'+escaped+r'\s*$',
        symbol_table,re.M)
    need(len(found)==1,'missing or ambiguous native symbol extent '+symbol)
    size=int(found[0],16)
    need(0<size<=512,'invalid native symbol size '+symbol)
    return size

def guard_audit(disassembly:str,entry:int,join_pc:int):
    """Confirm the native timer tests precede the first CPU0 ACK load."""
    instructions=instruction_lines(block(disassembly,'join'))
    need(instructions and instructions[0][0]==join_pc,
         'CPU0 join native instruction anchor mismatch')
    asm=[a for _,a in instructions]
    worker=[i for i,a in enumerate(asm) if re.search(r'>\s*374\b',a)]
    half=[i for i,a in enumerate(asm) if re.search(r'>\s*1874\b',a)]
    ack=[i for i,a in enumerate(asm) if re.search(r'\br\d+\s*=\s*\[r\d+\+72\]',a)]
    need(len(worker)>=1 and len(half)>=1 and len(ack)>=1,
         '24k/120k native timer threshold or ACK load missing')
    need(min(worker)<min(half)<min(ack),
         'CPU0 native deadline tests no longer precede first ACK read')
    need('67588' in disassembly,
         'native 0x10804 TIMER source not present in disassembly')
    return {'worker_guard_instruction':hex(instructions[min(worker)][0]),
            'half_guard_instruction':hex(instructions[min(half)][0]),
            'first_ack_load_instruction':hex(instructions[min(ack)][0]),
            'worker_limit_original_ticks':24000,
            'half_limit_original_ticks':120000}

def read_native(candidate:bool,out:Path):
    if candidate:
        path=baseline.locate()
        bname='B307'
    else:
        path=baseline.reference.locate()
        bname='B301'
    with zipfile.ZipFile(path) as archive:
        need(archive.testzip() is None,'native ZIP integrity '+bname)
        elf=archive.read('B301_FAST32_FILTER_CALL_NATIVE_REVIEW_ONLY.elf')
        native_dis=archive.read('text_disassembly.txt').decode()
        symbol_text=archive.read('symbols.txt').decode()
        symbols=baseline.native.symbols(symbol_text)
        idle_size=native_function_size(symbol_text,'.ram_text','b251_idle')
    # The ACK writer is SRAM-resident (.ram_text), not in the original
    # .text-only disassembly. Disassemble the exact ELF using the Mac toolchain.
    sys.path.insert(0,str(ROOT/'hardware/ac791n/tools'))
    import build_beta01 as tc
    with tempfile.TemporaryDirectory(prefix='b310-ram-',dir=BUILD) as td:
        elf_file=Path(td)/(bname+'.elf')
        elf_file.write_bytes(elf)
        ram_dis=tc.tc('common/bin/objdump','-D','-j','.ram_text',elf_file)
    (out/(bname+'_ram_disassembly.txt')).write_text(ram_dis)
    begin=baseline.native.sym(symbols,'b251_idle')
    join=baseline.native.sym(symbols,'join')
    ack=ack_store_pc(ram_dis,begin,idle_size)
    guard=guard_audit(native_dis,join,join)
    need(ack!=join,'ACK/CPU0 join alias')
    return {'b310_ack_store':ack,'b309_join':join},guard

def ref_fixture():
    image,headers,aliases,pcs=baseline.reference.native_fixture()
    pcs.update(RESULTS['ref_pc'])
    return image,headers,aliases,pcs

def candidate_fixture():
    image,headers,aliases,pcs=baseline.candidate_fixture()
    pcs.update(RESULTS['new_pc'])
    return image,headers,aliases,pcs

def parse_timeline(log:str,pcs:dict,case:str):
    events=[(int(c),int(p,16),int(step)) for c,p,step in EVENT.findall(log)]
    need(events and len(events)<64,'trace missing or 64-event budget exhausted '+case)
    need(all(events[i][2]<=events[i+1][2] for i in range(len(events)-1)),
         'event step counter regression '+case)
    marks={'b275_snapshot':(0,pcs['b275_snapshot']),
           'b251_compute':(1,pcs['b251_compute']),
           'b275_worker':(1,pcs['b275_worker']),
           'b310_ack_store':(1,pcs['b310_ack_store']),
           'b309_join':(0,pcs['b309_join'])}
    series={name:[t for c,p,t in events if (c,p)==loc]
            for name,loc in marks.items()}
    expected=1 if case=='parallel_digest_fault' else 4
    for name,times in series.items():
        need(len(times)==expected,case+' '+name+' count '+str(len(times)))
    pairs=[]
    for i in range(expected):
        snap=series['b275_snapshot'][i]
        compute=series['b251_compute'][i]
        worker=series['b275_worker'][i]
        ack=series['b310_ack_store'][i]
        join=series['b309_join'][i]
        need(snap<compute<worker<ack and snap<join,
             case+' invalid worker/ACK/join sequence '+str(i+1))
        if i+1<expected:
            need(max(ack,join)<series['b275_snapshot'][i+1],
                 case+' next job began before previous join/ACK')
        pairs.append({'job':i+1,
             'snapshot_global_step':snap,
             'cpu1_compute_start_global_step':compute,
             'cpu1_worker_start_global_step':worker,
             'cpu1_ack_store_instruction_global_step':ack,
             'cpu0_join_entry_global_step':join,
             'join_minus_ack_store_global_steps':join-ack,
             'join_before_ack_store_instruction':join<ack})
    return {'jobs':pairs,
            'ack_breakpoint_before_store_execution':True,
            'ack_visibility_on_hardware_unproven':True,
            'emulator_steps_not_hardware_timer_ticks':True}

def compare_logs(ref_zip:Path,new_zip:Path,rpcs:dict,npcs:dict):
    report={}
    with zipfile.ZipFile(ref_zip) as a,zipfile.ZipFile(new_zip) as b:
        need(a.testzip() is None and b.testzip() is None,
             'nested emulator evidence CRC')
        for case in CASES:
            ref=parse_timeline(a.read(case+'.log').decode(errors='replace'),rpcs,case)
            new=parse_timeline(b.read(case+'.log').decode(errors='replace'),npcs,case)
            need(len(ref['jobs'])==len(new['jobs']),
                 'native job count differs '+case)
            report[case]={'b301':ref,'b307':new}
    return report

def synthetic_guard_sweep():
    """Only source-faithful illustrative inputs; never convert to actual µs."""
    cases=[]
    for voice in (4000,8000,12000,16000):
        for drums in (2000,9000,16000,23000):
            ticks=(voice,)*7
            one=model.deadline_model(1,ticks,drums)
            two=model.deadline_model(2,ticks,drums)
            cases.append({'synthetic_voice_ticks':voice,
                          'synthetic_drum_ticks':drums,
                          'one_voice':one,'two_voice':two})
    need(len(cases)==16 and
         any(x['two_voice']['retire_even_if_cpu1_finished_before_join']
             for x in cases),
         'deadline rejection corner case missing')
    return cases

def run():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--b307-zip',type=Path)
    ap.add_argument('--prepare-only',action='store_true')
    args=ap.parse_args()
    baseline.SOURCE_PATH=args.b307_zip
    BUILD.mkdir(parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix='B310_ACK_DEADLINE_',dir=BUILD))
    receipt={'status':'STOP B310: not complete','guards_pass':False,
             'firmware_generated':False,'flash_approved':False,
             'device_access':False,'hardware_deadline_safe_proven':False,
             'hardware_timing_proven':False,'physical_crackle_fixed':False,
             'ack_memory_visibility_proven':False,
             'global_emulator_steps_calibrated_to_timer':False}
    try:
        # First replay the exact B308 native/image integrity proofs.
        baseline.reference.native_fixture()
        baseline.candidate_fixture()
        rp,rg=read_native(False,out)
        np,ng=read_native(True,out)
        RESULTS.update(ref_pc=rp,new_pc=np)
        (out/'deadline_synthetic_sweep.json').write_text(
            json.dumps(synthetic_guard_sweep(),indent=2,sort_keys=True)+'\n')
        receipt.update(b301_app_sha256=baseline.reference.APP_SHA,
                       b307_app_sha256=baseline.APP_SHA,
                       b307_zip_sha256=baseline.ZIP_SHA,
                       cpu0_voices_before_join_reference=1,
                       cpu0_voices_before_join_candidate=2,
                       reference_breakpoints={k:hex(v) for k,v in rp.items()},
                       candidate_breakpoints={k:hex(v) for k,v in np.items()},
                       reference_deadline_audit=rg,candidate_deadline_audit=ng,
                       trace_breakpoints=len(TRACE),source_fixture_pins_passed=True)
        if args.prepare_only:
            receipt.update(status='PASS B310 NATIVE ACK/DEADLINE PREFLIGHT ONLY - NO EMULATOR',
                           guards_pass=True,emulator_cases_passed=0)
        else:
            baseline.harness.TRACE=TRACE
            ref,bpath,_=baseline.emulator_pass(ref_fixture,baseline.reference.APP_SHA,
                int(baseline.reference.RESULTS['boot_hook'],16),
                'B310_B301_ACK_EMULATOR_REVIEW_ONLY.zip','B310_B301')
            shutil.copyfile(bpath,out/bpath.name)
            new,npath,_=baseline.emulator_pass(candidate_fixture,baseline.APP_SHA,
                int(baseline.RESULTS['b307_boot_hook'],16),
                'B310_B307_ACK_EMULATOR_REVIEW_ONLY.zip','B310_B307')
            shutil.copyfile(npath,out/npath.name)
            baseline.compare(ref,new)
            rpcs={k:int(v,16) for k,v in ref['breakpoints'].items()}
            npcs={k:int(v,16) for k,v in new['breakpoints'].items()}
            need(set(rpcs)==set(npcs)==set(TRACE),
                 'changed original B286 functional/ACK breakpoints')
            timeline=compare_logs(bpath,npath,rpcs,npcs)
            (out/'cpu0_join_cpu1_ack_global_steps.json').write_text(
                json.dumps(timeline,indent=2,sort_keys=True)+'\n')
            receipt.update(
                status='PASS B310 18/18 NATIVE EMULATOR CASES + CPU1 ACK/CPU0 JOIN TRACE - NO FWSC',
                guards_pass=True,emulator_cases_passed=18,
                audio_voice_state_hash_parity=True,
                matched_ack_jobs=sum(len(x['b301']['jobs']) for x in timeline.values()),
                tested_workloads=list(timeline),
                b301_evidence_sha256=sha(bpath.read_bytes()),
                b307_evidence_sha256=sha(npath.read_bytes()))
    except (Exception,SystemExit) as exc:
        receipt['status']='STOP B310: '+type(exc).__name__+': '+str(exc)
        (out/'error_traceback.txt').write_text(traceback.format_exc())
    (out/'receipt.json').write_text(json.dumps(receipt,indent=2,sort_keys=True)+'\n')
    target=out/OUTPUT
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(out.iterdir()):
            if (p.is_file() and p!=target and
                    p.suffix in ('.json','.txt','.zip','.log')):
                z.write(p,p.name)
    print(receipt['status'])
    print('UPLOAD:',target)
    print('ACK INSTRUCTION, NOT SRAM VISIBILITY OR CALIBRATED DEADLINE; NO FWSC')
    return 0 if receipt['guards_pass'] else 1

if __name__=='__main__':
    raise SystemExit(run())
