#!/usr/bin/env python3
"""Stage AJ: independent offline *packaged* FWSC verification, no device I/O.

This is a read-only forensic checker for ONE PINNED FM-1_793 review bundle.
It does not discover, prove or authorise an owned NOR storage partition.
It never flashes, writes to USB/MIDI, executes ZIP members or exports audio.

Formats: interleaved FM-1 product markers; JieLi UFW CRC-16/XMODEM entry
checks; AC791N 32-byte SFC XOR; decrypted JLFS directory and CRC checks.
"""
from __future__ import annotations
import argparse
import binascii
import hashlib
from pathlib import Path
import struct
import sys
import zipfile

FWSC='FM1_BBoy_Beta905_FM-1_793_AudioRoute_REVIEW_ONLY.fwsc'
BIN='bboy_beta43.bin'
PROOF='StageAH_FM793_SampleCarry_Proof.json'
FWSC_SHA='df1da95f0ce6f9060ecb8d583b9c2d10f4de4b5773d013ed8384882440826380'
BIN_SHA='edf5f0252def8096954655dda01ffc0bd7470e261097d204e88a9c513051e2ee'
BANK_SHA='98ca2c82ba5af4e4e2d2367a649a52fb511fc61951990087baea1b05448bba62'
SAMPLE_OFFSETS=[0x17176,0x29d76,0x3c976]
SAMPLE_LENGTH=76800
CHIP_KEY=0x980f
FW_VERSION='FM-1_793'

def must(condition, message):
    if not condition: raise ValueError('STOP: '+message)

def sha(raw): return hashlib.sha256(raw).hexdigest()

def crc16(raw): return binascii.crc_hqx(raw,0)

def xor_lfsr(data,seed):
    out=bytearray(data)
    for i,b in enumerate(out):
        out[i]=b^(seed&255)
        seed=((seed<<1)^(0x1021 if seed&0x8000 else 0))&0xffff
    return bytes(out)

def parse_ufw(raw):
    must(len(raw)>=960+0x400,'FWSC truncated before UFW header')
    marks=[raw[i*48+47] for i in range(20)]
    ver=''.join(chr((m-i-1)&255) for i,m in enumerate(marks) if m!=0x7d)
    must(ver==FW_VERSION,'FWSC product identity is not FM-1_793')
    logical=b''.join(raw[i*48:i*48+47] for i in range(20))+raw[960:]
    hdr=xor_lfsr(logical[:64],0xffff)
    must(crc16(hdr[2:])==struct.unpack_from('<H',hdr)[0], 'UFW header CRC')
    must(hdr[16:22]==b'AC791N','UFW target chip mismatch')
    total,n=struct.unpack_from('<IH',hdr,4)
    must(total==len(logical),'UFW total length mismatch')
    must(n==8,'Unexpected UFW entry count')
    must(0x40+n*80<=len(logical),'UFW entry list bounds')
    entries_cipher=logical[0x40:0x40+n*80]
    must(crc16(entries_cipher)==struct.unpack_from('<H',hdr,2)[0],'UFW entry-list CRC')
    entries=[]
    for i in range(n):
        e=xor_lfsr(entries_cipher[i*80:(i+1)*80],0xffff)
        typ,index,datacrc,res,offset,length,claimed=struct.unpack_from('<HHHHIII',e)
        name=e[64:80].split(b'\0')[0].decode('ascii',errors='replace')
        must(index==i,'UFW entry index mismatch')
        must(0<=offset<=len(logical) and 0<=length<=len(logical)-offset,'UFW entry bounds')
        entries.append(dict(typ=typ,index=i,data_crc=datacrc,offset=offset,length=length,
                            name=name,raw=logical[offset:offset+length]))
    must(entries[0]['typ']==0 and entries[0]['name']=='flash.bin','UFW flash.bin entry missing')
    flash_e=entries[0]
    must(crc16(flash_e['raw'])==flash_e['data_crc'],'UFW flash.bin data CRC mismatch')
    must(len(flash_e['raw'])==0x93000,'Unexpected firmware carried flash extent (0x93000 expected)')
    # Independently check unencrypted OTA/tail CRCs (others have distinct encryption/encoding).
    for name in ('ota.bin','tail.bin'):
        e=next((e for e in entries if e['name']==name),None)
        must(e is not None and crc16(e['raw'])==e['data_crc'],'UFW '+name+' CRC failure')
    return ver,logical,entries

def decrypt_app_area(flash):
    must(len(flash)==0x93000,'Unexpected flash length')
    dec=bytearray(flash)
    for off in range(0x4000,len(flash),32):
        dec[off:off+32]=xor_lfsr(flash[off:off+32],CHIP_KEY^((off-0x4000)>>2))
    return bytes(dec)

def jlfs_entry(decrypted,off):
    e=decrypted[off:off+32]
    must(len(e)==32,'Truncated JLFS entry')
    headcrc,datacrc,doff,dlen,attr=struct.unpack_from('<HHIIB',e)
    must(crc16(e[2:])==headcrc, f'JLFS header CRC mismatch at 0x{off:X}')
    name=e[16:32].split(b'\0')[0].decode('ascii',errors='replace')
    return dict(name=name,data_crc=datacrc,offset=doff,length=dlen,attr=attr)

def run_negative_controls(raw):
    # Parse-only in-memory corruption cases. Do NOT write an altered FWSC.
    checks=[('product marker',47), ('UFW header',0),
            ('encrypted UFW entry list',100), ('flash.bin payload',0x500)]
    for label,index in checks:
        altered=bytearray(raw)
        altered[index]^=0x01
        try:
            parse_ufw(bytes(altered))
        except ValueError:
            pass
        else:
            raise ValueError('STOP: mutation not detected at '+label)
    return len(checks)

def audit(raw,compiled):
    must(sha(raw)==FWSC_SHA,'FM-1_793 FWSC SHA-256 differs from pinned build')
    must(sha(compiled)==BIN_SHA,'Compiled BIN SHA-256 differs from pinned build')
    mutation_count=run_negative_controls(raw)
    version,logical,entries=parse_ufw(raw)
    flash=entries[0]['raw']
    d=decrypt_app_area(flash)
    top=jlfs_entry(d,0x4000)
    app_e=jlfs_entry(d,0x4020)
    cfg_e=jlfs_entry(d,0x4040)
    vm_e=jlfs_entry(d,0x4060)
    must((top['name'],app_e['name'],cfg_e['name'],vm_e['name'])==
         ('app_area_head','app.bin','cfg_tool.bin','VM'), 'JLFS directory names')
    must(app_e['offset']==0x120 and app_e['length']==0x8dfbc,'JLFS app.bin geometry changed')
    start=0x4000+app_e['offset']
    app=d[start:start+app_e['length']]
    must(len(app)==app_e['length'],'JLFS app.bin extends beyond flash')
    must(crc16(app)==app_e['data_crc'],'JLFS decrypted app.bin CRC failure')
    must(app[:32]==compiled[:32],'Packaged decrypted app header differs from compiled')
    must(len(compiled)<=len(app) and app[len(compiled):]==b'\xff'*(len(app)-len(compiled)),
         'Reported linked application free tail is not all FF')
    must(len(app)-len(compiled)==17580,'Free tail size differs from 17,580 bytes')
    must(cfg_e['length']==0x17f,'cfg_tool.bin length unexpected')
    cfg=d[0x4000+cfg_e['offset']:0x4000+cfg_e['offset']+cfg_e['length']]
    must(len(cfg)==cfg_e['length'] and crc16(cfg)==cfg_e['data_crc'],
         'JLFS cfg_tool.bin CRC failure')
    # VM entry is a descriptor of an area that is NOT part of the firmware file.
    must(vm_e['offset']==0x93000 and vm_e['length']==0x56000,
         'VM descriptor not the expected 0x93000..0xE8FFF')
    must(len(flash)==0x93000,'UFW flash.bin must stop immediately before VM')
    a,b,c=SAMPLE_OFFSETS
    must(b==a+SAMPLE_LENGTH and c==b+SAMPLE_LENGTH,'Audio offsets not contiguous')
    bank=app[a:c+SAMPLE_LENGTH]
    must(sha(bank)==BANK_SHA,'Final packaged A/B/C bank digest does not match expected samples')
    must(all(len(app[off:off+SAMPLE_LENGTH])==SAMPLE_LENGTH for off in SAMPLE_OFFSETS),
         'Sample outside packaged app')
    lo,hi=a,c+SAMPLE_LENGTH
    different=[i for i in range(len(compiled)) if i<lo or i>=hi if compiled[i]!=app[i]]
    # Recognise the exact historical packager changes, not an open-ended difference mask.
    expected_identity_patches={0x80a86: (ord('9'),ord('7')),
                               0x80a88: (ord('4'),ord('3')),
                               0x81555: (ord('9'),ord('7')),
                               0x81557: (ord('4'),ord('3'))}
    caption_start=0x8109c
    caption=b'POLY 6 NOTES'
    expected_caption_patches={caption_start+i:(old,0) for i,old in enumerate(caption)}
    expected_delta={**expected_identity_patches,**expected_caption_patches}
    must(different==sorted(expected_delta),
         'Unrecognised compiled-to-packaged non-audio byte positions')
    must(all(compiled[off]==old and app[off]==new
             for off,(old,new) in expected_delta.items()),
         'Unrecognised compiled-to-packaged non-audio byte changes')
    audio_phys_start=start+a
    audio_phys_end=start+hi  # exclusive
    erase_start=audio_phys_start & ~4095
    erase_end=(audio_phys_end+4095)&~4095
    left=d[erase_start:audio_phys_start]
    right=d[audio_phys_end:erase_end]
    must(bool(left) and bool(right),'No neighbouring bytes in sample-sector edges?')
    must(any(x!=255 for x in left) and any(x!=255 for x in right),
         'Unexpected all-FF neighbouring sample-sector edges')
    # The VM window is 0x93000..0xE8FFF; A0000..A3FFF falls inside it.
    vm_start=vm_e['offset']
    vm_end=vm_start+vm_e['length']
    must(vm_start==0x93000 and vm_end==0xe9000,
         'Unexpected manufacturer VM range')
    must(vm_start<=0xa0000 and 0xa4000<=vm_end,'Project journal not inside VM?')
    lines=[
        'STAGE AJ — FINAL PACKAGED FM-1_793 INDEPENDENT FWSC DECODE',
        'RESULT: PASS — packaged image and original A/B/C bank authenticated',
        'WRITE / FLASH APPROVAL: NO — OEM VM collision and no owned audio partition',
        '',
        f'FWSC product identity: {version}',
        f'FWSC SHA-256: {sha(raw)}',
        f'Logical package bytes: {len(logical)}',
        f'UFW target AC791N: PASS; header CRC: PASS; list CRC: PASS; flash.bin CRC: PASS',
        f'UFW parser in-memory mutation rejection controls: {mutation_count}/{mutation_count} PASS',
        f'flash.bin carried region: 0x00000..0x{len(flash)-1:05X} ({len(flash)} bytes)',
        f'flash.bin SHA-256: {sha(flash)}',
        f'JLFS app.bin physical location: 0x{start:05X}',
        f'JLFS app.bin allocated bytes: {len(app)}',
        f'JLFS app.bin payload CRC-16/XMODEM: PASS (0x{app_e["data_crc"]:04X})',
        f'JLFS cfg_tool.bin CRC-16/XMODEM: PASS (0x{cfg_e["data_crc"]:04X})',
        f'Compiled application payload bytes: {len(compiled)}',
        f'Verified app FF tail: {len(app)-len(compiled)} bytes',
        f'Final packaged app.bin SHA-256: {sha(app)}',
        f'Final packaged A/B/C bank SHA-256: {sha(bank)}',
        f'Expected A/B/C bank SHA-256: {BANK_SHA} — MATCH',
        '',
        'A/B/C PAYLOADS (0x offsets are in the decoded app.bin, not independent flash partitions)',
    ]
    for channel,offset in zip('ABC',SAMPLE_OFFSETS):
        s=app[offset:offset+SAMPLE_LENGTH]
        lines.append(f'  {channel}: app offset 0x{offset:X}, {len(s)} bytes, SHA-256 {sha(s)}')
    lines += [
        '',
        f'Compiled -> packaged differences outside A/B/C bank: {len(different)} byte positions',
        '  Positions (exact value-checked): '+', '.join(f'0x{x:X}' for x in different),
        '  4 identity digits: FM-1_994 -> FM-1_793 in two embedded captions',
        '  12 bytes: compiled POLY 6 NOTES caption -> 12 NUL bytes in package',
        '  These changes match the pinned historical packager; no further changes found.',
        f'Carried sample physical flash range (nominal): 0x{audio_phys_start:05X}..0x{audio_phys_end-1:05X}',
        f'Erase sectors touching bank: 0x{erase_start:05X}..0x{erase_end-1:05X}',
        f'Other data in first/last touched sectors: {len(left)} + {len(right)} bytes',
        f'Non-FF neighbouring bytes: {sum(x!=255 for x in left)} + {sum(x!=255 for x in right)}',
        '',
        'FLASH OWNERSHIP (decoded JLFS descriptor; not physical-device readback)',
        f'  Firmware package carries flash up to 0x{len(flash)-1:05X}',
        f'  Manufacturer VM descriptor: 0x{vm_start:05X}..0x{vm_end-1:05X}',
        '  Experimental B-Boy journal: 0xA0000..0xA3FFF => INSIDE MANUFACTURER VM',
        '  No verified sector-aligned independent replaceable-audio region.',
        '  The FF tail is part of the allocated app.bin; NOT a writable audio partition.',
        '',
        'LIMITATIONS / NEXT GATE',
        '- Decoder validated the exact pinned packaged image offline, not the physical FM-1 contents.',
        '- The 16 known non-audio packaging changes were individually value-checked; UI effect untested.',
        '- A/B/C samples share erase sectors with non-FF, non-sample application data.',
        '- Flash/VM/BTIF/USR/key_mac ownership and updater preservation require hardware/SDK proof.',
        '- Project journal must be disabled or moved to independently owned storage before installation.',
        '- No flash-write API, hardware access, audio playback or updater action was run.',
        'VERDICT: HOLD — DO NOT FLASH FM-1_793 OR ENABLE STORAGE WRITES.',
    ]
    return '\n'.join(lines)+'\n'

def selftest():
    assert crc16(b'123456789')==0x31c3
    assert xor_lfsr(xor_lfsr(b'HELLO'*7,0x980f),0x980f)==b'HELLO'*7
    assert len(b''.join(bytes([i])*47 for i in range(20)))==940
    return '3/3 internal parser primitives passed'

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--bundle',required=True,type=Path)
    p.add_argument('--out',required=True,type=Path)
    args=p.parse_args()
    try:
        must(args.out.resolve()!=args.bundle.resolve(),'output path aliases input')
        print('Self-tests:',selftest())
        with zipfile.ZipFile(args.bundle,'r') as z:
            names=z.namelist()
            must(len(names)==len(set(names)),'Duplicate ZIP member')
            must(not any(Path(n).is_absolute() or '..' in Path(n).parts for n in names),
                 'Dangerous ZIP member path')
            must(all(i.file_size<=6_000_000 for i in z.infolist()),'Oversized ZIP member')
            must(z.testzip() is None,'ZIP CRC mismatch')
            must(FWSC in names and BIN in names,'Required FWSC/BIN missing')
            raw=z.read(FWSC); compiled=z.read(BIN)
        msg=audit(raw,compiled)
        args.out.parent.mkdir(parents=True,exist_ok=True)
        args.out.write_text(msg,encoding='utf-8')
        print(msg)
        return 0
    except Exception as ex:
        msg='STAGE AJ — STOP / INCOMPLETE\n'+str(ex)+'\nFLASH APPROVAL: NO\n'
        args.out.parent.mkdir(parents=True,exist_ok=True)
        args.out.write_text(msg,encoding='utf-8')
        print(msg,file=sys.stderr)
        return 2

if __name__=='__main__':sys.exit(main())
