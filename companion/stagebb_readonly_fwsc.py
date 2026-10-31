#!/usr/bin/env python3
"""Strict, OFFLINE-ONLY decoder for authenticated FM-1_803 reference firmware.
Never connects to, reads or modifies a physical device.
"""
import binascii,struct,hashlib

FLASH=0x93000
KEY=0x980f

def sha(b):return hashlib.sha256(b).hexdigest()
def crc(b):return binascii.crc_hqx(b,0)
def require(ok,msg):
 if not ok:raise ValueError('STOP Stage AY firmware format: '+msg)

def crypt(raw,seed):
 result=bytearray(raw)
 for i,b in enumerate(result):
  result[i]=b^(seed&255)
  seed=((seed<<1)^(0x1021 if seed&0x8000 else 0))&0xffff
 return bytes(result)

def parse(fw,version):
 require(len(fw)>=1600,'truncated firmware')
 markers=[fw[i*48+47] for i in range(20)]
 name=''.join(chr((v-i-1)&255) for i,v in enumerate(markers) if v!=0x7d)
 require(name==version,'product identity mismatch: '+repr(name))
 logical=b''.join(fw[i*48:i*48+47] for i in range(20))+fw[960:]
 h=crypt(logical[:64],0xffff)
 require(crc(h[2:])==struct.unpack_from('<H',h)[0],'UFW header CRC')
 require(h[16:22]==b'AC791N','target chip not AC791N')
 total,n=struct.unpack_from('<IH',h,4)
 require(total==len(logical) and n==8,'UFW header geometry')
 protected=logical[64:64+80*n]
 require(crc(protected)==struct.unpack_from('<H',h,2)[0],'UFW list CRC')
 rows=[]
 for i in range(n):
  r=crypt(protected[i*80:(i+1)*80],0xffff)
  typ,index,dcrc,_,off,size,_=struct.unpack_from('<HHHHIII',r)
  name=r[64:80].split(b'\0')[0].decode('ascii')
  require(index==i and off+size<=len(logical),'entry bounds')
  data=logical[off:off+size]
  if i==0 or name in ('ota.bin','tail.bin'):
   require(crc(data)==dcrc,'UFW '+name+' CRC')
  rows.append({'name':name,'type':typ,'offset':off,'length':size,'crc':dcrc,'raw':data})
 require(rows[0]['name']=='flash.bin' and rows[0]['length']==FLASH,'flash member shape')
 return logical,rows

def decrypt_flash(raw):
 require(len(raw)==FLASH,'encrypted flash bounds')
 plain=bytearray(raw)
 for pos in range(0x4000,FLASH,32):
  plain[pos:pos+32]=crypt(raw[pos:pos+32],KEY^((pos-0x4000)>>2))
 return bytes(plain)
