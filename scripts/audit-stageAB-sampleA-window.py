#!/usr/bin/env python3
"""READ ONLY: verify pinned historical 1MiB backup sample-A proposal window.
All 38 candidate 4K sectors are OEM VM-owned even if blank.
No access to FM-1 hardware, no writes, no private bytes exported.
"""
from pathlib import Path
import argparse,hashlib,stat,sys,tempfile
PIN='9bacab62d5de88547ab6e5b8082084b448886edafd2e8fe4559dbe97de88c1bd'
SIZE=0x100000
BASE=0xA4000
END=0xCA000
SECTOR=4096
DEFAULT=Path.home()/'Documents/FM1 B-Boy/Full Flash Backup'
REPORT=Path('hardware/ac791n/build/StageAB_SampleA_Proposed_Window_ReadOnly_Audit.txt')
def regular(p):
 p=Path(p).expanduser()
 if p.is_symlink() or not p.is_file() or not stat.S_ISREG(p.stat().st_mode):raise ValueError('Expected regular backup file: '+str(p))
 b=p.read_bytes()
 if len(b)!=SIZE or hashlib.sha256(b).hexdigest()!=PIN:raise ValueError('Backup is not exact pinned Stage M full-flash image: '+str(p))
 return b
def audit(a,b):
 if a!=b:raise ValueError('STOP: two physical backups disagree')
 results=[]
 for off in range(BASE,END,SECTOR):
  nonff=sum(x!=255 for x in a[off:off+SECTOR]);results.append((off,nonff))
 return results

def selftest():
 a=bytes([255])*SIZE
 assert len(audit(a,a))==38
 c=bytearray(a);c[BASE+1]=0
 assert sum(k!=0 for _,k in audit(c,c))==1
 try:audit(a,bytes(c))
 except ValueError:pass
 else:raise AssertionError('backup mismatch not blocked')
 print('PASS: Stage AB 38-sector bounds and occupancy/mismatch selftest')
def main():
 ap=argparse.ArgumentParser(description=__doc__)
 ap.add_argument('--self-test',action='store_true')
 ap.add_argument('--read1',type=Path,default=DEFAULT/'flash-read-1.bin')
 ap.add_argument('--read2',type=Path,default=DEFAULT/'flash-read-2.bin')
 ap.add_argument('--out',type=Path,default=REPORT)
 args=ap.parse_args()
 if args.self_test:selftest();return 0
 if args.read1.resolve()==args.read2.resolve():raise ValueError('STOP: distinct backup files required')
 data=regular(args.read1);pair=regular(args.read2)
 results=audit(data,pair)
 occupied=[(o,n) for o,n in results if n]
 lines=['STAGE AB — SAMPLE A SHADOW-STORAGE HISTORICAL READ-ONLY AUDIT',
 'Two byte-identical SHA-pinned full-flash backups from Stage M verified.',
 'Sample A proposed shadow slots: 0xA4000..0xB6FFF and 0xB7000..0xC9FFF.',
 'Total candidate size: 38 sectors = 155648 bytes. Two copies of 76800-byte audio + headers.',
 'Candidate range is INSIDE OEM VM 0x93000..0xE9000. NOT B-BOY-OWNED.',
 'Project journal at 0xA0000..0xA3FFF is OUTSIDE the candidate window.',
 'Proposed window inspected: '+str(len(results))+' sectors.',
 'Historical occupied sectors: '+str(len(occupied))+' / '+str(len(results)),
 'Historical non-FF bytes: '+str(sum(n for _,n in results)),]
 lines += [f'BLOCK: sector 0x{o:05X} has {n} non-FF bytes' for o,n in occupied]
 lines += ['RESULT: '+('HISTORICALLY BLANK — NOT OWNERSHIP OR WRITE APPROVAL' if not occupied else 'STOP — OCCUPIED CANDIDATE SECTORS'),
 'Physical FM-1_790 has ALREADY written its own project journal after the backup date.',
 'This is NOT a current whole-flash dump or runtime allocation proof.',
 'Stage AB firmware prototype is HOST ONLY. No sample writes are enabled.',
 'The ROM A/B/C samples and project SAVEs remain unchanged.']
 out=args.out.expanduser()
 if out.is_symlink():raise ValueError('STOP: output report path is a symlink')
 out.parent.mkdir(parents=True,exist_ok=True);out.write_text('\n'.join(lines)+'\n')
 print('\n'.join(lines));print('SAFE TEXT REPORT:',out)
 return 2 if occupied else 0
if __name__=='__main__':
 try:sys.exit(main())
 except (OSError,ValueError) as e:print('STOP: '+str(e),file=sys.stderr);sys.exit(2)
