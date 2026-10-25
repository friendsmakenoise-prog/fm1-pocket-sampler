#!/usr/bin/env python3
"""Independent READ-ONLY audit of sample-only candidate. No builder import."""
import argparse,hashlib,json,struct,sys,zlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import bboy_fw_audit13 as independent

BASE_SHA='c6bbeb284013c84bfb64686cd41b56525b25f5f6ac67532129c0ccd2a4fb2940'
OLD_BANK_SHA='d8ed3e70d3013e7c5b132129dbb260930f0fee1da9fc8f535105a8b4e841abb4'
BANK_OFF=0x48887
SLOT=76800
ID_SITES=[0x81404,0x81eb2]

def sha(x):return hashlib.sha256(x).hexdigest()

def verify(ref,new,bank,meta):
    ck=[]
    def yes(ok,msg):
        if not ok:raise RuntimeError('AUDIT STOP: '+msg)
        ck.append(msg)
    yes(sha(ref)==BASE_SHA,'pinned FM-1_773 reference firmware SHA')
    yes(len(bank)==3*SLOT and sha(bank)==meta.get('sha256'),'prepared bank size/SHA')
    yes(meta.get('flashable') is False and meta.get('format')=='BBOY_PREP_BANK_V1' and meta.get('track_order')=='ABC' and meta.get('rate_hz')==14400,'prepared bank attributes')
    a=independent.parse(ref,'FM-1_773',ck,'FM773')
    b=independent.parse(new,'FM-1_774',ck,'FM774')
    yes(len(ref)==len(new),'identical FWSC length')
    yes(a['members'].keys()==b['members'].keys(),'identical FWSC outer member list')
    for name in a['members']:
        x,y=a['members'][name],b['members'][name]
        yes((x['offset'],x['length'])==(y['offset'],y['length']),'member geometry '+name)
        if name!='flash.bin':
            yes(x['payload']==y['payload'] and x['row']==y['row'],'protected outer member '+name)
    yes(a['flash'][:0x4000]==b['flash'][:0x4000],'complete bootloader preserved')
    yes(a['flash'][0x93000:]==b['flash'][0x93000:],'no modification beyond firmware application flash area')
    yes(a['jlfs'][0]['raw'][4:]==b['jlfs'][0]['raw'][4:],'app area JLFS metadata outside CRC preserved')
    yes(a['jlfs'][1]['raw'][4:]==b['jlfs'][1]['raw'][4:],'app entry JLFS metadata outside CRC preserved')
    for i in range(2,7):
        yes(a['jlfs'][i]['raw']==b['jlfs'][i]['raw'],'protected vendor JLFS '+a['jlfs'][i]['name'])
    before,after=a['app'],b['app']
    yes(sha(before[BANK_OFF:BANK_OFF+3*SLOT])==OLD_BANK_SHA,'known existing three-sample bank located at pinned offset')
    yes(before[BANK_OFF:BANK_OFF+3*SLOT]!=bank,'sample bank actually changes')
    yes(after[BANK_OFF:BANK_OFF+3*SLOT]==bank,'all sample bytes exactly installed')
    for i,ch in enumerate('ABC'):
        chunk=after[BANK_OFF+i*SLOT:BANK_OFF+(i+1)*SLOT]
        m=meta['slots'][ch]
        yes(sha(chunk)==m['sha256'] and f'{zlib.crc32(chunk)&0xffffffff:08x}'==m['crc32'],'individual slot '+ch+' SHA/CRC')
    def locations(app,identity):
        found=[];p=0
        while True:
            at=app.find(identity.encode(),p)
            if at<0:return found
            found.append(at);p=at+8
    yes(locations(before,'FM-1_773')==ID_SITES,'old linked firmware identities at expected two sites')
    yes(locations(after,'FM-1_774')==ID_SITES,'new linked firmware identities at same two sites')
    yes(after.count(b'FM-1_773')==0,'old linked identity completely removed')
    permitted=bytearray(len(before));permitted[BANK_OFF:BANK_OFF+3*SLOT]=b'\x01'*(3*SLOT)
    for loc in ID_SITES:
        yes(after[loc:loc+8]==b'FM-1_774','linked firmware ID '+hex(loc))
        permitted[loc:loc+8]=b'\x01'*8
    changes=[p for p,(x,y) in enumerate(zip(before,after)) if x!=y]
    yes(all(permitted[p] for p in changes),'zero changes outside three ROM banks and two version fields')
    yes(before[:BANK_OFF]==after[:BANK_OFF].replace(b'FM-1_774',b'FM-1_773'),'executable region preceding samples unchanged')
    yes(len(changes)>10000,'sample changes are materially present')
    region_changed=[p for p,(x,y) in enumerate(zip(a['area'],b['area'])) if x!=y]
    allowed=set(range(0,4))|set(range(32,36))
    allowed.update(range(0x120+BANK_OFF,0x120+BANK_OFF+3*SLOT))
    for site in ID_SITES:allowed.update(range(0x120+site,0x120+site+8))
    yes(all(p in allowed for p in region_changed),'no decrypted NOR-area changes outside bank/identity/CRC')
    yes(a['area'][64:0x120]==b['area'][64:0x120],'JLFS non-CRC directory content unchanged')
    yes(a['area'][0x120+len(before):]==b['area'][0x120+len(after):],'application pad and rest of flash unchanged')
    yes(before[:4]==after[:4] and before[:4]==bytes.fromhex('04818000'),'firmware entry bytes untouched')
    return ck

def main():
    pa=argparse.ArgumentParser();pa.add_argument('--base',type=Path,required=True);pa.add_argument('--candidate',type=Path,required=True);pa.add_argument('--bank',type=Path,required=True);pa.add_argument('--manifest',type=Path,required=True);pa.add_argument('--report',type=Path);o=pa.parse_args()
    bb=o.bank.read_bytes()
    checks=verify(o.base.read_bytes(),o.candidate.read_bytes(),bb,json.loads(o.manifest.read_text()))
    lines=['FM-1 B-BOY FM-1_774 CUSTOM SAMPLE-ONLY INDEPENDENT OFFLINE AUDIT',
      'RESULT: PASS — read-only structured FWSC/JLFS review and strict byte-change allowlist',
      'SOURCE: audited FM-1_773 dual-bus compressor; NO DSP recompilation',
      'BASE SHA256: '+sha(o.base.read_bytes()),'CANDIDATE SHA256: '+sha(o.candidate.read_bytes()),
      'NEW BANK SHA256: '+sha(bb),'Old bank SHA256: '+OLD_BANK_SHA,
      'Allowed decoded application changes: sample A/B/C 3x76800B, firmware identity FM-1_773 to FM-1_774 at two pinned addresses.',
      'Firmware checksums recalculated: app/area JLFS, outer member, FWSC header/table, wrapper identity.',
      'NO CHANGES: compressor, mixer, delay, beat repeat, transport, Project Sync executable, bootloader, vendor partitions, recovery.',
      'LIMITATION: physical M-UPGRADE and CPU/runtime behaviour NOT independently tested.',
      'Only update from confirmed FM-1_773 after project backup and preserving recovery build.',
      'CHECKS: '+str(len(checks))+' PASS'] + [f'PASS: {i}' for i in checks]
    print('\n'.join(lines[:14]))
    if o.report:o.report.write_text('\n'.join(lines)+'\n')

if __name__=='__main__':main()
