"""Offline, conservative FM-1 B-Boy sample capacity model (NOT flash telemetry).

The firmware currently embeds 3 x 76,800 immutable u-law bytes at 14,400 Hz.
In a hypothetical packed variable-length bank those 230,400 bytes yield
exactly sixteen seconds of mono audio, *not* an additional free sixteen seconds.
Future physical capacity is unknown until a read-only map and a safe writer exist.
"""
from __future__ import annotations
from dataclasses import asdict, dataclass
import json
import math
from pathlib import Path

SAMPLE_RATE=14400
BYTES_PER_FRAME=1
ROM_SLOT_BYTES=76800
ROM_BANK_BYTES=ROM_SLOT_BYTES*3
FUTURE_POOL_SECONDS=ROM_BANK_BYTES/SAMPLE_RATE
FORMAT='BBOY_SHARED_BANK_PLANNER_V1'


@dataclass(frozen=True)
class Allocation:
    slot: str
    seconds: float
    frames: int
    payload_bytes: int


@dataclass(frozen=True)
class Budget:
    slots: tuple[Allocation,...]
    capacity_bytes: int
    allocated_bytes: int
    remaining_bytes: int
    over_bytes: int
    total_seconds: float
    remaining_seconds: float
    fits: bool


def frames_for_seconds(seconds:float)->int:
    if not isinstance(seconds,(int,float)) or not math.isfinite(seconds) or seconds<0 or seconds>3600:
        raise ValueError('Slot duration must be finite and between 0 and 3600 seconds')
    # Round up so a requested duration is never silently truncated.
    return math.ceil(seconds*SAMPLE_RATE-1e-8)


def compute_budget(durations:dict[str,float],capacity_bytes:int=ROM_BANK_BYTES)->Budget:
    if not isinstance(capacity_bytes,int) or not 1<=capacity_bytes<=10_000_000:
        raise ValueError('Capacity must be a positive, bounded byte count')
    if set(durations)!=set('ABC'):
        raise ValueError('Supply exactly A, B and C durations')
    slots=tuple(Allocation(k,float(durations[k]),frames_for_seconds(durations[k]),
                 frames_for_seconds(durations[k])*BYTES_PER_FRAME) for k in 'ABC')
    used=sum(x.payload_bytes for x in slots)
    return Budget(slots,capacity_bytes,used,max(0,capacity_bytes-used),
                  max(0,used-capacity_bytes),used/SAMPLE_RATE,
                  max(0,capacity_bytes-used)/SAMPLE_RATE,used<=capacity_bytes)


def example_current()->Budget:
    return compute_budget({ch:ROM_SLOT_BYTES/SAMPLE_RATE for ch in 'ABC'})


def plan_record(durations:dict[str,float])->dict:
    result=compute_budget(durations)
    return {
        'format':FORMAT,'status':'PLANNING ONLY — NOT A DEVICE STORAGE REPORT OR FLASHABLE FILE',
        'installed_firmware_model':'FM-1_990 / Beta 6.9.3 reference geometry',
        'future_variable_length_bank':'NOT IMPLEMENTED ON HARDWARE',
        'rate_hz':SAMPLE_RATE,'encoding':'G.711 mu-law mono, 8-bit (1 byte/frame)',
        'reference_pool_bytes':ROM_BANK_BYTES,
        'reference_pool_is_free_storage':False,
        'allocations':{x.slot:{'requested_seconds':x.seconds,'frames':x.frames,'payload_bytes':x.payload_bytes}
                       for x in result.slots},
        'allocated_bytes':result.allocated_bytes,'remaining_bytes':result.remaining_bytes,
        'over_bytes':result.over_bytes,'fits_reference_budget':result.fits,
        'notes':['Reference pool equals EXISTING 3x76800-byte ROM samples, not verified writable capacity.',
                 'No header, index, erase-sector or flash write overhead is included.',
                 'A future safe firmware must load variable length and verify physical storage.',
                 'Drum bank and project metadata are separate and excluded from this model.']
    }


def save_plan(path:Path,durations:dict[str,float])->Path:
    path=Path(path)
    record=plan_record(durations)
    if not path.name.endswith('.bbplan.json'):
        raise ValueError('Use a .bbplan.json extension for planning-only files')
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(record,indent=2,sort_keys=True)+'\n',encoding='utf-8')
    return path
