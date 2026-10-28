#!/usr/bin/env python3
"""FM-1_790: independent read-only linked RAM/XIP review using the user's JieLi toolchain.

Does not build, flash, erase, modify ELF, or claim flash-sector ownership.
"""
from __future__ import annotations
import argparse, hashlib, re, sys, zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BUILD=ROOT/'hardware/ac791n/build'
FW_SHA='03b540fc7441618718cb81aeb246acfd320b8633018e796e28b59423dd04069a'
ELF_SHA='ee5b61366fbbb9cc4e6aa0a5a6c6a702b2bf52fe6300392236a341d70a352311'
FW_NAME='FM1_BBoy_Beta902_FM-1_790_FLASH_LOAD_REVIEW_ONLY.fwsc'
BUNDLE_NAME='Beta902_FM790_Flash_Load_Review_Bundle.zip'
TARGETS=('bbu_erase4k_ram','bbu_prog_ram','fl_read_ram')
RAM_LO,RAM_HI=0x01C00000,0x01C0116C
TEXT_LO,TEXT_HI=0x02000120,0x02088A40

def sha(blob):return hashlib.sha256(blob).hexdigest()
def require(c,msg):
 if not c:raise RuntimeError('STOP: '+msg)

def unpack_verified():
 zip_path=BUILD/BUNDLE_NAME
 if zip_path.is_file():
  with zipfile.ZipFile(zip_path) as z:
   require(z.testzip() is None,'Stage W ZIP CRC error')
   require(len(set(z.namelist()))==len(z.namelist()),'duplicate Stage W ZIP members')
   elf=z.read('bboy_beta43.elf');fw=z.read(FW_NAME)
 else:
  elf=(BUILD/'bboy_beta43.elf').read_bytes();fw=(BUILD/FW_NAME).read_bytes()
 require(sha(elf)==ELF_SHA,'linked ELF SHA not exact audited FM-1_790')
 require(sha(fw)==FW_SHA,'FWSC SHA not exact audited FM-1_790')
 path=BUILD/'bboy_beta43.elf'
 if path.is_file():
  require(sha(path.read_bytes())==ELF_SHA,'on-disk ELF disagrees with audited bundle')
 else:
  # Standard stage W builder leaves the same compiled linked ELF at this path.
  # A missing ELF is a setup error, not permission to overwrite the user's files.
  raise RuntimeError('STOP: missing on-disk linked ELF: '+str(path))
 return path

def parse_symbols(symbols):
 out={}
 for line in symbols.splitlines():
  m=re.search(r'^\s*([0-9a-fA-F]{7,8})\s+.*?\s(\.(?:ram_text|text))\s+([0-9a-fA-F]{4,8})\s+([^\s]+)\s*$',line)
  if m:out[m.group(4)]=(int(m.group(1),16),int(m.group(3),16),m.group(2))
 return out

def parse_disasm(disasm):
 """Identify direct symbolic control-flow references, while retaining ALL lines for manual review."""
 current=None;calls=[];functions=[];ram_lines=[]
 for line in disasm.splitlines():
  m=re.match(r'^\s*([0-9a-fA-F]+)\s+<([^>]+)>:\s*$',line)
  if m:
   current=m.group(2); functions.append((current,int(m.group(1),16)))
   continue
  m=re.match(r'^\s*([0-9a-fA-F]+):\s',line)
  if not m:continue
  pc=int(m.group(1),16)
  if RAM_LO<=pc<RAM_HI:
   ram_lines.append(line)
   if re.search(r'\b(?:call|jal|jalr|bl|br|jmp|j|j[ablr]|bne|beq|bt|bf)\b',line,re.I):
    tgt=re.findall(r'\b([0-9a-fA-F]{7,8})\s+<([^>]+)>',line)
    if tgt: calls.extend((pc,current or '?',int(addr,16),name,line) for addr,name in tgt)
 return functions,calls,ram_lines

def ram_disassembly_from_full(disasm):
 """JieLi objdump accepts -d, not GNU -dr/-j: isolate RAM instructions.

 This preserves symbol headers and all decoded instruction lines in .ram_text
 for independent manual review. An unexpected disassembly format FAILS CLOSED.
 """
 lines=[]; section=None; have_sections=False
 for line in disasm.splitlines():
  m=re.match(r'^\s*Disassembly of section\s+([^:]+):\s*$',line)
  if m:
   section=m.group(1).strip();have_sections=True
   if section=='.ram_text':lines.append(line)
   continue
  if have_sections:
   if section=='.ram_text':lines.append(line)
   continue
  # Some pi32 objdump revisions omit section headers entirely. Keep only
  # disassembled RAM addresses and the corresponding RAM symbol headers.
  match=re.match(r'^\s*(?:0x)?([0-9a-fA-F]{7,8})(?:\s+<[^>]+>:|:)',line)
  if match and RAM_LO<=int(match.group(1),16)<RAM_HI:lines.append(line)
 return '\n'.join(lines)+'\n'

def self_test():
 sym='01c00ae0 l     F .ram_text 00000320 bbu_erase4k_ram\n02016002 l     F .text 00000066 bbu_hal_read'
 p=parse_symbols(sym)
 require(p['bbu_erase4k_ram']==(0x1c00ae0,0x320,'.ram_text'),'symbol parser')
 d='01c00ae0 <bbu_erase4k_ram>:\n 1c00ae2:    1234  jal 1c00938 <fl_read_ram>\n 1c00ae4:  1234   j 02000120 <bad_xip>'
 f,c,raw=parse_disasm(d)
 require(len(f)==1 and len(c)==2 and c[-1][2]==0x2000120,'disasm parser')
 # Regression: when objdump -d emits all sections, keep RAM and exclude XIP.
 sample=('Disassembly of section .text:\n'
         '02000120 <flash_function>:\n 02000120: 1234 jal 02000200 <bad>\n'
         'Disassembly of section .ram_text:\n'
         '01c00ae0 <bbu_erase4k_ram>:\n 01c00ae2: 1234 jal 01c00938 <fl_read_ram>\n'
         'Disassembly of section .data:\n01c08000 <data>:\n')
 section=ram_disassembly_from_full(sample)
 require('01c00ae2:' in section and '02000120:' not in section and '01c08000' not in section,
         'RAM-only section extraction')
 fallback=ram_disassembly_from_full('02000120 <flash>:\n 02000120: nop\n'
         '01c00ae0 <bbu_erase4k_ram>:\n 01c00ae2: jal 01c00938 <fl_read_ram>\n')
 require('01c00ae2:' in fallback and '02000120:' not in fallback,
         'RAM-only extraction without section headers')
 require("base.tc('common/bin/objdump','-d',elf)" in Path(__file__).read_text(),
         'JieLi disassembler must use documented -d flag only')
 print('PASS: Stage X ELF parser, direct target, JieLi -d and RAM extraction tests')

def main():
 ap=argparse.ArgumentParser(description=__doc__)
 ap.add_argument('--self-test',action='store_true')
 ap.add_argument('--no-disasm',action='store_true',help='Host-only pinned ELF/static-symbol check (not sufficient for XIP audit)')
 args=ap.parse_args()
 if args.self_test:self_test();return
 elf=unpack_verified()
 sys.path.insert(0,str(ROOT/'hardware/ac791n/tools'))
 import build_beta0 as base
 symbols=base.tc('common/bin/objdump','-t',elf)
 p=parse_symbols(symbols)
 # Some binutils versions format symbol tables differently. Exact fallback regex.
 for name in TARGETS:
  if name not in p:
   rows=[x for x in symbols.splitlines() if re.search(r'\b'+name+r'\s*$',x)]
   require(len(rows)==1,'no unique symbol row '+name)
   a=re.match(r'^\s*([0-9a-fA-F]{7,8})\b',rows[0]);require(a and '.ram_text' in rows[0],'symbol not in RAM: '+name)
   p[name]=(int(a.group(1),16),0,'.ram_text')
  require(p[name][2]=='.ram_text' and RAM_LO<=p[name][0]<RAM_HI,'unsafe RAM symbol '+name)
 if args.no_disasm:
  print('PASS: pinned linked ELF and RAM symbol locations only; instruction audit NOT COMPLETE')
  return
 # The AC79 vendor objdump rejects GNU's combined -dr and may reject -j.
 # -d alone is supported; isolate .ram_text from its complete output locally.
 full_disasm=base.tc('common/bin/objdump','-d',elf)
 disasm=ram_disassembly_from_full(full_disasm)
 require(len(disasm)>2000 and 'bbu_erase4k_ram' in disasm and 'bbu_prog_ram' in disasm,
         'JieLi RAM disassembly incomplete or section format unrecognised')
 funcs,calls,lines=parse_disasm(disasm)
 require(len(lines)>80,'suspiciously few decoded RAM instructions')
 bad=[(pc,fn,tgt,n,line) for pc,fn,tgt,n,line in calls if not (RAM_LO<=tgt<RAM_HI)]
 notes=[
 'FM-1_790 / STAGE X — JIELI PI32V2 RAM/XIP PATH AUDIT (READ ONLY)',
 'ELF SHA256: '+ELF_SHA,
 'FWSC SHA256: '+FW_SHA,
 'RAM section: 0x01C00000..0x01C0116C (4,460 bytes)',
 'Source: exact linked ELF, pinned JieLi pi32v2 objdump; no firmware installation.',
 'Entry point RAM placement: '+', '.join(f'{k}=0x{p[k][0]:08X}' for k in TARGETS),
 f'RAM instructions recognised: {len(lines)}',
 f'Direct named control-flow targets found by conservative parser: {len(calls)}',
 f'Direct targets outside .ram_text: {len(bad)}',
 'RESULT: '+('STOP — direct outgoing named branch/call from RAM detected' if bad else 'REVIEW REQUIRED — no recognised direct outgoing named branch; inspect full disassembly for indirect calls and literal loads'),
 'LIMITS: no tool can prove VM allocation, erase safety, power-loss behaviour or OEM update retention from ELF alone.',
 '=== NAMED DIRECT CONTROL-FLOW REFERENCES ===',
 ]
 notes.extend(f'0x{pc:08X} ({fn}) -> 0x{tgt:08X} ({name}): {line.strip()}' for pc,fn,tgt,name,line in calls)
 notes.extend(['=== MANUAL AUDIT CHECKLIST ===',
   '[ ] Verify no indirect call/jump inside bbu_erase4k_ram, bbu_prog_ram, fl_read_ram can reach 0x020xxxxx XIP while disabled.',
   '[ ] Verify all helper code used while SFC_CON=0 is inline or in 0x01C0xxxx RAM.',
   '[ ] Verify references to constant tables/literals do not read from 0x020xxxxx XIP while disabled.',
   '[ ] Confirm IRQ masking, cache invalidation, SFC restoration and timeout behaviour on real chip.',
   '[ ] Independent ownership of 0xA0000..0xA3FFF still UNPROVEN; do not flash FM-1_790 on this report alone.',
 ])
 BUILD.mkdir(parents=True,exist_ok=True)
 report=BUILD/'StageX_FM790_RAM_XIP_Audit.txt';report.write_text('\n'.join(notes)+'\n')
 asm=BUILD/'StageX_FM790_RAM_Disassembly.txt';asm.write_text(disasm)
 archive=BUILD/'StageX_FM790_RAM_Audit_Review_Bundle.zip'
 with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
  z.write(report,report.name);z.write(asm,asm.name)
 with zipfile.ZipFile(archive) as z: require(z.testzip() is None,'output audit ZIP corrupt')
 print('\n'.join(notes[:10]));print('AUDIT ZIP:',archive)
 if bad:raise SystemExit('STOP: RAM driver has a possible direct flash/XIP branch: see audit')
 print('No new firmware flashed. Expert instruction review and manufacturer VM allocation still REQUIRED.')

if __name__=='__main__':
 try: main()
 except (RuntimeError,FileNotFoundError,ValueError,zipfile.BadZipFile) as e:raise SystemExit(str(e))
