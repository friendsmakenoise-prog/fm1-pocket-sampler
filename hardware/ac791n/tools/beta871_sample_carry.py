"""Strict sample-bank carry-forward FM-1_774 -> newly LINKED FM-1_775.
Never alter executable code, identities, bootloader, or USB service.
No device IO. Throws on any unexpected geometry, identity or digest.
"""
from __future__ import annotations
import hashlib,struct
from pathlib import Path
import bboy_rom_format871 as fmt

REF_SHA='cc4753ce40f43002dbf5f7341b3e2e472c0a6b639db7a423cf16b8166df9a0de'
REF_BANK_SHA='98ca2c82ba5af4e4e2d2367a649a52fb511fc61951990087baea1b05448bba62'
OLD_BANK_SHA='d8ed3e70d3013e7c5b132129dbb260930f0fee1da9fc8f535105a8b4e841abb4'
SIZE=230400
REF_OFF=0x48887
SOURCE_ID='FM-1_775'

def sha(x):return hashlib.sha256(x).hexdigest()
def need(x,msg):
    if not x:raise ValueError('STOP: '+msg)

def parse(raw,identity):
    fmt.BASELINE_ID=identity
    return fmt.parse(fmt.unwrap(raw))

def move_bank(compiled:bytes,reference:bytes,signature:bytes)->tuple[bytes,dict]:
    need(sha(reference)==REF_SHA,'FM-1_774 custom sample reference is not pinned image')
    need(len(signature)==64,'unexpected linked legacy sample fingerprint size')
    ref_outer,ref_area,ref_jlfs,ref_app=parse(reference,'FM-1_774')
    bank=ref_app[REF_OFF:REF_OFF+SIZE]
    need(len(bank)==SIZE and sha(bank)==REF_BANK_SHA,'current A/B/C bank differs from pinned prepared samples')
    members,area,jlfs,app=parse(compiled,SOURCE_ID)
    # Don't accidentally inherit a new/unknown vendor bootloader or recovery image.
    need(members.keys()==ref_outer.keys(),'outer FWSC member list changed')
    need(members['flash.bin']['data'][:fmt.FLASH_START]==ref_outer['flash.bin']['data'][:fmt.FLASH_START],'protected boot differs')
    for name in members:
        if name!='flash.bin':need(members[name]['data']==ref_outer[name]['data'],'protected outer member differs: '+name)
    for i in range(2,7):need(jlfs[i][5]==ref_jlfs[i][5],'protected JLFS vendor descriptor changed')
    need(app.count(SOURCE_ID.encode())==2,'linked FM-1_775 product identity missing or duplicated')
    offset=app.find(signature)
    need(offset>=0 and app.find(signature,offset+1)==-1,'legacy sample fingerprint missing or ambiguous')
    need(abs(offset-REF_OFF)<=4096,'ROM bank moved unexpectedly far relative to 773')
    need(sha(app[offset:offset+SIZE])==OLD_BANK_SHA,'linked legacy three-bank digest changed')
    need(app[offset:offset+SIZE]!=bank,'sample carry-forward unexpectedly identical to legacy bank')
    before=bytes(area)
    beg=fmt.APP_START+offset
    area[beg:beg+SIZE]=bank
    fmt.update_row(area,32,fmt.crc(area[fmt.APP_START:fmt.APP_START+fmt.APP_SLOT]))
    fmt.update_row(area,0,fmt.crc(area[32:fmt.AREA_LENGTH]))
    m=members['flash.bin'];fl=bytearray(m['data']);fl[fmt.FLASH_START:fmt.FLASH_END]=fmt.sfc(area)
    logical=bytearray(fmt.unwrap(compiled))
    logical[m['offset']:m['offset']+len(fl)]=fl
    row=bytearray(m['row']);struct.pack_into('<H',row,4,fmt.crc(fl))
    logical[m['row_at']:m['row_at']+80]=fmt.crypt(row)
    hd=bytearray(fmt.crypt(logical[:64]));struct.pack_into('<H',hd,2,fmt.crc(logical[64:64+8*80]));struct.pack_into('<H',hd,0,fmt.crc(hd[2:]))
    logical[:64]=fmt.crypt(hd)
    fmt.BASELINE_ID=SOURCE_ID
    result=fmt.wrap(bytes(logical))
    members2,area2,jlfs2,app2=parse(result,SOURCE_ID)
    need(app2[offset:offset+SIZE]==bank,'sample bank firmware readback mismatch')
    need(app2[:offset]==app[:offset] and app2[offset+SIZE:]==app[offset+SIZE:],
         'executable, identity or other application bytes changed during rebank')
    need(members2.keys()==members.keys() and all(members2[n]['data']==members[n]['data'] for n in members if n!='flash.bin'),
         'outer member changed during sample replacement')
    need(members2['flash.bin']['data'][:fmt.FLASH_START]==members['flash.bin']['data'][:fmt.FLASH_START], 'UBOOT changed during sample replacement')
    for i in range(2,7):need(jlfs2[i][5]==jlfs[i][5],'JLFS vendor metadata changed during rebank')
    allowed=bytearray(len(area));allowed[0:4]=b'\x01'*4;allowed[32:36]=b'\x01'*4
    allowed[beg:beg+SIZE]=b'\x01'*SIZE
    need(all(a==b or permit for a,b,permit in zip(before,area2,allowed)),
         'decrypted flash change outside bank and JLFS CRC fields')
    return result,{'old_fw_sha':sha(compiled),'final_fw_sha':sha(result),'bank_sha':sha(bank),
                   'bank_offset':offset,'static_source_identity':SOURCE_ID,'bank_from':'FM-1_774'}
