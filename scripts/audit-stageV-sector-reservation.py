#!/usr/bin/env python3
"""READ ONLY: independent physical-sector audit of candidate Stage V 16KiB range.
Two pinned 1MiB FM-1 backups, identical SHA256 required, no hardware writes.
A blank candidate is NOT allocation or OTA retention authorisation.
"""
from pathlib import Path
import argparse, hashlib, sys
SIZE=0x100000
PIN='9bacab62d5de88547ab6e5b8082084b448886edafd2e8fe4559dbe97de88c1bd'
BASE=0xA0000;END=0xA4000;SECTOR=4096
DEFAULT=Path.home()/'Documents/FM1 B-Boy/Full Flash Backup'
REPORT=Path('hardware/ac791n/build/StageV_Proposed_Sectors_ReadOnly_Audit.txt')
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--read1',type=Path,default=DEFAULT/'flash-read-1.bin')
    ap.add_argument('--read2',type=Path,default=DEFAULT/'flash-read-2.bin')
    ap.add_argument('--out',type=Path,default=REPORT)
    opt=ap.parse_args()
    a=opt.read1.expanduser().read_bytes();b=opt.read2.expanduser().read_bytes()
    if len(a)!=SIZE or len(b)!=SIZE or a!=b or hashlib.sha256(a).hexdigest()!=PIN:
        raise ValueError('STOP: two byte-identical, SHA-pinned, 1MiB Stage M physical backups required')
    lines=['B-BOY STAGE V — PROPOSED PROJECT SECTOR READ-ONLY AUDIT',
       'Device verified against both Stage M copies and pinned SHA256.',
       'No physical flash writes, data, contents or secrets exported.',
       'Proposed B-Boy slots: 0xA0000-0xA1FFF (A); 0xA2000-0xA3FFF (B).',
       'All inside previously manufacturer-owned VM region 0x93000-0xE9000.']
    good=True
    for p in range(BASE,END,SECTOR):
        occ=sum(x!=0xff for x in a[p:p+SECTOR]);good &= occ==0
        lines.append(f'Candidate sector 0x{p:05X}-0x{p+SECTOR-1:05X}: non-FF={occ} / 4096'+(' [BLANK]' if occ==0 else ' [BLOCK]'))
    lines.extend(['', 'RESULT: '+('ALL FOUR CANDIDATE SECTORS BLANK IN PINNED BACKUP' if good else 'STOP: NONBLANK SECTOR; NO ERASE APPROVAL'),
       'IMPORTANT: blank does not prove ownership, safe writes or update preservation.',
       'SLOOP/Felucca use nearby area for application data, but not proof of B-Boy allocation.',
       'FM-1_789 is an EXPERIMENTAL WRITE-CAPABLE REVIEW CANDIDATE; not installed.',
       'Blank sectors do NOT prove collision freedom with OEM VM or preservation by future updates.',
       'NO INSTALL APPROVAL: review final FWSC first, maintain independent recovery copy.'])
    opt.out.parent.mkdir(parents=True,exist_ok=True);opt.out.write_text('\n'.join(lines)+'\n')
    print('\n'.join(lines));print('UPLOAD REPORT:',opt.out)
    return 0 if good else 2
if __name__=='__main__':
 try:sys.exit(main())
 except (ValueError,OSError) as exc:print(str(exc),file=sys.stderr);sys.exit(2)
