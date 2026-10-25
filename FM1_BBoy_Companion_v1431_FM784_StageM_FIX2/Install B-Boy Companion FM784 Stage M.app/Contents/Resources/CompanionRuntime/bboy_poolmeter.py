"""LEGACY v0.10 page-alignment REFERENCE ONLY, kept for regression tests.

DO NOT use for prospective flash erase-sector isolation or update-fit claims.
See bboy_sectorplan.py for the 4 KiB conservative, offline v0.11 model.

The hardware has reported FF throughout 0xA0000..0xDC000, but these sectors
remain part of the manufacturer's VM reservation. They are NOT safe/writable
capacity. This module is purely arithmetic: no MIDI, flash or firmware code.
"""
from __future__ import annotations
from dataclasses import dataclass
import json
from pathlib import Path
import bboy_storage as st

PHYSICAL_CANDIDATE_START = 0xA0000
PHYSICAL_CANDIDATE_END = 0xDC000
CANDIDATE_BYTES = PHYSICAL_CANDIDATE_END - PHYSICAL_CANDIDATE_START
PAGE_BYTES = 256
SECTOR_BYTES = 4096
RESERVE_SECTORS = 2  # DESIGN ASSUMPTION, not real firmware allocation
CATALOG_BYTES = 64   # DESIGN ASSUMPTION; not a firmware ABI
FORMAT = 'BBOY_CANDIDATE_FLASH_BUDGET_V1'
WRITABLE_VERIFIED_BYTES = 0


@dataclass(frozen=True)
class ProposedClip:
    slot: str
    source_seconds: float
    pcm_frames: int
    payload_bytes: int
    page_aligned_bytes: int
    padding_bytes: int


@dataclass(frozen=True)
class CandidatePlan:
    clips: tuple[ProposedClip,...]
    physical_bytes: int
    reserve_bytes: int
    catalog_bytes: int
    payload_bytes: int
    page_padding_bytes: int
    provisioned_bytes: int
    remaining_bytes: int
    over_bytes: int
    proposed_payload_ceiling_bytes: int
    max_theoretical_audio_seconds: float
    remaining_theoretical_seconds: float
    fits: bool
    verified_writable_bytes: int = 0


def round_to_page(n:int)->int:
    if not isinstance(n,int) or n<0:raise ValueError('Byte count must be a nonnegative integer')
    return ((n + PAGE_BYTES - 1)//PAGE_BYTES)*PAGE_BYTES


def compute_candidate_plan(durations:dict[str,float])->CandidatePlan:
    if set(durations)!=set('ABC'):
        raise ValueError('Supply exactly A, B and C durations')
    clips=[]
    for ch in 'ABC':
        seconds=float(durations[ch])
        frames=st.frames_for_seconds(seconds)
        encoded=frames*st.BYTES_PER_FRAME
        rounded=round_to_page(encoded)
        clips.append(ProposedClip(ch,seconds,frames,encoded,rounded,rounded-encoded))
    clips=tuple(clips)
    reserve=RESERVE_SECTORS*SECTOR_BYTES
    total_payload=sum(c.payload_bytes for c in clips)
    total_padding=sum(c.padding_bytes for c in clips)
    provisioned=reserve+CATALOG_BYTES+total_payload+total_padding
    remaining=max(0,CANDIDATE_BYTES-provisioned)
    over=max(0,provisioned-CANDIDATE_BYTES)
    ceiling=CANDIDATE_BYTES-reserve-CATALOG_BYTES
    return CandidatePlan(clips,CANDIDATE_BYTES,reserve,CATALOG_BYTES,
        total_payload,total_padding,provisioned,remaining,over,ceiling,
        ceiling/st.SAMPLE_RATE,remaining/st.SAMPLE_RATE,over==0)


def candidate_record(durations:dict[str,float],evidence:dict|None=None)->dict:
    result=compute_candidate_plan(durations)
    clean_evidence=None
    if evidence is not None:
        # Only model-owned, purely observational values. Never import claims of free space.
        clean_evidence={k:evidence[k] for k in ('firmware','utc','pages_completed','pages_total',
            'bytes_read','all_ff','sectors_complete') if k in evidence}
    return {
        'format':FORMAT,
        'status':'OFFLINE DESIGN PREVIEW ONLY — NEVER FLASH OR TRANSFER THIS FILE',
        'candidate_region':{'start_hex':f'0x{PHYSICAL_CANDIDATE_START:05X}',
            'end_exclusive_hex':f'0x{PHYSICAL_CANDIDATE_END:05X}',
            'bytes':CANDIDATE_BYTES,'under_stock_vm_reservation':True},
        'observed_read_only_survey':clean_evidence,
        'hardware_writable_capacity_authorised_bytes':WRITABLE_VERIFIED_BYTES,
        'encoding':'G.711 mu-law mono, 14,400 Hz, 1 byte per sample',
        'proposal':{
            'reserve_sectors':RESERVE_SECTORS,'reserve_bytes':result.reserve_bytes,
            'index_catalog_bytes':result.catalog_bytes,
            'page_alignment_bytes':PAGE_BYTES,
            'sample_payload_bytes':result.payload_bytes,
            'sample_page_padding_bytes':result.page_padding_bytes,
            'total_provisioned_bytes':result.provisioned_bytes,
            'remaining_unallocated_proposal_bytes':result.remaining_bytes,
            'over_budget_bytes':result.over_bytes,
            'proposal_fits':result.fits,
            'audio_payload_ceiling_before_page_rounding_bytes':result.proposed_payload_ceiling_bytes,
            'allocations':{c.slot:{'selected_seconds':c.source_seconds,
                'frames':c.pcm_frames,'encoded_bytes':c.payload_bytes,
                'page_aligned_bytes':c.page_aligned_bytes,'padding_bytes':c.padding_bytes}
                for c in result.clips},
        },
        'cautions':[
            'The manufacturer VM owns this address range; erased state is not proof of ownership.',
            'Proposed two-sector reserve, 64-byte catalog and per-clip page alignment are DESIGN assumptions only.',
            'The firmware has no allocator or write-authorised sample bank in this region.',
            'No safe persistent capacity, upload capability or sample-save guarantee is established.',
            'The existing offline .bbpool format retains a separate 230400-byte ROM-reference limit.'
        ],
    }


def save_candidate_plan(path:Path,durations:dict[str,float],evidence:dict|None=None)->Path:
    path=Path(path)
    if not path.name.endswith('.bbplan.json'):
        raise ValueError('Use .bbplan.json for planning-only output')
    document=candidate_record(durations,evidence)
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(document,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    return path
