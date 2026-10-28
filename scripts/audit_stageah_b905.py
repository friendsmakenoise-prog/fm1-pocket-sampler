#!/usr/bin/env python3
"""Independent offline, read-only static audit of Beta905 / FM-1_793 review ZIP.

Uses only Python's standard library; never executes source from the ZIP,
never accesses USB/MIDI, and never invokes a flash/firmware writer.
This deliberately does NOT claim to decode/verify the final FWSC inner image.
"""
from __future__ import annotations
import argparse
import ast
import hashlib
from pathlib import Path
import re
import struct
import sys
import zipfile

SHA = lambda data: hashlib.sha256(data).hexdigest()
EXPECTED = {
    'fwsc': 'df1da95f0ce6f9060ecb8d583b9c2d10f4de4b5773d013ed8384882440826380',
    'source': 'e2e4bff942fd271dfd9726159c74a8420baa502d9b2d578c5a599a57b8ff34c6',
    'elf': '4a9e680ed04a38103de2392e28f6e482c724e9a4a571dcffdcee3fce24cf855a',
    'bin': 'edf5f0252def8096954655dda01ffc0bd7470e261097d204e88a9c513051e2ee',
    'parent': '5b62713980ce6a32c75002ac406204920affe09bb136df2a010f8ca463f4b307',
}
NAMES = {
    'firmware': 'FM1_BBoy_Beta905_FM-1_793_AudioRoute_REVIEW_ONLY.fwsc',
    'report': 'Beta905_FM793_Audio_Route_Build_Report.txt',
    'source': 'bboy_beta43.c',
    'elf': 'bboy_beta43.elf',
    'bin': 'bboy_beta43.bin',
    'router': 'beta905_stageah_controls.py',
    'storage': 'bbu_flash_adapter.c',
    'bridge': 'bbt_persistence_bridge.c',
    'proof': 'StageAH_FM793_SampleCarry_Proof.json',
}


def extracted_constants(source):
    tree = ast.parse(source)
    out = {}
    for item in tree.body:
        if isinstance(item, ast.Assign) and len(item.targets) == 1 and isinstance(item.targets[0], ast.Name):
            if item.targets[0].id in ('PARENT_SHA', 'OLD', 'NEW'):
                out[item.targets[0].id] = ast.literal_eval(item.value)
    return out


def elf_info(elf):
    # Minimal, strict parser for the linked 32-bit LE ELF. No executable code is run.
    if elf[:7] != b'\x7fELF\x01\x01\x01':
        raise ValueError('ELF is not ELF32 little-endian')
    hdr = struct.unpack_from('<HHIIIIIHHHHHH', elf, 16)
    shoff, shentsize, shnum, shstrndx = hdr[5], hdr[10], hdr[11], hdr[12]
    if shentsize != 40 or shnum > 100 or shoff+shnum*40 > len(elf):
        raise ValueError('ELF section table not valid')
    sections = [struct.unpack_from('<IIIIIIIIII',elf,shoff+i*40) for i in range(shnum)]
    def section_bytes(i):
        s=sections[i]; end=s[4]+s[5]
        if end>len(elf): raise ValueError('ELF section outside file')
        return elf[s[4]:end]
    if shstrndx>=len(sections): raise ValueError('ELF section-name table missing')
    shstr=section_bytes(shstrndx)
    def str_at(buf,off):
        if off >= len(buf): raise ValueError('ELF string index invalid')
        return buf[off:buf.find(b'\0',off) if b'\0' in buf[off:] else len(buf)].decode('utf-8','replace')
    sect_names={str_at(shstr,s[0]):s for s in sections if s[0]<len(shstr)}
    symtab=next((s for s in sections if s[1] == 2),None)
    if not symtab or symtab[9]!=16 or symtab[6]>=len(sections):
        raise ValueError('ELF symbol table missing')
    symbols={}
    symdata=elf[symtab[4]:symtab[4]+symtab[5]]
    names=section_bytes(symtab[6])
    for off in range(0,len(symdata),16):
        if off+16>len(symdata):break
        name,addr,size,info,other,shidx=struct.unpack_from('<IIIBBH',symdata,off)
        if name < len(names):
            symbols[str_at(names,name)]=(addr,size,shidx)
    def symbol_bytes(name):
        addr,size,shidx=symbols[name]
        if shidx>=len(sections): raise ValueError('symbol out of range: '+name)
        sect=sections[shidx]
        offset=sect[4]+addr-sect[3]
        if addr < sect[3] or offset+size>len(elf):raise ValueError('bad symbol: '+name)
        return elf[offset:offset+size]
    return sect_names,symbols,symbol_bytes


def audit(bundle):
    checks=[]; notes=[]
    def check(test, label):
        checks.append((bool(test),label))
        if not test: raise ValueError('FAIL: '+label)
    with zipfile.ZipFile(bundle) as z:
        records=z.infolist(); keys=[x.filename for x in records]
        check(len(keys)==len(set(keys)), 'No duplicate ZIP member names')
        check(all(not n.startswith(('/', '\\')) and '..' not in Path(n).parts for n in keys),
              'ZIP member names do not traverse directories')
        check(all(x.file_size < 6_000_000 for x in records), 'No oversized archive members')
        check(z.testzip() is None, 'ZIP CRC integrity')
        check(all(x in keys for x in NAMES.values()), 'Required linked artifacts and audit inputs present')
        blobs={k:z.read(v) for k,v in NAMES.items()}
    for k in ('fwsc','source','elf','bin'):
        data=blobs['firmware' if k=='fwsc' else k]
        check(SHA(data)==EXPECTED[k], 'Pinned '+k.upper()+' SHA-256')
    report=blobs['report'].decode('utf8')
    check('REVIEW ONLY' in report and 'NO INSTALL APPROVAL' in report,
          'Firmware report carries review-only / no-install policy')
    check('No device flashing permission' in report, 'Stage AH explicitly refuses flashing approval')
    check(EXPECTED['fwsc'] in report, 'Stage AH report matches actual firmware digest')

    router=extracted_constants(blobs['router'].decode('utf8'))
    source=blobs['source'].decode('utf8')
    old,new,parent=(router[x] for x in ('OLD','NEW','PARENT_SHA'))
    check(parent==EXPECTED['parent'], 'Read-only route pinned to recorded FM-1_792 parent')
    check(source.count(new)==1 and source.count(old)==0, 'Exactly one source router replacement')
    reconstructed=source.replace(new,old,1)
    check(SHA(reconstructed.encode('utf8'))==EXPECTED['parent'],
          'Reversing only router reconstructs byte-exact FM-1_792 source')
    check('BB420_SOURCE_A' in new and 'BB420_SOURCE_B' in new and 'BB420_SOURCE_C' in new,
          'Router addresses all three original phrase arrays')
    check(not any(x in new.lower() for x in ('erase4k','flash_write','flash_program','ota_prog','ota_erase','memcpy(')),
          'New router contains no flash mutation primitives')

    sects,symbols,symbytes=elf_info(blobs['elf'])
    check(all(name in symbols for name in ('BB420_SOURCE_A','BB420_SOURCE_B','BB420_SOURCE_C',
                                           'bbah_rom_phrases','bbah_route_marker',
                                           'bbu_erase4k_ram','bbu_prog_ram')),
          'Linked ELF contains three assets, router, and inherited project NOR routines')
    assets=[];addrs=[];positions=[]
    for label in ('A','B','C'):
        name='BB420_SOURCE_'+label
        addr,size,shidx=symbols[name]; addrs.append(addr)
        check(size==76800, 'ELF phrase '+label+' is exactly 76,800 bytes')
        sample=symbytes(name)
        pos=blobs['bin'].find(sample)
        check(pos>=0 and blobs['bin'].find(sample,pos+1)==-1,
              'Phrase '+label+' linked exactly once in compiled BIN')
        positions.append(pos);assets.append(sample)
    check(positions==[0x17176,0x29d76,0x3c976], 'Compiled BIN source offsets A/B/C are exact')
    check(addrs[1]-addrs[0]==76800 and addrs[2]-addrs[1]==76800,
          'Linked source arrays A/B/C are contiguous')
    table=symbytes('bbah_rom_phrases')
    check(len(table)==24, 'Routing table is exactly three pointer/length entries')
    links=list(struct.iter_unpack('<II',table))
    check(links==[(a,76800) for a in addrs], 'All three linked router pointers target correct samples')
    check(symbytes('bbah_route_marker')==b'BBAH793\0', 'Router marker linked once with expected value')
    check(blobs['bin'].count(b'BBAH793')==1, 'Compiled binary contains unique router marker')
    check('bbu_erase4k_ram' in symbols and 'bbu_prog_ram' in symbols and
          sects['.ram_text'][3] <= symbols['bbu_erase4k_ram'][0] < sects['.ram_text'][3]+sects['.ram_text'][5] and
          sects['.ram_text'][3] <= symbols['bbu_prog_ram'][0] < sects['.ram_text'][3]+sects['.ram_text'][5],
          'Legacy NOR erase/program routines remain linked in RAM code')
    code=blobs['storage'].decode('utf8')
    check('io.write_approved=1' in code and 'BBU_END' in code and 'bbu_hal_erase' in code,
          'Experimental project journal write path is present and enabled')
    check('INSIDE the vendor VM partition' in code, 'Project write window explicitly identified as OEM VM')
    data=sects['.data']; bss=sects['.bss']; fast=sects['.ram_text']
    ram_end=bss[3]+bss[5]
    used=ram_end-data[3]
    check(used <= 98304, 'Linked data+BSS within 96-KiB RAM ceiling')
    check(fast[5] <=24576, 'Linked RAM-code within 24-KiB ceiling')
    notes.append('Static RAM data+BSS = '+str(used)+' / 98304 bytes; fast-code = '+str(fast[5])+' / 24576 bytes.')
    notes.append('Compiled ELF/BIN audio bank SHA-256 = '+SHA(b''.join(assets))+' (pre-package linked sample bytes).')
    notes.append('Compiled audio byte offsets in BIN = '+', '.join(hex(x) for x in positions)+'.')
    notes.append('Packaged FWSC SHA-256 matched supplied build report; final decrypted app / carried sample bank NOT independently unpacked by this audit.')
    notes.append('Reported 17,580-byte all-FF tail is a claim from build report, not independently verified here.')
    notes.append('Experimental project NOR writes are linked and enabled at 0xA0000..0xA3FFF, an OEM VM-owned window.')
    notes.append('The Stage AH source router has no audio-writing/activation logic; sample swapping and audio-partition allocation are NOT implemented.')
    notes.append('A source-level route and a linked pointer table were verified, but target-ISA disassembly and hardware audio behavior were not independently tested.')
    notes.append('No flashing, project writes, device communication, or executable code from the user-supplied ZIP was run.')
    return checks,notes


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle',required=True,type=Path,help='Beta905 review archive')
    parser.add_argument('--out',type=Path,required=True,help='Save independent report here')
    args=parser.parse_args()
    try: checks,notes=audit(args.bundle)
    except Exception as e:
        result='STAGE AH / BETA905 — INDEPENDENT STATIC AUDIT\nRESULT: STOP / INCOMPLETE\n'+str(e)+'\n'
        args.out.parent.mkdir(parents=True,exist_ok=True)
        args.out.write_text(result)
        print(result);sys.exit(1)
    lines=['STAGE AH / BETA905 / FM-1_793 — INDEPENDENT OFFLINE STATIC AUDIT',
           'Bundle: '+args.bundle.name,
           'RESULT: '+str(len(checks))+'/'+str(len(checks))+' STATIC CHECKS PASS',
           'FLASHING APPROVAL: NO (REVIEW ONLY; inherited experimental OEM VM journal writes)',
           '', 'CHECKS']
    lines.extend('PASS — '+label for ok,label in checks)
    lines.extend(['','EVIDENCE & LIMITATIONS'])
    lines.extend('- '+note for note in notes)
    lines.extend(['','NEXT GATE','Independently decode the final FWSC and check carried A/B/C assets and CRCs.',
                  'Resolve OEM VM ownership and flash allocation before enabling any sample storage writes.',
                  'Run hardware-free failure-injection tests and independent linker/resource audit.',
                  'Do not flash this review candidate.',''])
    result='\n'.join(lines)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(result)
    print(result)

if __name__=='__main__':main()
