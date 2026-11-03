"""B-BOY Beta 1.0.1 — explicit recovery of MARKED interrupted A/B/C transfers.

Uses the same known BBX2 0x03 wire as Beta 1.0.0. No update tool.
Does not enable any writes on FM808 or FM810. A missing BBF1 header alone
never authorises recovery; the *device* must validate its Beta 1.0.1 marker.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import secrets
import sys
import zlib
import beta100_sample_swap as base

IDENTITY='FM-1_811'
OP_RECOVER=0x2b


def verified_backup(path: Path,slot: str)->bytes:
    """Accept authentic Beta100 snapshot or the earlier triple-read BK11M set.

    This validates *local* hash provenance; the firmware independently demands
    an owned interrupted-state marker and physical HOME+SELECT. Neither proof
    substitutes for the other.
    """
    path=Path(path).expanduser()
    base.need(slot in 'ABC','invalid recovery slot')
    base.need(path.is_file() and not path.is_symlink() and path.name==slot+'.ulaw',
              'select backed-up '+slot+'.ulaw, not an arbitrary file')
    data=path.read_bytes()
    base.need(len(data)==76800,'incomplete recovery sample')
    beta100=path.with_name('manifest.json')
    bk11m=path.with_name('BK11M_Backup_Manifest.json')
    base.need(beta100.is_file()!=bk11m.is_file(),'require exactly one known backup manifest')
    if beta100.is_file():
        m=json.loads(beta100.read_text())
        base.need(m.get('format')=='BBOY-BETA-1.0.0-NOR-BACKUP' and
                  m.get('slot')==slot and m.get('device_readbacks_agreed') is True and
                  m.get('bytes')==76800 and m.get('sha256')==base.digest(data) and
                  m.get('crc32')==f'{zlib.crc32(data)&0xffffffff:08x}',
                  'Beta100 backup manifest invalid or mismatched')
    else:
        m=json.loads(bk11m.read_text())
        base.need(m.get('stage')=='BK11M' and
                  m.get('kind')=='LIVE_PHYSICAL_FM808_ABC_BACKUP' and
                  m.get('source_firmware_identity')=='FM-1_808' and
                  m.get('complete') is True and m.get('double_device_readback') is True and
                  set(m.get('slots',{}))==set('ABC'),
                  'BK11M backup manifest invalid')
        # Verify ALL three backed-up sounds, not just the current slot.
        for ch in 'ABC':
            row=m['slots'][ch]
            p=path.parent/(ch+'.ulaw')
            base.need(row.get('filename')==p.name and row.get('bytes')==76800 and
                      p.is_file() and not p.is_symlink(),'BK11M slot '+ch+' missing')
            sample=p.read_bytes()
            base.need(len(sample)==76800 and row.get('sha256')==base.digest(sample) and
                      row.get('crc32')==f'{zlib.crc32(sample)&0xffffffff:08x}',
                      'BK11M slot '+ch+' digest mismatch')
    return data


def recovery_begin(wire,slot:str,nonce:int,prepared:bytes):
    payload=(zlib.crc32(prepared)&0xffffffff).to_bytes(4,'little')
    body=bytearray(wire.packet(wire.BEGIN,slot,nonce,payload=payload))
    body[4]=OP_RECOVER
    body[-1]=(127-(sum(body[:-1])&127))&127
    base.need(len(body)==20 and (sum(body)&127)==127 and all(b<128 for b in body),
              'invalid recovery packet')
    return bytes(body)


def recover(slot:str,backup:Path,port:str,typed:str,progress=None,begin_confirm=None):
    base.need(slot in 'ABC' and typed=='RECOVER '+slot,
              'requires exact phrase RECOVER '+slot)
    prepared=verified_backup(backup,slot) # Before *any* MIDI access
    wire,usb=base.modules()
    ports=usb.list_ports()
    base.need(port in ports.inputs and port in ports.outputs,'USB MIDI IN/OUT port missing')
    ident=usb.probe_identity(port,port,timeout=3)
    base.need(ident==IDENTITY,'Requires FM-1_811 Beta 1.0.1; got '+repr(ident))
    mido=usb._mido()
    with mido.open_input(port) as rx,mido.open_output(port) as tx:
        # If a valid sound exists, never allow a recovery write.
        old=base._read(rx,tx,mido,wire,slot,progress)
        base.need(old is None,'Valid sample present; recovery is not permitted')
        if begin_confirm is None:
            input('Stop transport and hold HOME+SELECT. Press ENTER to RECOVER '+slot+'. ')
        else:begin_confirm()
        nonce=secrets.randbelow(16383)+1
        status,_=base._exchange(rx,tx,mido,wire,slot,wire.CAPS,nonce)
        base.need(status==wire.STATUSES['ok'],'BBX2 CAPS not accepted')
        # Existing device parser replies with BEGIN opcode 0x21 to custom 0x2B.
        packet=recovery_begin(wire,slot,nonce,prepared)
        tx.send(mido.Message('sysex',data=packet))
        import time
        end=time.monotonic()+15
        accepted=False
        while time.monotonic()<end:
            for response in rx.iter_pending():
                if getattr(response,'type',None)!='sysex':continue
                raw=bytes(response.data)
                if not raw.startswith(wire.PFX+bytes((wire.ACK,))):continue
                try:
                    status,_=wire.parse_ack(raw,op=wire.BEGIN,slot=slot,nonce=nonce)
                except ValueError as exc:
                    if 'Stale/wrong-session' in str(exc):continue
                    raise base.Stop('Malformed recovery acknowledgement: '+str(exc)) from exc
                base.need(status==wire.STATUSES['accepted'],
                          'Device rejected RECOVER: no valid owned interruption marker, or no button confirmation')
                accepted=True;break
            if accepted:break
            time.sleep(.006)
        base.need(accepted,'No RECOVER BEGIN acknowledgement. Do not restart transfer.')
        print('RECOVER BEGIN ACK. Release HOME+SELECT.',flush=True)
        for i in range(wire.COUNT):
            chunk=prepared[32*i:32*(i+1)]
            status,_=base._exchange(rx,tx,mido,wire,slot,wire.DATA,nonce,
                                    index=i,data=chunk,retry=True)
            base.need(status==wire.STATUSES['accepted'],'Recovery DATA rejected')
            if progress and i%120==119:progress('Recovering '+slot,i+1,wire.COUNT)
        status,_=base._exchange(rx,tx,mido,wire,slot,wire.VERIFY,nonce,timeout=15)
        base.need(status==wire.STATUSES['verified'],'Physical NOR recovery CRC mismatch')
        status,_=base._exchange(rx,tx,mido,wire,slot,wire.COMMIT,nonce,timeout=15)
        base.need(status==wire.STATUSES['verified'],'Recovery commit failed')
        readback=base._read(rx,tx,mido,wire,slot,progress)
        base.need(readback==prepared,'Recovery NOR readback differs from backup')
    return {'result':'RECOVERED_AND_BYTE_EXACT','slot':slot,'sha256':base.digest(prepared),
            'bytes':76800,'reboot_required':True}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--slot',required=True,choices=list('ABC'))
    p.add_argument('--backup-file',required=True,type=Path)
    p.add_argument('--port',default='Felucca')
    p.add_argument('--recover',action='store_true')
    p.add_argument('--confirm',default='')
    args=p.parse_args()
    try:
        data=verified_backup(args.backup_file,args.slot)
        if not args.recover:
            print('PASS verified A/B/C sample backup:',args.slot,base.digest(data))
            print('NO DEVICE ACCESS. To start explicit recovery, use --recover --confirm "RECOVER '+args.slot+'"')
        else:
            print(json.dumps(recover(args.slot,args.backup_file,args.port,args.confirm),indent=2))
        return 0
    except (base.Stop,OSError,ValueError,RuntimeError,ImportError,EOFError,KeyboardInterrupt) as exc:
        print('STOP Beta 1.0.1:',exc,file=sys.stderr)
        return 1
if __name__=='__main__':raise SystemExit(main())
