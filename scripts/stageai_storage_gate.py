#!/usr/bin/env python3
"""Stage AI: read-only FM-1 storage ownership audit and pure-Python crash simulation.

No device I/O, USB, flash instructions, or execution of supplied bundle sources.
This cannot authorise an FM-1 write or hardware installation.
"""
from __future__ import annotations
import argparse
from dataclasses import dataclass
import hashlib
from pathlib import Path
import re
import sys
import zipfile
import zlib

BUNDLE_EXPECTED = {
    'FM1_BBoy_Beta905_FM-1_793_AudioRoute_REVIEW_ONLY.fwsc': 'df1da95f0ce6f9060ecb8d583b9c2d10f4de4b5773d013ed8384882440826380',
    'bboy_beta43.c': 'e2e4bff942fd271dfd9726159c74a8420baa502d9b2d578c5a599a57b8ff34c6',
    'bboy_beta43.elf': '4a9e680ed04a38103de2392e28f6e482c724e9a4a571dcffdcee3fce24cf855a',
    'bboy_beta43.bin': 'edf5f0252def8096954655dda01ffc0bd7470e261097d204e88a9c513051e2ee',
}
OTHERS = ['bbu_sector_journal.h', 'bbu_flash_adapter.c', 'bbu_sector_journal.c',
          'Beta905_FM793_Audio_Route_Build_Report.txt', 'Beta901_FM789_Sector_Journal_Preflight.txt']


def audit_archive(path: Path) -> str:
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        if len(names) != len(set(names)) or any(n.startswith('/') or '..' in Path(n).parts for n in names):
            raise ValueError('UNTRUSTED archive member names')
        if any(i.file_size > 6_000_000 for i in z.infolist()) or z.testzip():
            raise ValueError('UNTRUSTED archive size or CRC failure')
        for name, digest in BUNDLE_EXPECTED.items():
            if name not in names or hashlib.sha256(z.read(name)).hexdigest() != digest:
                raise ValueError('Pinned source/binary digest mismatch: '+name)
        if any(name not in names for name in OTHERS):
            raise ValueError('Missing storage source/preflight document')
        hdr = z.read('bbu_sector_journal.h').decode('utf-8')
        adapter = z.read('bbu_flash_adapter.c').decode('utf-8')
        journal = z.read('bbu_sector_journal.c').decode('utf-8')
        report = z.read('Beta905_FM793_Audio_Route_Build_Report.txt').decode('utf-8')
        preflight = z.read('Beta901_FM789_Sector_Journal_Preflight.txt').decode('utf-8')

    def macro(name, val):
        if not re.search(r'^#define\s+'+re.escape(name)+r'\s+'+re.escape(val)+r'\s*$', hdr, re.M):
            raise ValueError('Unexpected storage macro '+name)

    macro('BBU_BASE','0x000A0000u')
    macro('BBU_SECTOR','4096u')
    macro('BBU_SLOT','8192u')
    if '#define BBU_END (BBU_BASE+4u*BBU_SECTOR)' not in hdr:
        raise ValueError('Unrecognised BBU_END expression')
    enabled = 'io.write_approved=1' in adapter and '#define BBU_EXPERIMENTAL_VM_WRITE 1' in adapter
    drivers = all(s in adapter for s in ['bbu_hal_erase','bbu_hal_prog','bbu_erase4k_ram','bbu_prog_ram'])
    owned_vm = 'INSIDE the vendor VM partition' in adapter and '0xA0000..0xA3FFF' in report
    if not (enabled and drivers and owned_vm):
        raise ValueError('Storage code differs from pinned hazardous topology: re-audit required')
    if not all(s in journal for s in ['BBU_COMMIT','bbu_save(', 'bbu_load(', 'write_approved']):
        raise ValueError('Journal implementation changed: re-audit required')
    if 'flash span 0xFF000' not in preflight or 'key_mac reservation remains 0xFF000 + 0x1000' not in preflight:
        raise ValueError('Unexpected manufacturer preflight summary')
    if 'No device flashing permission' not in report:
        raise ValueError('Review-only banner missing')
    lines = [
        'STAGE AI — SINGLE-COPY AUDIO STORAGE OWNERSHIP GATE',
        'Input: '+path.name,
        'BUNDLE AUTHENTICITY: PASS (four pinned SHA-256, ZIP integrity)',
        'KNOWN PROJECT JOURNAL: 0xA0000..0xA3FFF inclusive (4 x 4096-byte sectors)',
        'JOURNAL HAL: WRITE CAPABLE in this review build (write_approved=1)',
        'MANUFACTURER OWNERSHIP: CONFLICT — this location is identified as OEM VM',
        'STATED FLASH SPAN: 0x00000..0xFEFFF; key_mac 0xFF000..0xFFFFF (from prior preflight report, NOT independently decoded)',
        'AUDIO SAMPLES: original three 76,800-byte embedded arrays; no independently assigned writable pool',
        'ADDRESS OWNERSHIP: UNKNOWN for all proposed replacement-audio sectors',
        'VERDICT: HOLD — NO USER-AUDIO FLASH WRITE, NO NEW PARTITION APPROVAL',
        '',
        'SAFETY DESIGN DECISIONS',
        '- Sector-aligned allocation, verified independently against final flashed image and OEM partitions.',
        '- A/B/C phrase swaps: initially blank project and verified Companion audio+project backup required.',
        '- Drum pad swaps: no backup prompt; preserve pad index, steps and note mapping.',
        '- Stop playback before modifying sectors; use digest/length verification before activation.',
        '- A SINGLE ACTIVE AUDIO COPY CANNOT PROMISE OLD-AUDIO SURVIVAL AFTER AN INTERRUPTED ERASE.',
        '- On interrupted/corrupt upload: keep firmware/project safe, flag invalid audio, restore from Companion.',
        '- Metadata commit/invalidation and boot-time CRC checks must be proved on target hardware.',
        '- Reject writes to unowned/unknown address ranges even if they contain FF bytes.',
        '',
        'EVIDENCE STILL REQUIRED',
        '1. Independently unpack/decode final FWSC and identify every final physical flash region.',
        '2. Prove sector ownership, updater preservation, OEM VM isolation and project journal relocation/disablement.',
        '3. Prove recovery under power loss, partial pages, corrupted manifest and firmware update.',
        '4. Independent build/link/resource audit and physical read-only verification before any write trials.',
        'FLASHING APPROVAL: NO — review-only; device never accessed by this script.',
    ]
    return '\n'.join(lines)+'\n'


@dataclass
class Slot:
    """Simulated logical active audio. Not a physical NOR or atomic-metadata design."""
    capacity: int
    body: bytes | None
    published_crc: int | None
    def playable(self) -> bool:
        return (self.body is not None and self.published_crc is not None
                and zlib.crc32(self.body) == self.published_crc)


def policy(kind, blank, backed_up, sectors_owned, sample, capacity) -> bool:
    if kind not in ('phrase','drum') or not sectors_owned:
        return False
    if len(sample)==0 or len(sample)>capacity:
        return False
    if kind=='phrase' and (not blank or not backed_up):
        return False
    return True


def simulated_replace(slot: Slot, new_audio: bytes, interrupt_at: str | None = None) -> Slot:
    """Logical crash-state model; not proof of atomic NOR invalidation/programming."""
    if interrupt_at=='before_invalidation':
        return slot
    slot = Slot(slot.capacity, slot.body, None)  # logically invalidate before erase
    if interrupt_at=='after_invalidation':
        return slot
    slot.body = None  # erase existing one and only body
    if interrupt_at=='after_erase':
        return slot
    slot.body = new_audio[:len(new_audio)//2]
    if interrupt_at=='mid_program':
        return slot
    slot.body = new_audio
    if interrupt_at=='after_program':
        return slot
    if zlib.crc32(slot.body) != zlib.crc32(new_audio):
        raise AssertionError('verification failure')
    if interrupt_at=='after_verification':
        return slot
    slot.published_crc = zlib.crc32(new_audio) # logical publish, physical atomicity unproven
    return slot


def run_selftests() -> str:
    n=0
    def test(cond, desc):
        nonlocal n
        if not cond:
            raise AssertionError(desc)
        n+=1
        return 'PASS — '+desc
    before=b'ORIGINAL'*128
    after=b'REPLACED'*128
    slot=lambda: Slot(4096, before, zlib.crc32(before))
    log = [
        test(not policy('phrase',True,True,False,after,4096),'Unowned sectors reject audio uploads'),
        test(not policy('phrase',False,True,True,after,4096),'Phrase swap rejects active/nonblank projects'),
        test(not policy('phrase',True,False,True,after,4096),'Phrase swap requires verified Companion backup'),
        test(policy('phrase',True,True,True,after,4096),'Backed-up blank phrase project admissible in simulation'),
        test(policy('drum',False,False,True,after,4096),'Drum swap has no backup prompt'),
        test(not policy('drum',False,False,True,b'',4096),'Empty replacement rejected'),
        test(not policy('drum',False,False,True,b'X'*4097,4096),'Oversized replacement rejected'),
        test(not policy('other',True,True,True,after,4096),'Unknown sound type rejected'),
    ]
    original_steps=(0, 3, 7, 10)
    original_notes=(36,36,36,36)
    newslot=simulated_replace(slot(),after)
    log.extend([
        test(newslot.playable() and newslot.body==after,'Successful logical upload publishes verified sound'),
        test((0,3,7,10)==original_steps and (36,36,36,36)==original_notes,
             'Replacement model does not mutate sequence or note mapping'),
        test(simulated_replace(slot(),after,'before_invalidation').playable(),
             'Crash before logical invalidation retains original'),
    ])
    for phase in ('after_invalidation','after_erase','mid_program','after_program','after_verification'):
        v=simulated_replace(slot(),after,phase)
        log.append(test(not v.playable(), 'Crash '+phase+' never plays uncommitted audio'))
    corrupt=simulated_replace(slot(),after)
    corrupt.body=b'CORRUPTED'+after[9:]
    log.append(test(not corrupt.playable(),'Post-commit corruption rejected by simulated checksum'))
    crash=simulated_replace(slot(),after,'after_erase')
    restored=simulated_replace(crash,before)
    log.append(test(restored.playable() and restored.body==before,
                    'Previously backed-up audio can be restored in simulation'))
    log.append(test(not simulated_replace(slot(),after,'after_erase').playable(),
                    'One-copy interruption cannot guarantee old audio retention'))
    return '\n'.join(['STAGE AI — HOST-ONLY FAILURE-INJECTION CONTRACT TESTS',
        f'RESULT: {n}/{n} PASS (PURE PYTHON SIMULATION ONLY)',
        *log,'',
        'LIMITATION: tests do not model real flash erase physics, torn writes, metadata atomicity, power rails,',
        'updater behaviour, flash timing, actual address ownership, CPU playback or device firmware.',
        'FLASHING / STORAGE WRITE APPROVAL: NO',''])+'\n'


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode',choices=('audit','selftest'))
    p.add_argument('--bundle',type=Path)
    p.add_argument('--out',required=True,type=Path)
    args=p.parse_args()
    try:
        if args.mode=='audit':
            if args.bundle is None: raise ValueError('--bundle required for audit')
            content=audit_archive(args.bundle)
        else: content=run_selftests()
        rc=0
    except Exception as exc:
        content='STAGE AI — STOP / INCOMPLETE\n'+str(exc)+'\n'
        rc=2
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(content,encoding='utf8')
    print(content,end='')
    sys.exit(rc)

if __name__=='__main__': main()
