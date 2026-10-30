#!/usr/bin/env python3
"""Independent, read-only-first JieLi UFW/JLFS decoder/encoder for Stage AY.

No hardware calls. Strict 0x93000-byte AC791N flash member and 8 UFW members.
Only encode when the caller explicitly supplies a byte-image and expected version.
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

def encrypt_flash(plain):
 require(len(plain)==FLASH,'plaintext flash bounds')
 encoded=bytearray(plain)
 for pos in range(0x4000,FLASH,32):
  encoded[pos:pos+32]=crypt(plain[pos:pos+32],KEY^((pos-0x4000)>>2))
 return bytes(encoded)

def jlfs(plain,pos):
 raw=plain[pos:pos+32];require(len(raw)==32,'JLFS truncated')
 require(crc(raw[2:])==struct.unpack_from('<H',raw)[0],'JLFS row header CRC')
 head,dc,off,size,attr=struct.unpack_from('<HHIIB',raw)
 return {'name':raw[16:32].split(b'\0')[0].decode('ascii'),
         'offset':off,'length':size,'data_crc':dc,'attr':attr}

def set_jlfs_crc(image,pos,data):
 row=bytearray(image[pos:pos+32]);require(len(row)==32,'JLFS rewrite bounds')
 struct.pack_into('<H',row,2,crc(data))
 struct.pack_into('<H',row,0,crc(row[2:]))
 image[pos:pos+32]=row

def rewrap(original,logical,newflash,version):
 require(len(newflash)==FLASH and len(version)==8,'rewrap geometry/identity')
 block=bytearray(logical)
 row=bytearray(crypt(block[64:144],0xffff))
 start,size=struct.unpack_from('<II',row,8)
 require(size==FLASH and start+size<=len(block),'flash member offset')
 block[start:start+size]=newflash
 struct.pack_into('<H',row,4,crc(newflash))
 block[64:144]=crypt(row,0xffff)
 head=bytearray(crypt(block[:64],0xffff))
 struct.pack_into('<H',head,2,crc(block[64:64+8*80]))
 struct.pack_into('<H',head,0,crc(head[2:]))
 block[:64]=crypt(head,0xffff)
 require(len(block)==len(logical),'UFW wrapper drift')
 fw=bytearray(original)
 for i in range(20):fw[i*48:i*48+47]=block[i*47:(i+1)*47]
 fw[960:]=block[940:]
 for i in range(20):
  fw[i*48+47]=(ord(version[i])+i+1)&255 if i<len(version) else 0x7d
 return bytes(fw)
