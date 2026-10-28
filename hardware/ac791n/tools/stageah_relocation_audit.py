#!/usr/bin/env python3
"""Read-only Stage AH / Beta905 ROM relocation evidence, no gate relaxation.

Requires the intermediate FM-1_994 Beta699 FWSC from a just-failed Stage AH build.
Authenticates complete ROM sample content via the existing Stage D pins.
No source mutation, no firmware rebuild, no USB, and no flash write.
"""
from __future__ import annotations
import argparse, hashlib, sys, zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[3]
BUILD=ROOT/'hardware'/'ac791n'/'build'
TOOLS=ROOT/'hardware'/'ac791n'/'tools'
sys.path.insert(0,str(TOOLS))
import beta71_stage_d_finalize as stage_d

SAMPLE_SIZE=76800
# These are the ORIGINAL ELF-linked raw phrase sources. In this inherited
# build chain, the Beta693 sample carry replaces them in the packaged FWSC.
# Thus a byte-for-byte ELF-vs-packaged-sample comparison is INCORRECT.
ELF_RAW_SHA={
  'A':'46e92073fa42a1b2851534b64a6a6a2bda8907e939922cfbf3a52b01093ce4cc',
  'B':'ec9e2b47fc571a18572e7f3610fb02a998932f63003081fdc692c8dff20af91a',
  'C':'eca988e50b53abbcd1864a0ac254fe6f7413c0a4aa855f25e8802296ffa67e14',
}
ELF_SOURCE_SHA='4a9e680ed04a38103de2392e28f6e482c724e9a4a571dcffdcee3fce24cf855a'
VMA_APP_BASE=0x02000120

class Stop(Exception):pass

def need(ok,reason):
    if not ok:raise Stop('STOP: '+reason)

def sha(blob):return hashlib.sha256(blob).hexdigest()

def inspect_samples(app):
    offsets={}; samples={}; results=[]
    for ch in 'ABC':
        at,signature,pinned_sha=stage_d.LEGACY_SAMPLE_SIGNATURES[ch]
        occur=app.find(signature)
        need(occur>=0,'original '+ch+' fingerprint missing')
        need(app.find(signature,occur+1)<0,'original '+ch+' fingerprint ambiguous')
        off=occur-at
        need(0<=off<=len(app)-SAMPLE_SIZE,'original '+ch+' outside app')
        audio=app[off:off+SAMPLE_SIZE]
        need(sha(audio)==pinned_sha,'original '+ch+' full 76800-byte SHA differs')
        offsets[ch]=off;samples[ch]=audio
        old=stage_d.OFFSETS[ch]
        results.append((ch,off,old,off-old,pinned_sha))
    need(offsets['B']==offsets['A']+SAMPLE_SIZE and offsets['C']==offsets['B']+SAMPLE_SIZE,
         'ROM A/B/C no longer contiguous: manual audit required')
    joined=b''.join(samples[c] for c in 'ABC')
    need(sha(joined)==stage_d.ORIGINAL_SAMPLES_SHA,'joined ROM bank SHA differs')
    need(len(app)==stage_d.fw.APP_SLOT,'unexpected app slot size')
    return results,samples

def examine_elf(elf, samples, sample_offsets):
    """Optional independently extracted ELF32 sample symbols and raw PT_LOAD bytes."""
    import struct
    need(elf[:6]==b'\x7fELF\x01\x01','ELF must be ELF32/LE')
    need(sha(elf)==ELF_SOURCE_SHA,'ELF differs from the independently measured linked AH image')
    shoff=struct.unpack_from('<I',elf,32)[0];shentsize,shnum=struct.unpack_from('<HH',elf,46)
    phoff=struct.unpack_from('<I',elf,28)[0];phentsize,phnum=struct.unpack_from('<HH',elf,42)
    need(40<=shentsize<=256 and 0<shnum<256 and shoff+shentsize*shnum<=len(elf),'ELF section table invalid')
    need(32<=phentsize<=256 and 0<phnum<128 and phoff+phentsize*phnum<=len(elf),'ELF program table invalid')
    sect=[]
    for i in range(shnum):
        j=shoff+i*shentsize
        typ=struct.unpack_from('<I',elf,j+4)[0]
        off,size,link=struct.unpack_from('<III',elf,j+16)
        entsize=struct.unpack_from('<I',elf,j+36)[0]
        need(typ==8 or off+size<=len(elf),'ELF section data invalid')
        sect.append((typ,off,size,link,entsize))
    symbols={}
    expected={f'BB420_SOURCE_{c}' for c in 'ABC'}
    for typ,off,size,link,entsize in sect:
        if typ!=2:continue
        need(entsize>=16 and size%entsize==0 and link<len(sect),'ELF symtab invalid')
        st=sect[link]
        need(st[0]==3,'ELF symtab strtab invalid')
        names=elf[st[1]:st[1]+st[2]]
        for i in range(off,off+size,entsize):
            nameoff,addr,n=struct.unpack_from('<III',elf,i)
            if nameoff>=len(names):continue
            j=names.find(b'\0',nameoff)
            if j<0:continue
            name=names[nameoff:j].decode('ascii','replace')
            if name in expected:
                need(name not in symbols,'ELF sample symbol duplicated: '+name)
                symbols[name]=(addr,n)
    need(set(symbols)==expected,'ELF missing any original sample symbols')
    seg=[]
    for i in range(phnum):
        j=phoff+i*phentsize
        typ,off,vaddr,paddr,filesz=struct.unpack_from('<IIIII',elf,j)
        if typ==1:seg.append((off,vaddr,filesz))
    out=[]
    for ch in 'ABC':
        addr,n=symbols['BB420_SOURCE_'+ch]
        need(n==SAMPLE_SIZE,'ELF sample size not 76800: '+ch)
        hits=[elf[fileoff+addr-virt:fileoff+addr-virt+n]
              for fileoff,virt,filesz in seg
              if virt<=addr and addr+n<=virt+filesz and fileoff+addr-virt+n<=len(elf)]
        need(len(hits)==1,'ELF sample PT_LOAD mapping missing/ambiguous: '+ch)
        need(addr==VMA_APP_BASE+sample_offsets[ch],
             'ELF symbol VMA does not map to compiled app audio position: '+ch)
        need(sha(hits[0])==ELF_RAW_SHA[ch],
             'ELF raw pre-rebank sample content changed: '+ch)
        need(sha(hits[0]) != sha(samples[ch]),
             'ELF raw sample unexpectedly equals staged FWSC bank: '+ch)
        out.append((ch,addr))
    return out

def report_for(compiled,elf=None):
    need(compiled.is_file(),'compiled Beta699 FWSC not found; rerun Stage AH build to reproduce STOP')
    raw=compiled.read_bytes()
    _,entries,region,jlfs,app=stage_d.inspect(raw,stage_d.SOURCE_ID)
    lines=[
        'STAGE AH / FM-1_793 READ-ONLY ROM RELOCATION DIAGNOSTIC',
        'NO FIRMWARE REWRITES. NO RELAXED RELOCATION GUARD. DO NOT FLASH.',
        'Compiled input: '+str(compiled),
        'Compiled firmware SHA256: '+sha(raw),
        'Compiled firmware bytes: '+str(len(raw)),
        'Compiled app length: '+str(len(app)),
        'Original FM-1_994 signed sample-bank SHA256: '+stage_d.ORIGINAL_SAMPLES_SHA,
        'Original bound: +/- 65536 bytes from historic offsets',
    ]
    offsets,samples=inspect_samples(app)
    printmap={}
    for ch,off,old,delta,digest in offsets:
        printmap[ch]={'new_app_offset':off,'historic_app_offset':old,'delta':delta,'sha256':digest}
        lines.append(f'Original {ch}: app=0x{off:05X}; legacy=0x{old:05X}; delta={delta:+d} B; sha256={digest}')
    lines.append('PASS: all original A/B/C 76800B full SHA256 authenticated and contiguous')
    lines.append('ROM A physical address in compiled FWSC: 0x%05X' % (0x4000+stage_d.fw.APP_START+offsets[0][1]))
    if elf is not None:
        need(elf.is_file(),'requested ELF missing: '+str(elf))
        elfdata=elf.read_bytes()
        lines.append('ELF SHA256: '+sha(elfdata))
        try:
            symbols=examine_elf(elfdata,samples,{x[0]:x[1] for x in offsets})
        except Stop as e:
            # An old cached ELF must not prevent reporting authenticated bank geometry.
            lines.append('ELF CROSS-CHECK STOP (wrong linked raw ELF or address): '+str(e))
        else:
            for ch,addr in symbols:
                lines.append(f'ELF {ch}: VMA=0x{addr:08X}, original raw audio SHA matched; packaged bytes intentionally differ')
            lines.append('PASS: ELF has original pre-bank source audio at same mapped positions as authenticated FWSC replacement bank')
    else:
        lines.append('NOTE: ELF not found; compiled FWSC full-bank checks only')
    moved=any(abs(delta)>65536 for _,_,_,delta,_ in offsets)
    lines.append(('NEEDS MANUAL AUDIT: historical +/-64 KiB location limit exceeded' if moved else 'PASS: historic +/-64 KiB location limit maintained'))
    lines.append('Not approval to increase any limit or flash firmware.')
    return '\n'.join(lines)+'\n',printmap

def main(argv=None):
    a=argparse.ArgumentParser()
    a.add_argument('--compiled',type=Path,default=BUILD/'FM1_BBoy_Hardware_Beta699.fwsc')
    a.add_argument('--elf',type=Path,default=None)
    a.add_argument('--report',type=Path,default=BUILD/'StageAH_ROM_Relocation_Diagnostic.txt')
    a.add_argument('--bundle',type=Path,default=BUILD/'StageAH_ROM_Relocation_Diagnostic_Bundle.zip')
    args=a.parse_args(argv)
    # The original ROM image and ELF are diagnostics, not installation candidates.
    if args.elf is None:
        options=[BUILD/'bboy_beta43.elf',BUILD/'beta43_src'/'bboy_beta43.elf']
        args.elf=next((x for x in options if x.is_file()),None)
    try:
        report,_=report_for(args.compiled,args.elf)
        args.report.parent.mkdir(parents=True,exist_ok=True)
        args.report.write_text(report)
        with zipfile.ZipFile(args.bundle,'w',zipfile.ZIP_DEFLATED) as z:
            z.write(args.report,args.report.name)
            z.write(args.compiled,args.compiled.name)
            if args.elf is not None:z.write(args.elf,args.elf.name)
        print(report)
        print('UPLOAD:',args.bundle)
    except (Stop,ValueError,IndexError,KeyError,FileNotFoundError) as e:
        print(str(e),file=sys.stderr)
        return 2
    return 0

if __name__=='__main__':raise SystemExit(main())
