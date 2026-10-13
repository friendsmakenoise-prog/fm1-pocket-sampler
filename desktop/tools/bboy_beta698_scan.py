#!/usr/bin/env python3
"""B-Boy FM-1_993: 960 bounded page READ-ONLY USB requests across 240KiB.

Each request reads at most 256 bytes in the device (when music is stopped) and
receives only byte counts + FNV32. This never writes, erases, allocates, enables
sample storage, or treats all-FF as free space. Stop with Ctrl-C at any time.
"""
from __future__ import annotations
import argparse
import datetime as dt
import importlib
from pathlib import Path
import sys
import time
import secrets
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bboy_beta697_probe as old

REQ=old.MAGIC+(0x03,)
REPLY=old.MAGIC+(0x43,)
SITES=old.SITES
PAGES_PER_SLOT=320
PAGE_BYTES=256
PAGES_PER_SECTOR=16
TOTAL_PAGES=3*PAGES_PER_SLOT
TIMEOUT_S=3.0


def page_address(slot,page):
    if type(slot)!=int or type(page)!=int or slot not in range(3) or page not in range(PAGES_PER_SLOT):
        raise ValueError('slot/page outside approved fixed 240KiB region')
    return SITES[slot]+PAGE_BYTES*page


def make_request(nonce,slot,page):
    page_address(slot,page)
    if len(nonce)!=2 or any(type(x)!=int or not 0<=x<128 for x in nonce):
        raise ValueError('invalid MIDI nonce')
    return list(REQ+tuple(nonce)+(slot,page&127,(page>>7)&127))


def parse_page(data,nonce,slot,page):
    data=tuple(data)
    if len(data)!=22 or data[:5]!=REPLY:
        raise old.ProtocolError('unexpected page reply length or opcode')
    if data[5:7]!=tuple(nonce) or data[7]!=slot or data[8]+128*data[9]!=page:
        raise old.ProtocolError('stale, wrong-site or wrong-page reply')
    if not old.checksum_valid(data):
        raise old.ProtocolError('bad page reply checksum')
    status,chip=data[10:12]
    ff=data[12]+(data[13]<<7)
    zero=data[14]+(data[15]<<7)
    fnv=old.decode_u32_7(data[16:21])
    if status not in range(4) or chip not in (0,1) or ff>256 or zero>256 or ff+zero>256:
        raise old.ProtocolError('invalid read state or counts')
    if status !=0 and (ff or zero or fnv):
        raise old.ProtocolError('failed read returned data')
    if status==0 and chip!=1:
        raise old.ProtocolError('read without verified JEDEC')
    if status==0 and ff==256 and (zero!=0 or fnv!=FNV_ALL_FF):
        raise old.ProtocolError('all-FF page count/hash inconsistent')
    return {'slot':slot,'page':page,'address':page_address(slot,page),
            'status':status,'jedec':chip,'ff':ff,'zero':zero,'non_ff':256-ff if status==0 else None,'fnv32':fnv}


def fnv_bytes(b):
    x=2166136261
    for v in b:x=((x^v)*16777619)&0xffffffff
    return x

FNV_ALL_FF=fnv_bytes(bytes([255])*256)


def request_page(mido,midi_in,midi_out,nonce,slot,page):
    list(midi_in.iter_pending())
    midi_out.send(mido.Message('sysex',data=make_request(nonce,slot,page)))
    deadline=time.monotonic()+TIMEOUT_S
    while time.monotonic()<deadline:
        for msg in midi_in.iter_pending():
            if msg.type!='sysex':continue
            data=tuple(msg.data)
            if data[:5]!=REPLY:continue
            if len(data)<10 or data[5:7]!=tuple(nonce):continue
            return parse_page(data,nonce,slot,page)
        time.sleep(0.008)
    raise old.ProtocolError(f'No page response for slot {slot}, page {page}; scan halted')


def summarize(results):
    sectors=[]
    for slot in range(3):
        for sect in range(20):
            rows=[v for v in results if v['slot']==slot and sect*16<=v['page']<(sect+1)*16 and v['status']==0]
            addr=SITES[slot]+sect*4096
            if len(rows)==16:
                ff=sum(v['ff'] for v in rows)
                zero=sum(v['zero'] for v in rows)
                sectors.append((slot,sect,addr,'ALL-FF' if ff==4096 else 'NON-FF',len(rows),4096-ff,zero))
            else:
                sectors.append((slot,sect,addr,'INCOMPLETE',len(rows),None,None))
    return sectors


def report_text(started,in_name,out_name,caps,results,problem):
    sectors=summarize(results)
    complete=len(results)==TOTAL_PAGES and all(x['status']==0 for x in results)
    all_ff=complete and all(s[3]=='ALL-FF' for s in sectors)
    header=[
        'FM-1 B-BOY BETA 6.9.8 / FM-1_993 — READ-ONLY VM PAGE SURVEY',
        '=================================================================',
        'UTC: '+started,
        'MIDI IN: '+str(in_name),'MIDI OUT: '+str(out_name),
        'Firmware USB command: non-commercial SysEx opcode 0x03, 256 bytes/read',
        'Addresses: 0xA0000–0xDC000; three 80KiB third-party sample candidates',
        'SCAN IS NOT OWNERSHIP OR WRITE AUTHORISATION. Zero flash writes/erases requested.',
        'No application samples, presets, projects or manufacturer VM ownership proved.',
        'Existing OTA stage 0xE0000–0xE5000 and USR/BTIF excluded.',
        '',
        f'Pages completed: {len(results)}/{TOTAL_PAGES} = {len(results)*256}/{TOTAL_PAGES*256} bytes',
        'All candidate pages checked: '+('YES' if complete else 'NO'),
        'All checked bytes FF: '+('YES' if all_ff else ('NO' if complete else 'UNKNOWN (incomplete)')),
        'Authorised persistent sample capacity: 0 bytes',
    ]
    if caps:
        header+=['GET_CAPS: JEDEC='+str(caps['flash_ok'])+', flash='+str(caps['flash_bytes'])+
                 ', VM=0x%X..0x%X'%(caps['vm_start'],caps['vm_end'])+
                 ', writable='+str(caps['verified_writable_bytes'])]
    if problem:header+=['STOP REASON: '+str(problem)]
    header+=['','SECTOR TABLE (each 4,096 bytes; 16 individually checked 256-byte pages)',
             'SLOT SECTOR ADDRESS STATUS PAGES NON_FF ZERO']
    for slot,sect,addr,state,n,nonff,zero in sectors:
        header.append(f'{slot} {sect:02d} 0x{addr:05X} {state} {n}/16 {nonff if nonff is not None else "?"} {zero if zero is not None else "?"}')
    header+=['','PAGE DETAILS (counts/fingerprints only, not raw data)',
             'SLOT PAGE ADDRESS FF ZERO FNV32']
    for row in results:
        header.append(f"{row['slot']} {row['page']:03d} 0x{row['address']:05X} {row['ff']} {row['zero']} 0x{row['fnv32']:08X}")
    header+=['','FINAL: NO FLASH WRITES/ERASES AUTHORISED; REPORT IS EVIDENCE ONLY.']
    return '\n'.join(header)+'\n'


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',help='Exact named FM-1 input port')
    parser.add_argument('--output',help='Exact named FM-1 output port')
    parser.add_argument('--max-pages',type=int,default=TOTAL_PAGES,help='1–960 pages; partial smoke test only')
    parser.add_argument('--report',default='hardware/ac791n/build/Beta698_Physical_VM_Page_Survey.txt')
    args=parser.parse_args(argv)
    if not 1<=args.max_pages<=TOTAL_PAGES:parser.error('pages must be 1..960')
    started=dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
    try:
        mido=importlib.import_module('mido');importlib.import_module('rtmidi')
        in_name,out_name=old.select_ports(mido,args.input,args.output)
    except (ImportError,old.ProtocolError) as exc:
        print('STOP: MIDI setup failed:',exc,file=sys.stderr)
        return 2
    print('FM-1_993 / Beta 6.9.8 READ-ONLY VM PAGE SURVEY')
    print('MIDI IN:',in_name,'| MIDI OUT:',out_name)
    print('Stop transport; release all keys and previews; close Companion.')
    print('Up to',args.max_pages,'requests, 256 bytes on-device per request; no writes or erases.')
    print('Every error stops the scan. Ctrl-C halts and retains partial report.')
    if input('Type YES to start the read-only survey: ').strip()!='YES':
        print('Cancelled before USB access.');return 0
    caps=None;results=[];problem=None
    try:
        with mido.open_input(in_name) as midi_in, mido.open_output(out_name) as midi_out:
            nonce=old.get_nonce()
            caps=old.request_reply(mido,midi_in,midi_out,old.make_request(1,nonce),1,nonce)
            print('GET_CAPS OK; persistent sample bytes authorised:',caps['verified_writable_bytes'])
            for idx in range(args.max_pages):
                slot,page=divmod(idx,PAGES_PER_SLOT)
                nonce=old.get_nonce()
                v=request_page(mido,midi_in,midi_out,nonce,slot,page)
                if v['status']:
                    raise old.ProtocolError(f"slot={slot} page={page} returned status={v['status']}; STOP")
                results.append(v)
                if len(results)%16==0 or len(results)==args.max_pages:
                    nonff=sum(x['non_ff'] for x in results)
                    print(f'Pages {len(results)}/{args.max_pages} scanned; non-FF bytes: {nonff}')
                time.sleep(0.02)
    except (KeyboardInterrupt,OSError,RuntimeError,old.ProtocolError) as exc:
        problem='User interrupted' if isinstance(exc,KeyboardInterrupt) else str(exc)
        print('STOP:',problem,file=sys.stderr)
    report=Path(args.report)
    report.parent.mkdir(parents=True,exist_ok=True)
    report.write_text(report_text(started,in_name,out_name,caps,results,problem),encoding='utf-8')
    print('Saved:',report.resolve())
    return 0 if len(results)==TOTAL_PAGES and problem is None else (2 if problem else 1)

if __name__=='__main__':raise SystemExit(main())
