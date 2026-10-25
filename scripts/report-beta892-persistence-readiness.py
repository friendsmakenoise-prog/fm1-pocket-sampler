#!/usr/bin/env python3
"""READ-ONLY FM-1_783 persistent-storage readiness audit + optional .bboyproj inspect.

No USB/MIDI/device I/O. No firmware output, no flash erase/write functions.
Outputs only a plaintext report on the host Mac. Zero storage rights are granted.
"""
from __future__ import annotations
import argparse,hashlib,importlib.util,json,pathlib,sys,zipfile

ROOT=pathlib.Path(__file__).resolve().parents[1]
TOOLS=ROOT/'hardware/ac791n/tools'
BUILD=ROOT/'hardware/ac791n/build'
FW=BUILD/'FM1_BBoy_Beta891_HomeSave_FM-1_783_REVIEW_ONLY.fwsc'
MAIN=BUILD/'beta43_src/bboy_beta43.c'
STAGE=BUILD/'beta43_src/bb71_stage_d.c'
BACKUP=pathlib.Path.home()/'Documents/FM1 B-Boy/StageG_Gap_Backup_750.bin'
EXPECTED={
 'firmware':'7f1f8a5e2127cbbf7b1053b6b8c19345aa26d0bcf6cdad72451b5e5924d320b3',
 'main':'c978a47a2a76aa5ab465be2b121aa3d275461388c27d47c30b884e627b9c546c',
 'stage':'cbbe59c1deed6577f6702023cb57b09eb8a06c75d35f54978f78d06cbf028d95',
 'old750gap':'0fbba07a833d4dcfc7024eaf313661a0ba8f80a05c6d29b8801c612e10e60dee',
}


def sha(blob):return hashlib.sha256(blob).hexdigest()
def load_model():
    path=TOOLS/'beta892_persistence_model.py'
    s=importlib.util.spec_from_file_location('bb892_model',path)
    if s is None or s.loader is None:raise RuntimeError('STOP: journal model missing')
    m=importlib.util.module_from_spec(s);sys.modules[s.name]=m;s.loader.exec_module(m)
    return m

def require(cond,msg):
    if not cond:raise RuntimeError('STOP: '+msg)

def check_file(path, expected):
    require(path.is_file(),'required pinned local file missing: '+str(path))
    content=path.read_bytes()
    require(sha(content)==expected,'pinned file SHA does not match FM-1_783: '+str(path))
    return content

def audit_optional_project(path, model):
    p=path.expanduser()
    require(p.is_file() and p.suffix=='.bboyproj','project must be existing .bboyproj')
    with zipfile.ZipFile(p) as z:
        infos=z.infolist()
        require(len(infos)<=14 and not any(x.file_size>1024*1024 for x in infos), 'project ZIP oversized')
        names=[x.filename for x in infos]
        require(len(names)==len(set(names)) and 'song.bbp1' in names and 'manifest.json' in names,'invalid project ZIP inventory')
        record=z.read('song.bbp1');manifest=json.loads(z.read('manifest.json'))
    info=model.validate_bbp1(record,bytes.fromhex(model.BANK_HEX))
    require(manifest.get('song_sha256')==sha(record) and manifest.get('bank_sha256')==model.BANK_HEX,
            'manifest SHA or sample-bank mismatch')
    return [f'Optional Mac project inspected: {p.name}',
            f'  record bytes: {info["record_bytes"]} / {model.CAP}',
            f'  FX mixer section: {info["mixer_bytes"]} bytes',
            f'  sections: {info["sections"]}; generation: {info["generation"]}',
            f'  room within guarded journal: {model.CAP-info["record_bytes"]} bytes',
            '  project format and sample-bank compatibility: PASS (offline only)']

def inspect(root=ROOT, project=None):
    root=pathlib.Path(root)
    build=root/'hardware/ac791n/build'
    tools=root/'hardware/ac791n/tools'
    model=load_model()
    assert model.CAP==7616
    fw=check_file(build/FW.name,EXPECTED['firmware'])
    main=check_file(build/'beta43_src/bboy_beta43.c',EXPECTED['main']).decode('utf-8')
    stage=check_file(build/'beta43_src/bb71_stage_d.c',EXPECTED['stage']).decode('utf-8')
    require('#define BBOY_PERFORMANCE_GAP_READ_DISABLED 1' in main,'performance read gate unexpectedly changed')
    require('FL_IN((off), (n), 0x000E0000u, 0x000E5000u)' in main,'OTA-only flash-write ownership gate unexpectedly changed')
    require('BB721_WIRE_CAP 7616u' in stage and 'BB71D_MIX_LEN==78u' in stage,
            'current FX/BBP1 snapshot cap not recognised')
    parser=tools/'beta71_fwsc_format.py'
    require(parser.is_file(),'FM-1 original read-only FWSC parser missing')
    s=importlib.util.spec_from_file_location('fm1_783_fwsc_parser',parser)
    mod=importlib.util.module_from_spec(s);sys.modules[s.name]=mod;s.loader.exec_module(mod)
    mod.BASELINE_ID='FM-1_783'
    entries,region,jlfs,app=mod.parse(mod.unwrap(fw))
    vm=[x for x in jlfs if x[0]=='VM']
    require(len(entries['flash.bin']['data'])==0x93000,'flash.bin footprint not 0x93000')
    require(len(vm)==1 and (0x4000+vm[0][1],vm[0][2])==(0x97000,0x56000),
            'manufacturer VM geometry changed')
    require(app.count(b'FM-1_783')==2,'FM-1_783 app identity mismatch')
    old=pathlib.Path.home()/'Documents/FM1 B-Boy/StageG_Gap_Backup_750.bin'
    found='ABSENT — earlier readback not available on this Mac'
    if old.is_file():
        gap=old.read_bytes()
        require(len(gap)==16384 and sha(gap)==EXPECTED['old750gap'] and all(b==255 for b in gap),
                'Stage G historical physical gap backup changed — stop')
        found='PASS — historical FM-1_750 gap backup: 16,384 FF bytes (NOT CURRENT 783 CONTENTS)'
    lines=[
        'FM-1 B-BOY BETA 8.9.2 / FM-1_783 — NONVOLATILE STORAGE READINESS',
        '='*78,
        'READ ONLY — NO FIRMWARE GENERATION, FLASH WRITES, DEVICE I/O OR USB.',
        'Installed baseline as reported by user: FM-1_783 + Companion v0.14.30.',
        'Pinned FM-1_783 firmware SHA: '+EXPECTED['firmware'],
        'Pinned compiled source SHA: '+EXPECTED['main'],
        'Pinned FX Stage D SHA: '+EXPECTED['stage'],
        'FWSC/JLFS checksums, current identity, protected VM geometry: PASS',
        'Actual FM-1_783 flash image archive ends at physical 0x93000.',
        'Manufacturer VM starts physical 0x97000, runs to 0xED000.',
        'Proposed gap 0x93000..0x97000: 16,384 bytes; ownership UNPROVEN.',
        'Historical Stage G physical backup: '+found,
        'Gap contents NOW, on FM-1_783: NOT MEASURED.',
        'Performance FW readback service: DISABLED in FM-1_783.',
        'FM-1_783 normal application flash grant remains OTA-only 0xE0000..0xE5000.',
        'Proposed A/B guarded journal capacity: 2 copies x 7,616 bytes.',
        'Every 4KiB sector-end 256B OTA scan window MUST remain erased.',
        'Current BBP1 8-section including FX uses same 7,616-byte bounded record cap.',
        'NO on-device save code or physical write/erase permission enabled.',
        'UPDATER ERASE MAP/PROTECTED OWNERSHIP: NOT YET PROVEN.',
        'RETENTION ACROSS FIRMWARE UPDATE / STOCK RECOVERY: NOT YET PROVEN.',
        'REAL DRIVER XIP/IRQ/WATCHDOG/POWER-CUT VALIDATION: NOT YET DONE.',
    ]
    if project:lines+=['']+audit_optional_project(pathlib.Path(project),model)
    else:lines+=['', 'No .bboyproj passed; record size and FX section not checked against a live saved song.']
    lines+=['', 'DECISION: STAGE J HOST MODEL ONLY. HARDWARE PERSISTENT WRITES: BLOCKED.',
        'Do not use the 16KiB gap as application storage solely because it read FF in 2026 Stage G.',
        'Next proof required: official loader erase/ownership analysis or a legitimately allocated namespace.',
        'Keep known-working FM-1_783 and Mac-saved projects unchanged.']
    return '\n'.join(lines)+'\n'

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--project',type=pathlib.Path,help='Optional existing .bboyproj from Companion')
    args=ap.parse_args()
    try:report=inspect(project=args.project)
    except Exception as e:raise SystemExit(str(e))
    BUILD.mkdir(parents=True,exist_ok=True)
    out=BUILD/'Beta892_Persistence_Readiness.txt'
    out.write_text(report,encoding='utf-8')
    print(report);print('REPORT:',out)
if __name__=='__main__':main()
