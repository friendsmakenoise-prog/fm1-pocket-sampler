"""Strict *offline* verification of Beta698 read-only sector survey reports.

No device interaction. Scans establish contents on a past date, not ownership,
writability, sector endurance, or current state of a connected FM-1.
"""
from __future__ import annotations
from dataclasses import dataclass,asdict
from pathlib import Path
import re

PAGE_SIZE=256
PAGES_PER_SLOT=320
PAGE_COUNT=960
SECTORS=60
BASE=0xA0000
FF_HASH=0x06A34AC5
PAGE_RE=re.compile(r'^([012])\s+(\d{3})\s+(0x[\da-fA-F]+)\s+(\d+)\s+(\d+)\s+(0x[\da-fA-F]+)$')
SECTOR_RE=re.compile(r'^([012])\s+(\d{2})\s+(0x[\da-fA-F]+)\s+(ALL-FF|INCOMPLETE|NON-FF)\s+(\d+)/16\s+([\d?]+)\s+([\d?]+)$')


@dataclass(frozen=True)
class Survey:
    firmware:str
    utc:str
    pages_completed:int
    pages_total:int
    bytes_read:int
    all_ff:bool
    sectors_complete:int
    non_ff_bytes:int
    authorised_writable_bytes:int=0

    def evidence(self)->dict:
        d=asdict(self)
        d.pop('non_ff_bytes',None)  # non-FF counts can be provided separately
        d.pop('authorised_writable_bytes',None)
        return d


def parse_survey(text:str)->Survey:
    if len(text)>200_000:raise ValueError('Survey file unexpectedly large')
    rows=text.splitlines()
    if not rows or 'BETA 6.9.8' not in rows[0] or 'READ-ONLY VM PAGE SURVEY' not in rows[0]:
        raise ValueError('Not a Beta 6.9.8 page-survey report')
    firmware=re.search(r'FM-1_\d{3}',rows[0])
    date=re.search(r'^UTC: ([0-9T:+\-]+)$',text,re.M)
    counts=re.search(r'^Pages completed: (\d+)/(\d+) = (\d+)/(\d+) bytes$',text,re.M)
    caps=re.search(r'^GET_CAPS: JEDEC=(\d+), flash=(\d+), VM=(0x[\dA-F]+)\.\.(0x[\dA-F]+), writable=(\d+)$',text,re.M)
    if not (firmware and date and counts and caps):raise ValueError('Survey metadata or read-only capacity report missing')
    done,total,read,area=map(int,counts.groups())
    if total!=PAGE_COUNT or area!=PAGE_COUNT*PAGE_SIZE or not 1<=done<=PAGE_COUNT or read!=done*PAGE_SIZE:
        raise ValueError('Survey page/byte counts inconsistent')
    if caps.groups()!=('1','1048576','0x97000','0xED000','0'):
        raise ValueError('Flash identity, geometry or zero-write-permission claim differs from known baseline')
    if 'Zero flash writes/erases requested.' not in text or 'FINAL: NO FLASH WRITES/ERASES AUTHORISED' not in text:
        raise ValueError('Missing non-destructive survey safeguards')
    try:
        section=text.split('PAGE DETAILS (counts/fingerprints only, not raw data)',1)[1].split('FINAL:',1)[0]
        header,detail=section.strip().split('\n',1)
    except (IndexError,ValueError):
        raise ValueError('Missing page detail table') from None
    if 'SLOT PAGE ADDRESS FF ZERO FNV32' not in header:raise ValueError('Page table heading missing')
    pages=[]
    for line in detail.splitlines():
        m=PAGE_RE.fullmatch(line.strip())
        if m:
            slot,pg,addr,ff,zero,hashv=m.groups()
            slot,pg,addr,ff,zero,hashv=int(slot),int(pg),int(addr,16),int(ff),int(zero),int(hashv,16)
            ix=slot*PAGES_PER_SLOT+pg
            if ix>=PAGE_COUNT or ix!=len(pages) or addr!=BASE+PAGE_SIZE*ix:
                raise ValueError('Survey page address missing, duplicated or out of range')
            if not (0<=ff<=PAGE_SIZE and 0<=zero<=PAGE_SIZE-ff):
                raise ValueError('Impossible FF/zero byte count')
            if ff==PAGE_SIZE and (zero!=0 or hashv!=FF_HASH):
                raise ValueError('All-FF page fingerprint does not match known blank bytes')
            pages.append((ff,zero,hashv))
    if len(pages)!=done:raise ValueError(f'Page table has {len(pages)} entries but declares {done}')
    try:
        sect=text.split('SECTOR TABLE',1)[1].split('PAGE DETAILS',1)[0]
    except IndexError:raise ValueError('Missing sector table') from None
    sectors=[]
    for line in sect.splitlines():
        m=SECTOR_RE.fullmatch(line.strip())
        if m:
            sl,si,addr,status,np,non,zero=m.groups()
            sl,si,addr,np=int(sl),int(si),int(addr,16),int(np)
            ix=sl*20+si
            if ix>=SECTORS or ix!=len(sectors) or addr!=BASE+ix*4096:
                raise ValueError('Sector address missing, duplicated or out of range')
            covered=max(0,min(16,done-ix*16))
            known=pages[ix*16:ix*16+covered]
            expected_status='INCOMPLETE' if covered<16 else ('ALL-FF' if all(x[0]==256 for x in known) else 'NON-FF')
            if np!=covered or status!=expected_status:raise ValueError('Sector summary inconsistent with page details')
            if covered==16:
                if non!=str(sum(256-x[0] for x in known)) or zero!=str(sum(x[1] for x in known)):
                    raise ValueError('Sector non-FF/zero counts inconsistent')
            elif non!='?' or zero!='?':raise ValueError('Incomplete sector must not claim byte counts')
            sectors.append(status)
    if len(sectors)!=SECTORS:raise ValueError('Expected 60 sector summary rows')
    all_ff=all(p[0]==PAGE_SIZE for p in pages)
    if done==PAGE_COUNT:
        if 'All candidate pages checked: YES' not in text or ('All checked bytes FF: YES' in text)!=all_ff:
            raise ValueError('Full scan header contradicts page evidence')
    elif 'All candidate pages checked: NO' not in text:
        raise ValueError('Partial scan improperly marked complete')
    return Survey(firmware.group(),date.group(1),done,total,read,
        done==PAGE_COUNT and all_ff,sum(x!='INCOMPLETE' for x in sectors),
        sum(256-x[0] for x in pages))


def load_survey(path:Path)->Survey:
    path=Path(path)
    if path.stat().st_size>200_000:raise ValueError('Survey file unexpectedly large')
    return parse_survey(path.read_text(encoding='utf-8'))


def parse_positive_control(text:str)->bool:
    if 'NOR READ POSITIVE CONTROL' not in text.splitlines()[0]:
        raise ValueError('Not the positive-control report')
    expected=(('0','0x04000','0x2BA4315E'),('1','0x05000','0xF52991C0'))
    lines=[x.split() for x in text.splitlines() if re.match(r'^[01] 0x0[45]000 ',x)]
    if len(lines)!=2:raise ValueError('Expected two programmed-region controls')
    for fields,(site,addr,hashv) in zip(lines,expected):
        if len(fields)!=7 or fields[0]!=site or fields[1]!=addr or fields[4]!=hashv or fields[5]!=hashv or fields[6]!='MATCH' or fields[2]!=fields[3]:
            raise ValueError('Readback differs from programmed firmware reference')
    if 'RESULT: POSITIVE FLASH READ CONTROLS MATCH 2/2' not in text:
        raise ValueError('Positive-control completion missing')
    return True
