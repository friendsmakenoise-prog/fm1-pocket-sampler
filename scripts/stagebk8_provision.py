#!/usr/bin/env python3
"""BK8 / FM-1_807 -- optional demo preparation, first-time ABC provisioning.

--check and --make-demo are entirely offline. --provision may physically erase
and program ONLY a physically erased, explicitly selected 19-sector slot,
using unmodified Stage BI write-once BBX2 engine and HOME+SELECT. Never retry
an interrupted upload. Provisioned audio is checked byte-for-byte by live NOR
readback, and becomes playable only after a power cycle.
"""
from __future__ import annotations
import argparse, hashlib, importlib.util, json, math, pathlib, sys, zlib
from datetime import datetime, timezone
ROOT=pathlib.Path(__file__).resolve().parents[1]
BUILD=ROOT/'hardware/ac791n/build/stagebk8_abc_first_audio'
FIRMWARE=BUILD/'FM1_BBoy_StageBK8_FM-1_807_ABC_XIP_FIRST_AUDIO_REVIEW_ONLY.fwsc'
PKG_REPORT=BUILD/'StageBK8_Package_Report.json'
SAMPLE_A_HASH='45ccea6483b05a8e0237f0c78aa43443a72ae03b6e9a032e9198bad6cfa6e5e6'
DEMO=pathlib.Path.home()/'Documents/FM1 B-Boy/Prepared Samples/StageBK8_Demos'
READBACK=pathlib.Path.home()/'Documents/FM1 B-Boy/Prepared Samples/StageBK8_Readbacks'
PARENT=ROOT/'scripts/stagebi_provision_test.py'
SERVICE=ROOT/'hardware/ac791n/project/stagebi_provisioner_service.c'
IDENTITY='FM-1_807'

class Stop(Exception):pass

def require(cond,msg):
    if not cond:raise Stop(msg)

def digest(raw):return hashlib.sha256(raw).hexdigest()

def checked_file(path):
    require(not path.is_symlink() and path.is_file(),'Missing or symlinked: '+str(path))
    return path.read_bytes()

def audit_contract(require_firmware=True):
    raw=checked_file(PARENT).decode('utf-8')
    for marker in ("IDENTITY='FM-1_805'",'def run(args):',
                   'status,_=xchg(rx,tx,mido,wire.BEGIN',
                   'status,_=xchg(rx,tx,mido,wire.COMMIT',
                   'rb=readback(rx,tx,mido,slot,secrets.randbelow(16384))',
                   "if args.confirm!=f'PROVISION {slot}'"):
        require(raw.count(marker)==1,'Unexpected Stage BI uploader shape: '+marker)
    s=checked_file(SERVICE).decode('utf-8')
    for marker in ('permission.new_project=stagebi_slot_virgin(frame[7]);',
                   'static int stagebi_slot_virgin(uint8_t slot)',
                   'static int stagebi_hal_read('):
        require(s.count(marker)==1,'Stage BI device gate changed: '+marker)
    if require_firmware:
        meta=json.loads(checked_file(PKG_REPORT))
        fw=checked_file(FIRMWARE)
        require(meta.get('identity')==IDENTITY and
                meta.get('active_NOR_A_B_C_only_when_boot_verified') is True and
                meta.get('original_factory_A_B_C_available_for_fallback') is True,
                'FM807 package report identity/fallback/reader not confirmed')
        require(meta.get('firmware_sha256')==digest(fw),
                'FM807 linked firmware digest changed, do not provision')
        print('PASS: exact locally built FM-1_807 firmware digest matches package report')
    print('PASS: Stage BI write-once/blank-only/physical-confirmation BBX2 source anchors')
    print('PASS: no MIDI or hardware operations during --check / --make-demo')

def ulaw(pcm):
    """G.711 mu-law encoder for offline synthetic demo, signed 16-bit PCM."""
    pcm=max(-32635,min(32635,int(pcm)))
    sign=0x80 if pcm<0 else 0
    mag=abs(pcm)+132
    seg=0
    while mag>0xFF and seg<7:
        mag>>=1;seg+=1
    return (~(sign | (seg<<4) | ((mag>>3)&15)))&255

def make_demo_bytes(slot):
    require(slot in ('B','C'),'Demo slot must be B or C')
    raw=bytearray(76800)
    # Deliberately recognisable DIFFERENT sounds; mono, 14400 Hz, 5.333 s.
    # B: rounded low alternating note bursts; C: bright, short stepped beeps.
    for i in range(len(raw)):
        t=i/14400.0
        beat=(t*2.0)%1.0
        if slot=='B':
            freq=155 if int(t*2)%2==0 else 196
            envelope=(1.0-beat)**2.8
            val=(math.sin(2*math.pi*freq*t)+0.3*math.sin(4*math.pi*freq*t))*9500*envelope
        else:
            note=(int(t*4)%4)
            freq=(523,659,784,988)[note]
            envelope=max(0.0,1.0-((t*4)%1.0)*4.5)**1.8
            val=(math.sin(2*math.pi*freq*t)+.25*math.sin(6*math.pi*freq*t))*9000*envelope
        raw[i]=ulaw(val)
    return bytes(raw)

def make_demo():
    audit_contract(require_firmware=False)
    require(not DEMO.is_symlink(),'Demo output dir may not be symlink')
    DEMO.mkdir(parents=True,exist_ok=True)
    for slot in ('B','C'):
        p=DEMO/('BK8_Proof_'+slot+'.ulaw')
        b=make_demo_bytes(slot)
        if p.exists():
            require(p.read_bytes()==b,'Existing demo differs; will not overwrite: '+str(p))
        else:
            with p.open('xb') as f:f.write(b)
        print(f'PASS: {p} | {len(b)} bytes | SHA256 {digest(b)} | CRC32 {zlib.crc32(b)&0xffffffff:08x}')
    print('Demo files are OFFLINE ONLY. They are NOT installed onto the FM-1.')

def run_provision(slot,audio,port,confirm):
    require(slot in ('A','B','C'),'Invalid slot')
    require(confirm==f'PROVISION {slot} ON FM807',
            f'Requires --confirm "PROVISION {slot} ON FM807"; nothing sent')
    require(bool(port),'Explicit MIDI port required')
    audit_contract(require_firmware=True)
    data=checked_file(audio)
    require(len(data)==76800,'Audio must be exactly 76,800 bytes / 14,400 Hz G.711 mu-law mono')
    require(any(x!=0xff for x in data),'Audio appears entirely silent; refusing unclear test')
    if slot=='A':
        require(digest(data)==SAMPLE_A_HASH,'A requires EXACT proven custom Sample A; use correct A.ulaw')
    print(f'SLOT {slot}, 76800 bytes SHA256 {digest(data)}, CRC32 {zlib.crc32(data)&0xffffffff:08x}')
    print('WARNING: This physically erases/programs the selected slot IF and ONLY IF it is blank.')
    print('STOP if the device reports LOCKED, error or interruption; NEVER retry a partial write.')
    print('Use only after separate independent review and installation of FM-1_807.')
    spec=importlib.util.spec_from_file_location('_bk8_original_BI',PARENT)
    require(spec is not None and spec.loader is not None,'Cannot load original Stage BI uploader')
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    require(module.IDENTITY=='FM-1_805','Original Stage BI identity unexpectedly changed')
    module.IDENTITY=IDENTITY
    require(not READBACK.is_symlink(),'Readback output dir may not be symlink')
    READBACK.mkdir(parents=True,exist_ok=True)
    timestamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    dst=READBACK/f'FM807_{slot}_BK8_Physical_{timestamp}.ulaw'
    args=argparse.Namespace(slot=slot,audio=audio,dry_run=False,confirm=f'PROVISION {slot}',
                            midi_in=port,midi_out=port,readback_file=dst)
    # Existing upload is interactive, write-once, commit-last, and performs
    # a full NOR readback before returning. Never automatically retry it.
    module.run(args)
    rb=checked_file(dst)
    require(rb==data,'After-upload physical NOR readback mismatch')
    p=READBACK/f'BK8_Provis_{slot}_{timestamp}.json'
    with p.open('x') as f:
        json.dump({'stage':'BK8','result':'PASS: LIVE NOR PROVISION + READBACK MATCH',
                   'slot':slot,'device_identity':IDENTITY,'bytes':len(rb),
                   'sha256':digest(rb),'crc32':f'{zlib.crc32(rb)&0xffffffff:08x}',
                   'next':'Power cycle FM807 to activate NOR slot; test sound',
                   'firmware_flash_performed':False},f,indent=2)
        f.write('\n')
    print('PASS: PHYSICAL NOR AUDIO EXACT. POWER CYCLE, THEN LISTEN:',slot)
    print('SEND ONLY JSON:',p)

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    g=ap.add_mutually_exclusive_group(required=True)
    g.add_argument('--check',action='store_true')
    g.add_argument('--make-demo',action='store_true')
    g.add_argument('--provision',action='store_true')
    ap.add_argument('--slot',choices=('A','B','C'))
    ap.add_argument('--audio',type=pathlib.Path)
    ap.add_argument('--port',default='Felucca')
    ap.add_argument('--confirm',default='')
    a=ap.parse_args(argv)
    try:
        if a.make_demo:make_demo()
        elif a.check:audit_contract(require_firmware=True)
        else:
            require(a.slot is not None and a.audio is not None,
                    '--provision requires --slot and --audio')
            run_provision(a.slot,a.audio.expanduser(),a.port,a.confirm)
        return 0
    except (Stop,RuntimeError,OSError,ValueError) as exc:
        print('STOP BK8:',exc,file=sys.stderr)
        return 1
if __name__=='__main__':sys.exit(main())
