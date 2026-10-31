#!/usr/bin/env python3
"""Read-only provenance scan of full 1MiB FM-1 flash backups.

Never writes to source files or to USB hardware. One authenticated old full
flash backup is NOT evidence that flash is currently blank; a FRESH readback
and explicit migration plan are required before project-sector ownership.
"""
from __future__ import annotations
import argparse,hashlib,json,struct,datetime
from pathlib import Path
START=0x97000
END=0x9B000
LEGACY_START=0xA0000
LEGACY_END=0xA4000
SECTOR=4096
FELU=int.from_bytes(b'FELU','little')
OLD_SHA='9bacab62d5de88547ab6e5b8082084b448886edafd2e8fe4559dbe97de88c1bd'

def sha(blob):return hashlib.sha256(blob).hexdigest()
def classify(data,off):
    block=data[off:off+SECTOR]
    if len(block)!=SECTOR:raise ValueError('Truncated sector')
    summary={'offset':hex(off),'sha256':sha(block),'kind':'FOREIGN_OR_UNKNOWN', 'erased':False}
    if block==bytes([255])*SECTOR:
        summary.update(kind='BLANK',erased=True);return summary
    if block[:4]==b'BBJP':
        summary['kind']='BBOY_JOURNAL_OR_TORN';summary['generation_candidate']=int.from_bytes(block[12:16],'little')
        return summary
    if int.from_bytes(block[:4],'little')==FELU:
        summary['kind']='SLOOP_STORAGE_OR_TORN';summary['native_type_candidate']=int.from_bytes(block[4:6],'little')
        summary['native_slot_candidate']=int.from_bytes(block[6:8],'little')
        return summary
    return summary

def scan(data):
    if len(data)!=1048576:raise ValueError('Expected exact 1MiB full flash backup; firmware .fwsc is not a full flash dump')
    slots=[classify(data,off) for off in range(START,END,SECTOR)]
    legacy=[classify(data,off) for off in range(LEGACY_START,LEGACY_END,SECTOR)]
    return {'candidate_project_sectors':slots,'legacy_project_or_sample_sectors':legacy,
            'project_regions':{'sloop_project0':'0x97000..0x98FFF','sloop_project1':'0x99000..0x9AFFF',
              'historical_bboy_journal':'0xA0000..0xA3FFF',
              'native_sloop_projects_2_3':'0x9B000..0x9EFFF','sloop_autosave':'0x9F000 and 0xFE000'},
            'candidate_all_four_blank':all(q['erased'] for q in slots),
            'conclusion':'NO WRITE AUTHORISATION: even blank sectors require fresh proof, owner migration approval, and an audited hardware adapter'}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    home=Path.home()/'Documents/FM1 B-Boy/Full Flash Backup'
    p.add_argument('--first',type=Path,default=home/'flash-read-1.bin')
    p.add_argument('--second',type=Path,default=home/'flash-read-2.bin')
    p.add_argument('--output',type=Path,default=Path('hardware/ac791n/build/stagebd/StageBD_Storage_Inventory.json'))
    a=p.parse_args()
    first=a.first.expanduser().resolve();second=a.second.expanduser().resolve()
    if first==second:raise SystemExit('STOP: two distinct backup files required')
    for f in (first,second):
        if not f.is_file() or f.is_symlink():raise SystemExit('STOP: backup missing or symlinked: '+str(f))
    data=first.read_bytes();other=second.read_bytes()
    if data!=other:raise SystemExit('STOP: 1MiB readbacks differ; do not trust flash inventory')
    result=scan(data)
    result.update(result='READ ONLY / TWO MATCHING FULL FLASH BACKUPS',sha256=sha(data),
                  historical_known_full_flash_sha_match=sha(data)==OLD_SHA,
                  backup_a=str(first),backup_b=str(second),
                  inventory_date_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  warning='An older dump cannot prove CURRENT flash occupancy. No sector has been allocated or erased.')
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
