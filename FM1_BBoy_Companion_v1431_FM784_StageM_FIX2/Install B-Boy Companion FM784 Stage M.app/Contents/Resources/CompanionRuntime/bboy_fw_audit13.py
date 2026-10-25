"""Independent read-only FWSC auditor for B-Boy Companion v0.13.
No imports from builder/formatter. No USB access, writes, or firmware modification.
"""
from __future__ import annotations
import binascii, hashlib, struct, zlib

def h(data):return hashlib.sha256(data).hexdigest()
def crc(data):return binascii.crc_hqx(data,0)
def crypt(data,seed):
    out=bytearray();state=seed
    for byte in data:
        out.append(byte^(state&255))
        msb=bool(state&0x8000)
        state=(state<<1)&65535
        if msb:state^=0x1021
    return bytes(out)
def sfc(encoded):
    data=bytearray()
    for i in range(0,len(encoded),32):data.extend(crypt(encoded[i:i+32],0x980f^(i//4)))
    return bytes(data)
def check(ok,message,checks):
    if not ok:raise ValueError('INDEPENDENT AUDIT FAILED: '+message)
    checks.append(message)

def parse(raw,identity,checks,name):
    x=lambda cond,msg:check(cond,name+': '+msg,checks)
    x(len(raw)==699956,'exact FWSC length')
    expected=bytes((ord(identity[k])+k+1)&255 if k<len(identity) else 0x7d for k in range(20))
    x(bytes(raw[47+48*k] for k in range(20))==expected,'installer wrapper identity '+identity)
    clear=b''.join(raw[k*48:k*48+47] for k in range(20))+raw[960:]
    x(len(clear)==699936,'logical FWSC size')
    hd=crypt(clear[:64],0xffff)
    hc,tc,_,n,_,_,chip=struct.unpack('<HHIHHI48s',hd)
    x(n==8 and chip.split(b'\0',1)[0]==b'AC791N','chip and member count')
    x(crc(hd[2:])==hc,'header CRC16')
    x(crc(clear[64:64+n*80])==tc,'table CRC16')
    members={}; intervals=[]
    for i in range(n):
        row=crypt(clear[64+i*80:64+(i+1)*80],0xffff)
        _,_,stored,_,offset,length,_,_,nm=struct.unpack('<HHHHIII44s16s',row)
        nm=nm.split(b'\0',1)[0].decode('ascii')
        x(nm not in members,'unique outer member '+nm)
        x(offset>=64+80*n and offset+length<=len(clear),'member bounds '+nm)
        x(all(offset+length<=a or b<=offset for a,b in intervals),'member nonoverlap '+nm)
        intervals.append((offset,offset+length))
        body=clear[offset:offset+length]
        if nm in ('flash.bin','info.log','ota.bin','tail.bin'):x(crc(body)==stored,'member CRC '+nm)
        members[nm]={'payload':body,'offset':offset,'length':length,'row':row}
    x(set(members)=={'flash.bin','info.log','USR','isd_config.ini','ota.bin','script.ver','blimit.bin','tail.bin'},'exact protected outer layout')
    flash=members['flash.bin']['payload']
    x(len(flash)==0x93000,'flash.bin ends before manufacturer VM storage')
    area=sfc(flash[0x4000:0x93000])
    x(len(area)==0x8f000,'inner SFC bytes')
    jlfs=[]
    for i in range(7):
        row=area[i*32:(i+1)*32]
        x(crc(row[2:])==struct.unpack_from('<H',row)[0],'JLFS directory CRC '+str(i))
        data_crc,offset,length,flags,_,_,nm=struct.unpack_from('<HIIBBH16s',row,2)
        jlfs.append({'raw':row,'name':nm.split(b'\0',1)[0].decode('ascii'),'offset':offset,'length':length,'crc':data_crc,'flags':flags})
    x([r['name'] for r in jlfs]==['app_area_head','app.bin','cfg_tool.bin','VM','PRCT','BTIF','USR'],'JLFS owner/partition map')
    x(jlfs[0]['length']==0x8e25b and jlfs[1]['offset']==0x120 and jlfs[1]['length']==0x8dfbc,'JLFS app slot geometry')
    x(jlfs[3]['offset']==0x93000 and jlfs[3]['length']==0x56000,'manufacturer VM metadata reserved')
    x(jlfs[1]['crc']==crc(area[0x120:0x120+0x8dfbc]),'linked app CRC')
    x(jlfs[0]['crc']==crc(area[32:0x8e25b]),'app-area CRC')
    app=area[0x120:0x120+0x8dfbc]
    x(app[:4]==bytes.fromhex('04818000'),'app code entry signature')
    x(app.count(identity.encode())==2,'two correct linked firmware version labels')
    return {'members':members,'flash':flash,'area':area,'jlfs':jlfs,'app':app,'raw':raw}

def verify(reference,candidate,bank,manifest,original_id,new_id,pin_sha):
    checks=[];x=lambda cond,msg:check(cond,msg,checks)
    x(h(reference)==pin_sha,'hardware-tested reference SHA256 exactly pinned')
    x(original_id=='FM-1_996','expected trusted baseline firmware identity')
    x(new_id in ('FM-1_997','FM-1_998','FM-1_999'),'target version inside validated fixed-length range')
    x(len(bank)==230400 and h(bank)==manifest['sha256'],'prepared bank size/SHA256')
    x(manifest.get('flashable') is False and manifest['format']=='BBOY_PREP_BANK_V1','source is explicitly nonflashable prepared bank')
    old=parse(reference,original_id,checks,'PINNED')
    new=parse(candidate,new_id,checks,'OUTPUT')
    x(h(reference)!=h(candidate),'firmware output differs from reference')
    x(len(reference)==len(candidate),'identical FWSC total footprint')
    x(old['members'].keys()==new['members'].keys(),'outer FWSC member order unchanged')
    for key in old['members']:
        o=old['members'][key];n=new['members'][key]
        x((o['offset'],o['length'])==(n['offset'],n['length']),'outer offset/length protected '+key)
        if key!='flash.bin':
            x(o['payload']==n['payload'],'protected recovery/vendor outer file '+key)
            x(o['row']==n['row'],'protected recovery/vendor directory '+key)
    x(old['flash'][:0x4000]==new['flash'][:0x4000],'bootloader and physical head unchanged')
    x(old['flash'][0x93000:]==new['flash'][0x93000:],'outside firmware footprint unchanged')
    for i in range(7):
        p=old['jlfs'][i];q=new['jlfs'][i]
        x((p['name'],p['offset'],p['length'],p['flags'])==(q['name'],q['offset'],q['length'],q['flags']),'JLFS layout/ownership entry '+str(i))
        if i>=2:x(p['raw']==q['raw'],'manufacturer partition descriptor '+p['name']+' untouched')
    aa=old['app'];bb=new['app'];allowed=bytearray(len(aa));bank_old=[]
    for j,k in enumerate('ABC'):
        loc={'A':0x45007,'B':0x57c07,'C':0x6a807}[k]
        part=bank[j*76800:(j+1)*76800]
        x(bb[loc:loc+76800]==part,'ROM bank '+k+' exact decoded playback bytes')
        x(manifest['slots'][k]['sha256']==h(part),'ROM bank '+k+' manifest checksum')
        x(manifest['slots'][k]['crc32']==f'{zlib.crc32(part)&0xffffffff:08x}','ROM bank '+k+' manifest CRC32')
        bank_old.append(aa[loc:loc+76800])
        allowed[loc:loc+76800]=b'\x01'*76800
    x(h(b''.join(bank_old))!=h(bank),'bank changed since FM-1_996')
    x(aa[:4]==bb[:4],'linked app entry point unchanged')
    sites=[i for i in range(len(aa)-7) if aa[i:i+8]==original_id.encode()]
    x(sites==[0x7dae5,0x7e432],'exact approved linked version positions')
    for site in sites:
        x(bb[site:site+8]==new_id.encode(),'linked ID replaced at '+hex(site))
        allowed[site+7]=1
    changed=[i for i,(a,b) in enumerate(zip(aa,bb)) if a!=b]
    x(all(allowed[i] for i in changed),'zero executable/audio deltas outside ROM slots and two version characters')
    x(len([i for i in changed if all(not (p<=i<p+76800) for p in (0x45007,0x57c07,0x6a807))])==2,'exactly two linked identity byte changes outside audio')
    a0=old['area'];a1=new['area'];allow_area=bytearray(len(a0));allow_area[:64]=b'\x01'*64
    allow_area[0x120:0x120+len(allowed)]=allowed
    x(all(q==r or allow_area[i] for i,(q,r) in enumerate(zip(a0,a1))),'decrypted firmware changes only JLFS CRCs, samples, version')
    x(a0[64:0x120]==a1[64:0x120],'JLFS padding directory unchanged')
    x(a0[0x120+len(aa):]==a1[0x120+len(bb):],'app tail and reserved bytes unchanged')
    x(h(b''.join(bb[x:x+76800] for x in (0x45007,0x57c07,0x6a807)))==h(bank),'complete bank reconstructed from firmware exact SHA256')
    return checks
