#!/usr/bin/env python3
"""Explicit physical BBX2 provisioning & verified NOR readback for FM-1_805 ONLY.

This CLI does NOT flash firmware. A provision replaces no musical project;
Stage BI only permits a previously fully erased user-sound slot, with a HOME
+ SELECT physical chord held during the BEGIN packet. Factory playback stays
in the application during this trial. Any failure STOPs, never auto-retries an
entire flash transaction. Existing BBX1 receipt-only button is unchanged.
"""
from __future__ import annotations
import argparse,hashlib,secrets,sys,time,zlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'companion'))
import bboy_onecopy_wire as wire
IDENTITY='FM-1_805'
STATUS={v:k.upper() for k,v in wire.STATUSES.items()}


def xchg(rx,tx,mido,op,slot,nonce,index=0,payload=b'',timeout=2.0,retries=2):
 frame=wire.packet(op,slot,nonce,index,payload)
 for attempt in range(retries+1):
  tuple(rx.iter_pending()) if attempt==0 else None
  tx.send(mido.Message('sysex',data=frame))
  deadline=time.monotonic()+timeout
  while time.monotonic()<deadline:
   for reply in rx.iter_pending():
    if getattr(reply,'type',None)!='sysex':continue
    raw=bytes(reply.data)
    if raw[:5]!=wire.PFX+bytes((wire.ACK,)):continue
    # READ missing/invalid replies may be 13-byte status; audio readback 77.
    has_audio=op==wire.READ and len(raw)==77
    try:status,data=wire.parse_ack(raw,op=op,slot=slot,nonce=nonce,
                                    index=index,with_audio=has_audio)
    except ValueError as e:
     if 'Stale/wrong-session' in str(e):continue
     raise RuntimeError('Malformed device ACK: '+str(e)) from e
    if status not in (wire.STATUSES['ok'],wire.STATUSES['accepted'],wire.STATUSES['verified']):
     raise RuntimeError(f'STOP device {STATUS.get(status,status)} at op {op:02x} chunk {index}. '
                        'DO NOT RESTART; an interrupted sound slot may be invalid.')
    if op==wire.READ and not has_audio:raise RuntimeError('READ response contained no audio')
    return status,data
   time.sleep(.006)
 raise TimeoutError(f'ACK timeout: op {op:02x}, slot {slot}, index {index}. '
                    'Do not retry the whole transfer after partial NOR writing.')


def probe_ports(inp,out):
 import bboy_usb
 p=bboy_usb.list_ports()
 if inp not in p.inputs or out not in p.outputs:
  raise ValueError('Selected MIDI IN/OUT must be exact FM-1 port names')
 identity=bboy_usb.probe_identity(inp,out,timeout=3.0)
 if identity!=IDENTITY:
  raise RuntimeError(f'STOP: only temporary {IDENTITY} provisioner allowed, connected {identity}. '
                     'No destructive packet sent.')
 return bboy_usb._mido()


def readback(rx,tx,mido,slot,nonce):
 status,_=xchg(rx,tx,mido,wire.READ_BEGIN,slot,nonce,timeout=10.,retries=0)
 if status!=wire.STATUSES['accepted']:raise RuntimeError('Readback not accepted')
 result=bytearray()
 for i in range(wire.COUNT):
  status,chunk=xchg(rx,tx,mido,wire.READ,slot,nonce,index=i,timeout=2.)
  if status!=wire.STATUSES['accepted'] or len(chunk)!=32:raise RuntimeError('Readback incomplete')
  result+=chunk
  if (i+1)%300==0:print(f'READBACK {slot}: {i+1}/{wire.COUNT}',flush=True)
 status,_=xchg(rx,tx,mido,wire.READ_END,slot,nonce,timeout=5.,retries=0)
 if status!=wire.STATUSES['verified']:raise RuntimeError('Readback CRC not verified by FM-1')
 return bytes(result)


def run(args):
 slot=args.slot.upper()
 blob=args.audio.expanduser().read_bytes()
 if len(blob)!=wire.BYTES:raise ValueError('Source audio must be exactly 76,800 bytes of 14,400 Hz 8-bit mu-law')
 digest=hashlib.sha256(blob).hexdigest()
 print('SLOT',slot,'SHA256',digest,'CRC32',format(zlib.crc32(blob)&0xffffffff,'08x'))
 if args.dry_run:
  n=1234;plan=wire.plan_upload(slot,blob,n)
  print('DRY RUN: 2400 BBX2 packets; no MIDI/flash access. Source verified',plan['sha256']);return
 if args.confirm!=f'PROVISION {slot}':
  raise ValueError(f'Requires explicit --confirm "PROVISION {slot}"; no packets sent')
 mido=probe_ports(args.midi_in,args.midi_out)
 print('CONFIRMED:',IDENTITY,'| source:',args.audio)
 print('STOP all transport, go HOME and HOLD HOME + SELECT while BEGIN is sent.')
 print('Factory audio remains playable; sample NOR region must be empty.')
 input('Hold HOME + SELECT on FM-1, then press ENTER to begin. Release after BEGIN ACK. ')
 nonce=secrets.randbelow(16384)
 with mido.open_input(args.midi_in) as rx,mido.open_output(args.midi_out) as tx:
  tuple(rx.iter_pending())
  status,_=xchg(rx,tx,mido,wire.CAPS,slot,nonce)
  if status!=wire.STATUSES['ok']:raise RuntimeError('CAPS failed')
  plan=wire.plan_upload(slot,blob,nonce)
  status,_=xchg(rx,tx,mido,wire.BEGIN,slot,nonce,payload=(zlib.crc32(blob)&0xffffffff).to_bytes(4,'little'),timeout=15.,retries=0)
  if status!=wire.STATUSES['accepted']:raise RuntimeError('BEGIN not accepted')
  print('BEGIN ACCEPTED. Release HOME + SELECT. Upload in progress.')
  for i,pkt in enumerate(plan['data_frames']):
   # Avoid serializing 2400 extra packet objects; per ACK retry guarded by device.
   data=blob[i*32:(i+1)*32]
   status,_=xchg(rx,tx,mido,wire.DATA,slot,nonce,index=i,payload=data)
   if status!=wire.STATUSES['accepted']:raise RuntimeError('DATA not accepted')
   if (i+1)%300==0:print(f'UPLOAD {slot}: {i+1}/{wire.COUNT}',flush=True)
  status,_=xchg(rx,tx,mido,wire.VERIFY,slot,nonce,timeout=15.,retries=0)
  if status!=wire.STATUSES['verified']:raise RuntimeError('FM-1 NOR CRC verify failed')
  print('ON-DEVICE CRC VERIFIED. Committing header last.')
  status,_=xchg(rx,tx,mido,wire.COMMIT,slot,nonce,timeout=10.,retries=0)
  if status!=wire.STATUSES['verified']:raise RuntimeError('Commit failed; stop')
  print('COMMITTED. Reading every byte back from the actual NOR slot.')
  rb=readback(rx,tx,mido,slot,secrets.randbelow(16384))
  result=wire.verify_readback(blob,rb)
  print('PASS: PHYSICAL NOR BYTE-EXACT READBACK',slot,result)
  if args.readback_file:
   target=args.readback_file.expanduser()
   if target.exists():raise FileExistsError('Refuse overwriting readback file: '+str(target))
   with target.open('xb') as f:f.write(rb)
   print('SAVED:',target)


def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--slot',required=True,choices=['A','B','C'])
 p.add_argument('--audio',required=True,type=Path)
 p.add_argument('--midi-in',default='');p.add_argument('--midi-out',default='')
 p.add_argument('--confirm',default='',help='exact PROVISION A/B/C')
 p.add_argument('--readback-file',type=Path)
 p.add_argument('--dry-run',action='store_true')
 args=p.parse_args();run(args)
if __name__=='__main__':main()
