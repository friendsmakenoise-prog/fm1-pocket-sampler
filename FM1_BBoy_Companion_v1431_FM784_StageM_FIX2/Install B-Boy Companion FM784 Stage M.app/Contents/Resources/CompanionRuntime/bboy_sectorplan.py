"""Conservative OFFLINE, non-flashable 4KiB NOR erase-sector design model.

The candidate 0xA0000..0xDC000 lies within manufacturer VM ownership. THIS
DOES NOT GRANT DEVICE WRITE AUTHORITY.  The model deliberately uses separate
whole-sector allocations for each clip, to avoid pretending 256-byte page
rounding supplies independent erase safety for neighbouring clips.
"""
from __future__ import annotations
from dataclasses import dataclass
import json
from pathlib import Path
import bboy_storage as audio

START=0xA0000
END=0xDC000
SECTOR=4096
PAGE=256
CATALOG_SECTORS=2  # DESIGN ASSUMPTION ONLY (one record per erase sector)
FORMAT='BBOY_SECTOR_ISOLATED_DESIGN_V1'
AUTHORIZED_WRITABLE_BYTES=0


@dataclass(frozen=True)
class Clip:
    slot: str
    seconds: float
    payload_bytes: int
    sectors: int
    allocated_bytes: int
    padding_bytes: int
    start_sector: int
    end_sector_exclusive: int
    hypothetical_atomic_replacement_possible: bool


@dataclass(frozen=True)
class SectorPlan:
    clips: tuple[Clip,...]
    total_sectors: int
    reserved_sectors: int
    available_sectors: int
    payload_sectors: int
    remaining_sectors: int
    over_sectors: int
    fits_initial_bank: bool
    authorised_bytes: int
    theoretical_data_bytes: int
    payload_bytes: int
    alignment_waste_bytes: int
    remaining_bytes: int
    max_theoretical_seconds: float
    all_single_clip_replacements_fit: bool


def sectors_for_bytes(n: int) -> int:
    if not isinstance(n, int) or n < 0:
        raise ValueError('Encoded bytes must be a nonnegative integer')
    return (n + SECTOR - 1)//SECTOR


def compute(durations:dict[str,float])->SectorPlan:
    if not isinstance(durations,dict) or set(durations)!=set('ABC'):
        raise ValueError('Exactly A/B/C durations required')
    totals=[]
    for label in 'ABC':
        sec=float(durations[label])
        frames=audio.frames_for_seconds(sec)
        size=frames*audio.BYTES_PER_FRAME
        totals.append((label,sec,size,sectors_for_bytes(size)))
    count=(END-START)//SECTOR
    usable=count-CATALOG_SECTORS
    used=sum(v[3] for v in totals)
    remaining=max(0,usable-used)
    offset=CATALOG_SECTORS
    clips=[]
    for label,sec,size,sector_count in totals:
        clips.append(Clip(label,sec,size,sector_count,sector_count*SECTOR,
                          sector_count*SECTOR-size,offset,offset+sector_count,
                          remaining>=sector_count if sector_count else True))
        offset+=sector_count
    return SectorPlan(tuple(clips),count,CATALOG_SECTORS,usable,used,remaining,
                      max(0,used-usable),used<=usable,AUTHORIZED_WRITABLE_BYTES,
                      usable*SECTOR,sum(x[2] for x in totals),
                      sum(x.padding_bytes for x in clips),remaining*SECTOR,
                      usable*SECTOR/audio.SAMPLE_RATE,
                      all(c.hypothetical_atomic_replacement_possible for c in clips))


def record(durations:dict[str,float], evidence:dict|None=None)->dict:
    model=compute(durations)
    observation=None
    if evidence:
        # Whitelist strictly observational fields; any permission hints are ignored.
        whitelist=('firmware','utc','pages_completed','pages_total','bytes_read','all_ff','sectors_complete')
        observation={k:evidence[k] for k in whitelist if k in evidence}
    return {
        'format':FORMAT,
        'status':'OFFLINE PROPOSAL ONLY — NOT DEVICE STORAGE — NEVER FLASH, UPLOAD OR PROGRAM',
        'authorised_persistent_sample_bytes':0,
        'declared_stock_vm_owner':'UNRESOLVED — candidate region remains under stock VM reservation',
        'candidate_range':{'start':f'0x{START:05X}', 'end_exclusive':f'0x{END:05X}',
                           'physical_bytes':END-START},
        'assumptions':{'erase_sector_bytes':SECTOR,'program_page_bytes':PAGE,
                       'two_provisional_metadata_sectors':CATALOG_SECTORS,
                       'per_clip_erase_sector_isolation':True,
                       'audio_format':'G.711 mu-law mono @ 14400 samples/s'},
        'survey_read_only_observation':observation,
        'proposed':{
            'available_data_sectors':model.available_sectors,
            'allocated_data_sectors':model.payload_sectors,
            'remaining_data_sectors':model.remaining_sectors,
            'over_data_sectors':model.over_sectors,
            'initial_bank_fits':model.fits_initial_bank,
            'separate_copy_of_any_existing_clip_fits':model.all_single_clip_replacements_fit,
            'hypothetical_allocations':{
                c.slot: {'seconds':c.seconds,'encoded_bytes':c.payload_bytes,'whole_sectors':c.sectors,
                         'padding_bytes':c.padding_bytes,
                         'sector_index_start':c.start_sector,
                         'sector_index_end_exclusive':c.end_sector_exclusive,
                         'single_clip_replacement_spare_sectors_sufficient':c.hypothetical_atomic_replacement_possible}
                for c in model.clips},
        },
        'blockers':[
            'Manufacturer VM region ownership and all update/recovery paths are unverified.',
            'No write/erase requests have been authorised; no physical write path has been validated.',
            'Two catalog sectors are provisional and do not establish a deployed ABI.',
            'Copy-on-write requires erased spare sectors plus validated read-back and a safe commit sequence.',
            'Spare sectors alone do not guarantee power-safe updates or filesystem safety.',
            'Firmware/stock restoration, project/settings preservation and backup/restore require a contract.'
        ]}


def save(path:Path,durations:dict[str,float],evidence:dict|None=None)->Path:
    path=Path(path)
    if not path.name.endswith('.bbplan.json'):
        raise ValueError('Offline sector plans must end in .bbplan.json')
    obj=record(durations,evidence)
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(obj,indent=2,sort_keys=True)+'\n',encoding='utf8')
    return path
