#!/usr/bin/env python3
"""B-Boy 6.9.6: OFFLINE comparison of pinned SLOOP flash-layout source.

Reads only LOCAL source and existing firmware packages on the Mac.
NEVER opens MIDI/USB, erases/programs/reads physical flash, or emits .fwsc.
The SLOOP firmware's flash allocation is NOT stock V15 ownership evidence.
"""
from __future__ import annotations
import hashlib
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HW = ROOT / 'hardware' / 'ac791n'
BUILD = HW / 'build'
SLOOP = HW / '.deps' / 'sloop-fm1'
PIN = 'd691ba7b2d922f1a1f41a3622cffe29ce41c5506'
STOCK_SHA = 'db1642b2b6fa5c2cccb11ffd13878068bb28601678d3644049f99dc40e7edb8a'
B694_SHA = '8cad42c5db6223d809bfa2898a3f058c889b27d6ff53803267107ef975896e45'

@dataclass(frozen=True)
class Range:
    name: str
    lo: int
    hi: int
    owner: str
    def __post_init__(self):
        if self.lo < 0 or self.hi <= self.lo or self.hi > 0x100000:
            raise ValueError('invalid bounded 1 MiB flash range: ' + repr(self))
    @property
    def size(self):
        return self.hi - self.lo

def overlap(a: Range, b: Range) -> int:
    return max(0, min(a.hi, b.hi) - max(a.lo, b.lo))

def parse_define(src: str, name: str) -> int:
    # Fail closed on missing/repeated declarations; don't eval expressions.
    matches = re.findall(r'^\s*#define\s+' + re.escape(name) + r'\s+(0x[0-9A-Fa-f]+|[0-9]+)[uU]?\s*(?:/\*.*)?$', src, re.M)
    if len(matches) != 1:
        raise ValueError(f'expected one literal #define {name}, found {len(matches)}')
    return int(matches[0], 0)

def evidence(src: str, token: str, label: str) -> str:
    matches = [(i, line.strip()) for i, line in enumerate(src.splitlines(), 1) if token in line]
    if not matches:
        raise ValueError('source contract missing: ' + label)
    return f'{label}: ' + '; '.join(f'L{n}: {line[:140]}' for n, line in matches[:4])

def verify_source_contracts(flash: str, storage: str, sample: str, ota: str, bboy: str):
    required = {
        'FL_DATA_LO': 0x97000, 'FL_DATA_HI': 0xE0000,
        'FL_GLOB_LO': 0xFC000, 'FL_GLOB_HI': 0xFF000,
        'FL_OTA_LO': 0xE0000, 'FL_OTA_HI': 0xE5000,
    }
    for name, target in required.items():
        got = parse_define(flash, name)
        if got != target:
            raise ValueError(f'pinned SLOOP {name} mismatch: 0x{got:X} vs 0x{target:X}')
    for name, target in {
        'SMP_USER_SLOTS': 3, 'SMP_USER_BASE': 0xA0000,
        'SMP_USER_SIZE': 0x14000, 'SMP_USER_DATA': 512,
    }.items():
        if parse_define(sample, name) != target:
            raise ValueError('unexpected SLOOP sample storage contract: ' + name)
    if parse_define(storage, 'ST_SECTOR') != 4096:
        raise ValueError('unexpected SLOOP sector size')
    for label, body, token in (
        ('SLOOP settings A/B',storage,'0xFC000u + copy * ST_SECTOR'),
        ('SLOOP autosave A/B',storage,'0xFE000u : 0x9F000u'),
        ('SLOOP user preset banks',storage,'0xDC000u + (obj - OBJ_UPRESET0)'),
        ('SLOOP project pairs',storage,'0x97000u + (obj - OBJ_PROJECT0)'),
        ('SLOOP OTA write staging',ota,'#define OTA_AREA 0x000E0000u'),
        ('SLOOP OTA area length',ota,'#define OTA_AREA_LEN 0x5000u'),
        ('B-Boy OTA-only write range',bboy,'#define FL_RANGE_OK(off, n) FL_IN((off), (n), 0x000E0000u, 0x000E5000u)'),
        ('B-Boy read-only capability response',bboy,'bb694_caps_service'),
    ):
        if token not in body:
            raise ValueError('expected source evidence missing: ' + label)
    return required

def plan_ranges():
    # These are DECLARATIONS / design allocations, never measured free bytes.
    stock = [
        Range('Stock V15 VM reservation',0x97000,0xED000,'stock archive'),
        Range('Stock BTIF reservation',0xED000,0xEE000,'stock archive'),
        Range('Stock USR reservation',0xEE000,0x100000,'stock archive'),
        Range('Stock key_mac nested in USR',0xFF000,0x100000,'stock archive'),
    ]
    slo = [
        Range('SLOOP project slots 0-3',0x97000,0x9F000,'third-party SLOOP'),
        Range('SLOOP autosave copy A',0x9F000,0xA0000,'third-party SLOOP'),
        Range('SLOOP user samples 3x80KiB',0xA0000,0xDC000,'third-party SLOOP'),
        Range('SLOOP user presets',0xDC000,0xE0000,'third-party SLOOP'),
        Range('SLOOP OTA staging',0xE0000,0xE5000,'third-party SLOOP + B-Boy OTA-only gate'),
        Range('SLOOP settings A/B',0xFC000,0xFE000,'third-party SLOOP'),
        Range('SLOOP autosave copy B',0xFE000,0xFF000,'third-party SLOOP'),
    ]
    return stock, slo

def row(r: Range) -> str:
    return f'  0x{r.lo:05X}–0x{r.hi:05X}  {r.size:>7,} B  {r.name} ({r.owner})'

def file_sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()

def collect() -> tuple[str, str, str]:
    source_paths = {
        'SLOOP flash HAL':SLOOP/'firmware/hal/fm1_flash.h',
        'SLOOP object storage':SLOOP/'firmware/src/storage.c',
        'SLOOP sample engine':SLOOP/'firmware/src/eng_sample.c',
        'SLOOP OTA implementation':SLOOP/'firmware/src/ota.c',
        'B-Boy Beta694 capability overlay':HW/'tools/beta694_readonly_caps.py',
    }
    for name,p in source_paths.items():
        if not p.is_file():
            raise ValueError(f'missing {name}: {p}')
    rev = subprocess.run(['git','-C',str(SLOOP),'rev-parse','HEAD'],capture_output=True,text=True)
    if rev.returncode or rev.stdout.strip() != PIN:
        raise ValueError('SLOOP local checkout does not match pinned commit ' + PIN)
    package_paths = {
        'official stock V15':HW/'reference/FM-1.fwsc',
        'hardware-tested Beta694':BUILD/'FM1_BBoy_Hardware_Beta694.fwsc',
    }
    for name,p in package_paths.items():
        if not p.is_file():
            raise ValueError(f'missing {name} archive: {p}')
    if file_sha(package_paths['official stock V15']) != STOCK_SHA:
        raise ValueError('official V15 firmware SHA256 mismatch')
    if file_sha(package_paths['hardware-tested Beta694']) != B694_SHA:
        raise ValueError('audited Beta694 firmware SHA256 mismatch')
    sources={k:p.read_text(encoding='utf-8') for k,p in source_paths.items()}
    verify_source_contracts(sources['SLOOP flash HAL'],sources['SLOOP object storage'],
                            sources['SLOOP sample engine'],sources['SLOOP OTA implementation'],
                            sources['B-Boy Beta694 capability overlay'])
    stock, slo = plan_ranges()
    vm=stock[0]
    ota=next(r for r in slo if r.name=='SLOOP OTA staging')
    if overlap(vm,ota)!=20480:
        raise ValueError('stock VM/OTA overlap changed')
    sample=next(r for r in slo if r.name=='SLOOP user samples 3x80KiB')
    if sample.size!=3*0x14000 or overlap(sample,ota):
        raise ValueError('third-party sample layout contradicts source/OTA isolation')

    map_lines=[
        'FM-1 B-BOY BETA 6.9.6 — OFFLINE STORAGE OWNERSHIP CROSS-REFERENCE',
        '='*74,'',
        'PHYSICAL FLASH WAS NOT ACCESSED. NO FREE-SPACE MEASUREMENT WAS MADE.',
        'PINNED ALTERNATIVE FIRMWARE: SLOOP '+PIN,
        'B-BOY BASELINE: hardware-tested FM-1_991 (Beta 6.9.4).',
        '', 'Official stock V15 DECLARED reservations:',
        *[row(r) for r in stock],
        '', 'Third-party SLOOP firmware DESIGN ALLOCATIONS (NOT stock ownership evidence):',
        *[row(r) for r in slo],
        '', 'Cross-reference / conflicts:',
        f'  OTA staging overlaps stock VM reservation by {overlap(vm,ota):,} bytes.',
        '  SLOOP sample slots (245,760 bytes / 240 KiB) lie inside stock-declared VM.',
        '  SLOOP settings + autosave-B lie inside stock-declared USR (not known free).',
        '  SLOOP design shows *one possible use of flash*, NOT the current contents.',
        '  B-Boy 6.9.4 retains OTA-only flash write permission, not SLOOP store writes.',
        '  Firmware archives omit current live VM/USR contents; no vacancy claim.',
        '', 'CONCLUSION: 0 bytes authorised for persistent user samples.',
        'NEXT: assess bounded non-destructive on-device read feasibility separately.',
        'DO NOT FLASH OR ERASE ANYTHING BASED ON THIS REPORT.',
    ]
    source_lines=[
        'FM-1 B-BOY 6.9.6 — SOURCE-LEVEL EVIDENCE AND PINS','='*67,
        'SLOOP revision (read-only git rev-parse): '+PIN,
        'Stock V15 SHA256: '+STOCK_SHA,
        'Beta694 FWSC SHA256: '+B694_SHA,'',
        'Input file hashes:',
        *[f'  {label}: {file_sha(p)}\n    {p.relative_to(ROOT)}' for label,p in source_paths.items()],
        '', 'Relevant declarations / assignments:',
    ]
    for label, filename, tokens in (
        ('SLOOP HAL','SLOOP flash HAL',['FL_DATA_LO','FL_DATA_HI','FL_GLOB_LO','FL_GLOB_HI','FL_OTA_LO','FL_OTA_HI']),
        ('SLOOP storage','SLOOP object storage',['0x97000u +','0xFC000u +','0xFE000u : 0x9F000u','0xDC000u +']),
        ('SLOOP user samples','SLOOP sample engine',['SMP_USER_BASE','SMP_USER_SIZE','SMP_USER_SLOTS']),
        ('SLOOP OTA','SLOOP OTA implementation',['#define OTA_AREA ','#define OTA_AREA_LEN ']),
        ('B-Boy write guard','B-Boy Beta694 capability overlay',['#define FL_RANGE_OK','bb694_caps_service']),
    ):
        for token in tokens:
            source_lines.append(evidence(sources[filename],token,label+' / '+token))
    source_lines += ['', 'THIS IS NOT THE MANUFACTURER SDK. SLOOP allocations must not be treated as stock free-space proof.']
    preflight=[
        'FM-1 B-BOY BETA 6.9.6 — OFFLINE SOURCE OWNERSHIP PREFLIGHT','='*68,
        'PASS: pinned original stock package SHA-256',
        'PASS: audited, hardware-tested Beta694 package SHA-256',
        'PASS: SLOOP working tree points at exact pinned commit',
        'PASS: upstream flash range constants verified against expected source',
        'PASS: upstream sample-slot layout (3 x 80 KiB) verified against source',
        'PASS: upstream project/settings/preset/OTA address anchors verified',
        'PASS: B-Boy Beta694 OTA-only flash write-range override preserved',
        'PASS: VM/OTA overlap of 20,480 bytes calculated, not assumed free',
        'PASS: no MIDI/USB, on-device flash read/erase/program or firmware output',
        'PASS: no persistent writable sample bytes authorised',
        'WARNING: upstream SLOOP firmware is NOT the manufacturer stock firmware',
        'WARNING: filesystem allocation from a running device still unmeasured',
        'RESULT: OFFLINE SOURCE OWNERSHIP INVESTIGATION PASS',
        'NOT FLASHING CLEARANCE: No FWSC candidate generated.',
    ]
    return '\n'.join(map_lines)+'\n','\n'.join(source_lines)+'\n','\n'.join(preflight)+'\n'

def main() -> int:
    BUILD.mkdir(parents=True, exist_ok=True)
    try:
        map_data,source_data,preflight=collect()
    except (OSError,ValueError) as e:
        (BUILD/'Beta696_Preflight.txt').write_text('RESULT: STOP / OFFLINE REVIEW FAILED\n'+str(e)+'\n')
        print('STOP:',e,file=sys.stderr)
        return 1
    (BUILD/'Beta696_Upstream_Storage_Map.txt').write_text(map_data)
    (BUILD/'Beta696_Source_Evidence.txt').write_text(source_data)
    (BUILD/'Beta696_Preflight.txt').write_text(preflight)
    print(preflight)
    print('UPLOAD three Beta696 .txt reports; no hardware update required.')
    return 0
if __name__=='__main__':
    sys.exit(main())
