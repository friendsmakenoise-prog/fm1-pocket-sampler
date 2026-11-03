"""B-Boy Beta 1.0.0 — real BBX2 A/B/C replacement client for *future* FM-1_811.

FM808/F810 are strictly rejected for replacement. Existing FM808 samples,
Companion, and the firmware updater are never changed by this module.
Read-before-write is verified and persisted before any destructive BEGIN.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import secrets
import sys
import time
import zlib

IDENTITY='FM-1_811'
SLOTS='ABC'
BACKUP_ROOT=Path.home()/'Documents/FM1 B-Boy/Beta1.0.0_Sample_Backups'
class Stop(RuntimeError):pass

def need(ok,reason):
    if not ok:raise Stop(reason)
def digest(x):return hashlib.sha256(x).hexdigest()
def modules():
    import bboy_onecopy_wire as wire
    import bboy_usb
    need(wire.PFX==b'\x7d\x42\x42\x03' and wire.COUNT==2400 and wire.BYTES==76800,
         'BBX2 0x03 frame contract changed')
    return wire,bboy_usb

def custom_begin(wire,slot,nonce,blob,mode):
    """New replace opcodes are distinct from the old blank-only 0x21 BEGIN."""
    need(mode in ('backup-replace','replace-anyway'),'invalid occupied-slot mode')
    x=bytearray(wire.packet(wire.BEGIN,slot,nonce,payload=(zlib.crc32(blob)&0xffffffff).to_bytes(4,'little')))
    x[4]=0x29 if mode=='backup-replace' else 0x2a
    x[-1]=(127-(sum(x[:-1])&127))&127
    need((sum(x)&127)==127,'custom BEGIN checksum error')
    return bytes(x)

def prepare(path:Path)->bytes:
    path=Path(path).expanduser()
    need(path.is_file() and not path.is_symlink(),'sample missing/symlinked: '+str(path))
    if path.suffix.lower()=='.ulaw':
        data=path.read_bytes()
    elif path.suffix.lower()=='.wav':
        import bboy_swap_staging as staging
        data,info=staging.wav_to_ulaw(path,trim=False)
    else:raise Stop('Select a PCM .wav or 76,800-byte .ulaw file')
    need(len(data)==76800,'sample must have exactly 76,800 bytes')
    return data

def preview(slot,source):
    need(slot in SLOTS,'slot must be A/B/C')
    data=prepare(Path(source))
    return {'beta':'1.0.0','slot':slot,'source':str(source),'prepared_bytes':len(data),
            'sha256':digest(data),'crc32':f'{zlib.crc32(data)&0xffffffff:08x}',
            'seconds':round(len(data)/14400,3),
            'target_firmware':IDENTITY,'hardware_unchanged':True}

def _exchange(rx,tx,mido,wire,slot,op,nonce,*,index=0,data=b'',mode=None,timeout=3.0,retry=False):
    if mode:
        body=custom_begin(wire,slot,nonce,data,mode)
        expected_op=wire.BEGIN
    else:
        body=wire.packet(op,slot,nonce,index,data)
        expected_op=op
    for attempt in range(2 if retry else 1):
        if attempt==0:tuple(rx.iter_pending())
        tx.send(mido.Message('sysex',data=body))
        deadline=time.monotonic()+timeout
        while time.monotonic()<deadline:
            for msg in rx.iter_pending():
                if getattr(msg,'type',None)!='sysex':continue
                raw=bytes(msg.data)
                if not raw.startswith(wire.PFX+bytes((wire.ACK,))):continue
                has_audio=(op==wire.READ and len(raw)==77)
                try:
                    status,returned=wire.parse_ack(raw,op=expected_op,slot=slot,nonce=nonce,
                                                    index=index,with_audio=has_audio)
                except ValueError as e:
                    if 'Stale/wrong-session' in str(e):continue
                    raise Stop('malformed device acknowledgement: '+str(e)) from e
                if status==wire.STATUSES['missing'] and op==wire.READ_BEGIN:
                    return status,b''
                need(status in (wire.STATUSES['ok'],wire.STATUSES['accepted'],wire.STATUSES['verified']),
                     'device refused transfer: status '+str(status)+' at opcode '+hex(op)+' index '+str(index))
                if op==wire.READ:need(has_audio and len(returned)==32,'readback returned no sample')
                return status,returned
            time.sleep(.006)
    raise Stop(f'No ACK for op {op:02x} packet {index}. Do not restart after a partial write.')

def _read(rx,tx,mido,wire,slot,progress=None):
    nonce=secrets.randbelow(16383)+1
    status,_=_exchange(rx,tx,mido,wire,slot,wire.READ_BEGIN,nonce,timeout=12)
    if status==wire.STATUSES['missing']:return None
    need(status==wire.STATUSES['accepted'],'READ_BEGIN not accepted')
    result=bytearray()
    for index in range(wire.COUNT):
        status,chunk=_exchange(rx,tx,mido,wire,slot,wire.READ,nonce,index=index,retry=True)
        need(status==wire.STATUSES['accepted'],'READ failed')
        result+=chunk
        if progress and index%120==119:progress('Reading '+slot,index+1,wire.COUNT)
    status,_=_exchange(rx,tx,mido,wire,slot,wire.READ_END,nonce,timeout=10)
    need(status==wire.STATUSES['verified'] and len(result)==wire.BYTES,'NOR readback stream invalid')
    return bytes(result)

def _save_backup(slot,data:bytes,folder:Path):
    need(len(data)==76800,'invalid NOR backup length')
    folder=Path(folder).expanduser()
    need(not folder.is_symlink(),'backup root is symlink')
    folder.mkdir(parents=True,exist_ok=True)
    tag=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    sub=folder/('Beta100_'+slot+'_'+tag)
    sub.mkdir(mode=0o700,exist_ok=False)
    dst=sub/(slot+'.ulaw');dst.write_bytes(data)
    record={'format':'BBOY-BETA-1.0.0-NOR-BACKUP','source_firmware':IDENTITY,
            'slot':slot,'bytes':len(data),'sha256':digest(data),
            'crc32':f'{zlib.crc32(data)&0xffffffff:08x}',
            'device_readbacks_agreed':True}
    (sub/'manifest.json').write_text(json.dumps(record,indent=2)+'\n')
    need(dst.read_bytes()==data and digest(dst.read_bytes())==record['sha256'],
         'saved backup verification failed; no write allowed')
    return sub

def send(slot:str,source:Path,port:str,choice:str,typed:str,progress=None,
         backup_dir:Path=BACKUP_ROOT,begin_confirm=None):
    """No live update is possible until future identity FM-1_811 is installed.

    Backup + Replace downloads A/B/C data twice and persists it BEFORE BEGIN.
    Replace Anyway still requires the device's physical HOME+SELECT gesture.
    A missing/invalid slot is NEVER treated as blank by Companion; the device
    must independently prove every byte is FF before accepting old BEGIN.
    """
    need(slot in SLOTS,'choose one sample A, B or C')
    need(choice in ('backup-replace','replace-anyway'),'choose explicit replacement mode')
    need(typed==('BACK UP AND REPLACE '+slot if choice=='backup-replace' else 'REPLACE ANYWAY '+slot),
         'explicit confirmation phrase does not match')
    data=prepare(source)
    wire,usb=modules()
    ports=usb.list_ports()
    need(port in ports.inputs and port in ports.outputs,'select exact USB MIDI IN/OUT')
    ident=usb.probe_identity(port,port,timeout=3)
    need(ident==IDENTITY, f'{ident}: Sample swapping requires firmware {IDENTITY}. '
         'FM808/FM810 cannot safely replace occupied samples.')
    mido=usb._mido()
    with mido.open_input(port) as rx,mido.open_output(port) as tx:
        existing=_read(rx,tx,mido,wire,slot,progress)
        if existing is not None and choice=='backup-replace':
            again=_read(rx,tx,mido,wire,slot,progress)
            need(again==existing,'two physical sample reads disagreed; refuse erase')
            saved=_save_backup(slot,existing,backup_dir)
            print('VERIFIED BACKUP SAVED:',saved,flush=True)
        if existing is None:
            print('No valid sample header. Device must prove the entire slot FF before provisioning.',flush=True)
        print('On FM-1: stop playback, go HOME, hold HOME + SELECT during BEGIN.',flush=True)
        if begin_confirm is None:
            input('Hold HOME+SELECT, then press ENTER on Mac to issue the one destructive BEGIN. ')
        else:begin_confirm()
        nonce=secrets.randbelow(16383)+1
        status,_=_exchange(rx,tx,mido,wire,slot,wire.CAPS,nonce)
        need(status==wire.STATUSES['ok'],'BBX2 CAPS refused')
        if existing is None:
            status,_=_exchange(rx,tx,mido,wire,slot,wire.BEGIN,nonce,
                               data=(zlib.crc32(data)&0xffffffff).to_bytes(4,'little'),timeout=15)
        else:
            status,_=_exchange(rx,tx,mido,wire,slot,wire.BEGIN,nonce,
                               data=data,mode=choice,timeout=15)
        need(status==wire.STATUSES['accepted'],'BEGIN was not accepted; no DATA permitted')
        print('BEGIN ACCEPTED. Release HOME + SELECT.',flush=True)
        for i in range(wire.COUNT):
            part=data[i*32:(i+1)*32]
            status,_=_exchange(rx,tx,mido,wire,slot,wire.DATA,nonce,index=i,data=part,retry=True)
            need(status==wire.STATUSES['accepted'],'DATA rejected; do not retry whole upload')
            if progress and i%120==119:progress('Sending '+slot,i+1,wire.COUNT)
        status,_=_exchange(rx,tx,mido,wire,slot,wire.VERIFY,nonce,timeout=15)
        need(status==wire.STATUSES['verified'],'physical NOR CRC verification failed')
        status,_=_exchange(rx,tx,mido,wire,slot,wire.COMMIT,nonce,timeout=15)
        need(status==wire.STATUSES['verified'],'commit failed')
        received=_read(rx,tx,mido,wire,slot,progress)
        need(received==data,'physical NOR readback differs from uploaded sample')
        print('PASS: sample '+slot+' physically written and byte-exact verified. Power-cycle before playing.',flush=True)
        return {'slot':slot,'sha256':digest(data),'readback_verified':True,'requires_reboot':True}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--slot',required=True,choices=list(SLOTS))
    p.add_argument('--sample',required=True,type=Path)
    p.add_argument('--send',action='store_true',help='LIVE destructive action; requires FM-1_811')
    p.add_argument('--mode',choices=['backup-replace','replace-anyway'],default='backup-replace')
    p.add_argument('--port',default='Felucca');p.add_argument('--confirm',default='')
    args=p.parse_args(argv)
    try:
        if not args.send:
            print(json.dumps(preview(args.slot,args.sample),indent=2))
            print('PREVIEW ONLY; FM808 untouched. Add --send only after FM-1_811 installation.')
        else:send(args.slot,args.sample,args.port,args.mode,args.confirm)
        return 0
    except (Stop,ValueError,OSError,ImportError,EOFError) as exc:
        print('STOP Beta 1.0.0:',exc,file=sys.stderr)
        return 1
if __name__=='__main__':raise SystemExit(main())
