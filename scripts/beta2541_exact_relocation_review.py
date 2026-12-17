#!/usr/bin/env python3
"""Offline acceptance of only the exact B254 native link; no compile or device I/O."""
import argparse, hashlib, json, re, struct, zipfile
from pathlib import Path
from collections import Counter

PARENT='B252_FM846_NATIVE_LAYOUT_REVIEW_ONLY.zip'
CANDIDATE='B254_FM846_STORAGE_RECOVERY_REVIEW_ONLY.zip'
PARENT_SHA='71814a159a2873b61b28616ad5046e8fc3e0d3840cacb3a6e9f7b8dc924cae31'
CANDIDATE_SHA='4d4a67784c491a496445f0a47b227a4c78fadfdae236eb334fdf562dd6a39929'
OLD_ELF_SHA='2bb050600a01dcd00e4216cac8cf6c726be27152f9a84c379fa5ade36d6e3d2e'
NEW_ELF_SHA='81262c3579ddf0cefee2df28443983b99e189ab8eb0e2ab54b656cf272273e3a'
TARGETS=set('fl_jedec_ram fl_read_ram fl_erase4k_ram fl_prog_ram stagebi_erase_ram stagebi_prog_ram b126_erase_ram b126_program_ram bk11k_erase_ram bk11k_program_ram stagebe_erase4k_ram stagebe_prog_ram'.split())
def sha(b):return hashlib.sha256(b).hexdigest()
def need(ok,msg):
    if not ok:raise ValueError(msg)
def elf(raw):
    need(raw[:6]==b'\x7fELF\x01\x01','ELF format')
    off=struct.unpack_from('<I',raw,32)[0];size,c,i=struct.unpack_from('<HHH',raw,46)
    need(size==40 and 0<i<c and off+size*c<=len(raw),'section table')
    rows=[struct.unpack_from('<10I',raw,off+j*size) for j in range(c)]
    def payload(x):return raw[x[4]:x[4]+x[5]]
    st=payload(rows[i]);names=[st[x[0]:].split(b'\0',1)[0].decode() for x in rows]
    sec={n:payload(x) for n,x in zip(names,rows) if x[1]!=8}
    geo={n:(x[3],x[5]) for n,x in zip(names,rows) if n in ('.text','.ram_text','.data','.bss')}
    symrow=rows[names.index('.symtab')];st=payload(rows[symrow[6]]);sy={};mem=Counter()
    for n,v,z,info,other,k in struct.iter_unpack('<IIIBBH',sec['.symtab']):
        n=st[n:].split(b'\0',1)[0].decode()
        if not n or k>=len(rows):continue
        s=names[k];sy[n]=(v,z,s)
        if s not in ('.data','.bss') or info&15==3 or n=='_bss_end':continue
        if info>>4==0 and re.fullmatch(r'\.L_MergedGlobals\.\d+',n):n='.L_MergedGlobals.<local>'
        mem[n,v,z,s]+=1
    return sec,geo,sy,mem

def ram_match(old,new):
    at=0x295e
    return (len(old)==len(new)==10788 and old[at:at+6]==bytes.fromhex('c0ff16e20102') and
            new[at:at+6]==bytes.fromhex('c0ff06e30102') and old[:at]==new[:at] and old[at+6:]==new[at+6:])

def review(parent,candidate):
    need(sha(parent.read_bytes())==PARENT_SHA and sha(candidate.read_bytes())==CANDIDATE_SHA,'exact archive pins')
    with zipfile.ZipFile(parent) as a,zipfile.ZipFile(candidate) as b:
        need(a.testzip() is None and b.testzip() is None,'ZIP integrity')
        p=json.loads(a.read('receipt.json'));r=json.loads(b.read('receipt.json'))
        need(p['guards_pass'] and all(p['checks'].values()),'parent receipt')
        need(not r['guards_pass'] and {k for k,v in r['checks'].items() if not v}=={'original_ram_text_exact'},'sole original STOP')
        need(not r['flash_audit']['failures'] and r['host_guard_cases_pass']==4 and r['baseline_main_object_exact'],'existing guard evidence')
        for k in ('flash_approved','device_access','fwsc_generated','physical_start_reachable'):need(not p[k] and not r[k],k)
        x=a.read('B252_FULL_LINK_REVIEW_ONLY.elf');y=b.read('B254_FULL_LINK_REVIEW_ONLY.elf')
        need(sha(x)==OLD_ELF_SHA and sha(y)==NEW_ELF_SHA==r['elf_sha256'] and b.read('B252_PARENT_REVIEW_ONLY.elf')==x,'ELF pins')
        objects=('crt0.o','bboy_msfa_core.o','b237_state.o','entry.o','hold.o','transport.o','remote.o')
        need(all(a.read(n)==b.read(n) and sha(a.read(n))==p['object_sha256'][n] for n in objects),'seven unchanged objects')
        need(a.read('main.o')==b.read('b252_parent_main.o')==b.read('b254_baseline_check.o'),'parent main reproduction')
        old,og,os,om=elf(x);new,ng,ns,nm=elf(y)
        need(om==nm and all(og[n]==ng[n] for n in ('.ram_text','.data','.bss')),'RAM geometry and symbols')
        need(os['b251_idle']==ns['b251_idle']==(0x01c0295c,200,'.ram_text'),'idle geometry')
        need(os['b251_compute']==(0x0201e216,158,'.text') and ns['b251_compute']==(0x0201e306,158,'.text'),'exact compute symbols')
        need(ram_match(old['.ram_text'],new['.ram_text']),'exact sole relocation')
        # Reject any other change, including opcode, target and original RAM prefix.
        for pos in (0,10587,0x295e,0x2960,0x2961,10787):
            altered=bytearray(new['.ram_text']);altered[pos]^=1
            need(not ram_match(old['.ram_text'],altered),'negative relocation test')
        data=bytearray(old['.data']);changes=[]
        for offset,name in [(0x100,'bbu_device_read'),(0x104,'bbu_device_write')]+[(i,'bb177_silent_sample') for i in range(0x160,0x1a0,4)]:
            before,after=os[name][0],ns[name][0]
            need(struct.unpack_from('<I',data,offset)[0]==before and struct.unpack_from('<I',new['.data'],offset)[0]==after,'data pointer '+name)
            struct.pack_into('<I',data,offset,after);changes.append([offset,name,before,after])
        need(data==new['.data'],'no other initialised data changes')
        dis=b.read('text_disassembly.txt').decode()+'\n'+b.read('ram_text_disassembly.txt').decode();refs=[]
        for line in dis.splitlines():
            m=re.match(r'\s*([0-9a-fA-F]+):\s',line)
            if not m:continue
            for name in TARGETS|{'fl_status_ram'}:
                if re.search(r'<'+name+r'\s*:',line):
                    pc=int(m[1],16);addr,size,sec=ns['b254_wrap_'+name]
                    need(sec=='.text' and addr<=pc<addr+size,'unguarded reference '+name);refs.append(name)
        need(len(refs)==12 and set(refs)==TARGETS,'exact wrapped raw reference inventory')
        need(not re.search(r'<b251_start_review\s*:',dis),'unexpected activation reference')
        need(ng['.bss'][0]+ng['.bss'][1]==0x01c20000-4004,'static margin')
        return dict(status='EXACT B254 NATIVE RELOCATION REVIEW PASS - DO NOT FLASH',native_layout_review_pass=True,
                    original_b254_receipt_unchanged=True,flash_approved=False,device_access=False,fwsc_generated=False,physical_start_reachable=False,
                    storage_transactions_tested=False,physical_irq_safety_proven=False,physical_watchdog_proven=False,
                    parent_sha256=PARENT_SHA,candidate_sha256=CANDIDATE_SHA,elf_sha256=NEW_ELF_SHA,
                    relocation_instruction_address='0x01c0295e',changed_ram_offsets=['0x2960','0x2961'],unchanged_ram_bytes=10786,
                    original_ram_prefix_bytes=10588,negative_relocation_tests=6,unchanged_objects=list(objects),data_pointer_changes=changes,
                    wrapped_raw_targets=sorted(refs),free_static_ram_bytes=4004,app_gap_bytes=152020,geometry=ng)

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--parent',type=Path);ap.add_argument('--candidate',type=Path);ap.add_argument('--output',type=Path);a=ap.parse_args()
    root=Path(__file__).resolve().parents[1];build=root/'hardware/ac791n/build'
    def locate(path,name,prefix,digest):
        paths=[path] if path else sorted(build.glob(prefix+'/'+name))+[Path.home()/'Downloads'/name]
        for p in paths:
            if p.is_file() and sha(p.read_bytes())==digest:return p
        raise ValueError('exact archive required: '+name)
    try:
        result=review(locate(a.parent,PARENT,'B252_FM846_LAYOUT_REVIEW_*',PARENT_SHA),locate(a.candidate,CANDIDATE,'B254_FM846_STORAGE_REVIEW_*',CANDIDATE_SHA))
    except (OSError,ValueError,KeyError,struct.error,zipfile.BadZipFile) as e:
        result=dict(status='STOP: '+str(e),native_layout_review_pass=False,flash_approved=False,device_access=False,fwsc_generated=False)
    text=json.dumps(result,indent=2)+'\n';print(text,end='')
    if a.output:
        with a.output.open('x') as f:f.write(text)
    return int(not result['native_layout_review_pass'])
if __name__=='__main__':raise SystemExit(main())
