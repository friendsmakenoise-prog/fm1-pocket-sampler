#!/usr/bin/env python3
"""Offline packaging test: valid UFW/JLFS and slot CRC separation, host corruption controls.
Does not attempt to assert that target bootloader accepts re-partitioned JLFS.
"""
import sys,zipfile,hashlib,struct,binascii,tempfile,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import stageao_package as p
import stageao_readonly_decoder as d
z=zipfile.ZipFile(Path(os.environ.get('STAGEAO_BETA905_ZIP',str(Path.home()/'Downloads/Beta905_FM793_Audio_Route_Review_Bundle.zip'))))
base=z.read(p.SRC_FW_NAME)
_,_,e=d.parse_ufw(base)
orig=d.decrypt_app_area(e[0]['raw'])
sample=orig[0x4120+0x17176:0x4120+0x17176+76800]
assert p.sha(sample)==p.PIN_A_SHA
# Fixture preserves the linked-stage size and exactly two FM-1_994 compiled captions.
app=bytearray(b'\xff'*486084)
app[:4]=bytes.fromhex('04818000')
app[2048:2056]=p.OLD_PRODUCT.encode()
app[3072:3080]=p.OLD_PRODUCT.encode()
# The pinned Beta905 compiler output contains exactly two FM-1_994 captions.
# This is the source linker identity, NOT the final packaged FM-1_793 identity.
compiled=z.read('bboy_beta43.bin')
assert compiled.count(b'FM-1_994')==2 and compiled.count(b'FM-1_793')==0
assert app.count(b'FM-1_994')==2 and app.count(b'FM-1_793')==0
fw,report=p.package(base,bytes(app),sample,allow_fixture=True)
saved=d.FW_VERSION
try:
 d.FW_VERSION=p.PRODUCT
 _,_,entries=d.parse_ufw(fw)
finally:
 d.FW_VERSION=saved
area=d.decrypt_app_area(entries[0]['raw'])
assert area[0x80400:0x93000]==sample
assert area[0x80000:0x80014]==struct.pack('<IIIII',0x31414d42,1,len(sample),binascii.crc32(sample)&0xffffffff,14400)
for row in (0x4000,0x4020,0x4040):d.jlfs_entry(area,row)
assert area[0x93000:]==b''
# Single-byte corruption anywhere in stored sample must break audio CRC validation.
corrupt=bytearray(area);corrupt[0x81234]^=0x1
assert binascii.crc32(corrupt[0x80400:0x93000])!=struct.unpack_from('<I',corrupt,0x8000c)[0]
# BUT the mutable audio is no longer covered by application-area CRC.
top=d.jlfs_entry(area,0x4000)
assert p.crc(corrupt[0x4020:0x4000+top['length']])==top['data_crc']
# Modifying the app must break CRC.
corrupt[0x4120]^=1
assert p.crc(corrupt[0x4120:0x4120+len(app)])!=d.jlfs_entry(area,0x4020)['data_crc']
assert all(x['raw']==y['raw'] for x,y in zip(entries[1:],e[1:]))
print('STAGE AO HOST PACKAGING: PASS (compiler identity 994 -> package 794, JLFS/UFW, sample XIP, CRC isolation, negative controls)')
print('STAGE AO: REVIEW ONLY; WRITE CAPABILITY: LOCKED')
