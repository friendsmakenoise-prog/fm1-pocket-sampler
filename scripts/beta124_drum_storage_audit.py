#!/usr/bin/env python3
"""Beta 1.2.4 DRUM STORAGE ALLOCATION AUDIT — NO PHYSICAL WRITE PERMISSION.

The requested 16-pad BBD1 layout requires 56 consecutive 4KiB sectors.
All physical 1MiB NOR sectors currently have existing firmware, sample,
project, B-Boy DX7/Bass or vendor-managed roles. A sound file becoming
smaller or empty does NOT establish safely writable drum storage.
This checker never talks to the FM-1, creates no firmware, and never
converts a suggested address into a sanctioned write region.
"""
from __future__ import annotations
import argparse
import json
from dataclasses import dataclass
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"companion"))
from bboy_beta124_drum_bank import TOTAL_BYTES,SECTOR

@dataclass(frozen=True)
class Region:
    name:str
    start:int
    end:int
    notes:str

REGIONS=(
    Region("BOOT_JLFS_APP_CFG",0x00000,0x93000,"Existing boot, application and vendor config. Not user NOR."),
    Region("OEM_VM_EARLY",0x93000,0x97000,"Manufacturer-managed VM; never treat FF as ownership."),
    Region("BBOY_PROJECTS",0x97000,0x9B000,"Working project SAVE/LOAD journal."),
    Region("PROJECT_AUTOSAVE",0x9B000,0xA0000,"Native project/autosave reserve."),
    Region("SAMPLE_A",0xA0000,0xB3000,"Physically restored phrase A, keep."),
    Region("SAMPLE_B",0xB3000,0xC6000,"Physically restored phrase B, keep."),
    Region("SAMPLE_C",0xC6000,0xD9000,"Physically restored phrase C, keep."),
    Region("DX7_BASS",0xD9000,0xDB000,"Physically double-read BK11+BBS1, keep."),
    Region("SAMPLE_TAIL",0xDB000,0xDC000,"Unallocated/uncertified one-sector VM tail."),
    Region("OEM_VM_REMAINDER",0xDC000,0xE9000,"OEM VM reserve; no permission."),
    Region("BTIF",0xE9000,0xEA000,"Manufacturer BTIF region."),
    Region("USR",0xEA000,0xFC000,"Manufacturer user data."),
    Region("FLASH_TAIL",0xFC000,0x100000,"Settings, recovery and reserved flash tail."),
)
TOTAL_NOR=0x100000
ALLOWED_DRUM_RANGES=()   # Intentionally empty. Do not fill based on FF scans.

def overlap(a,b,c,d):return a<d and c<b
def audit(base=None):
    assert REGIONS[0].start==0 and REGIONS[-1].end==TOTAL_NOR
    assert all(REGIONS[i].end==REGIONS[i+1].start for i in range(len(REGIONS)-1))
    assert TOTAL_BYTES==229376 and TOTAL_BYTES//SECTOR==56
    target=None;intersections=[]
    if base is not None:
        if base<0 or base%SECTOR or base+TOTAL_BYTES>TOTAL_NOR:
            target={"start":hex(base),"valid_geometry":False}
        else:
            intersections=[{"region":r.name,"start":hex(max(base,r.start)),
                            "end_exclusive":hex(min(base+TOTAL_BYTES,r.end)),
                            "risk":r.notes}
                           for r in REGIONS
                           if overlap(base,base+TOTAL_BYTES,r.start,r.end)]
            target={"start":hex(base),"end_exclusive":hex(base+TOTAL_BYTES),
                    "valid_geometry":True,"overlaps":intersections,
                    "write_approved":False}
    return {"stage":"BETA124-DRUM-STORAGE-READONLY-AUDIT",
            "nor_bytes":TOTAL_NOR,"sector_bytes":SECTOR,
            "drum_samples_unpacked_bytes":188498,
            "drum_fixed_pad_sectors":54,
            "metadata_sectors":2,
            "proposed_bank_bytes":TOTAL_BYTES,
            "proposed_bank_sectors":56,
            "approved_writable_drum_allocation":False,
            "approved_ranges":list(ALLOWED_DRUM_RANGES),
            "classification":[{"name":r.name,"start":hex(r.start),
                               "end_exclusive":hex(r.end),"reason":r.notes}
                              for r in REGIONS],
            "candidate":target,
            "conclusion":"No currently certified writable, non-overlapping 56-sector region; physical drum transfer BLOCKED",
            "device_access":False,"flash_permission":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--propose",type=lambda s:int(s,0),
                   help="Purely inspect collisions for an address, grants NO write authority")
    p.add_argument("--out",type=Path,help="Optional NEW .json local report, never overwrites")
    a=p.parse_args()
    result=audit(a.propose)
    raw=json.dumps(result,indent=2)+"\n"
    if a.out is None:print(raw)
    else:
        dest=a.out.expanduser()
        if (dest.suffix.lower()!=".json" or dest.exists() or
                not dest.parent.is_dir() or dest.is_symlink()):
            print("STOP: provide NEW .json report filename in existing directory",file=sys.stderr)
            return 1
        with dest.open("x") as f:f.write(raw)
        print("REPORT:",dest)
    print("BLOCKED: no approved physical drum NOR address or transfer implementation")
    print("NO USB, NO FIRMWARE PATCH, NO NOR WRITE")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
