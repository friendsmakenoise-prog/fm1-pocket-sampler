"""Virtual-only CRC32 inventory. No production port access or restore bypass."""
import secrets
import time
import zlib
import bboy_beta183_drum_bulk_wire as old
BANK_CRC,DRUM_CRC=0x2e,0x2f
def packet(op,nonce,item):
    old.need(type(op) is int and op in (BANK_CRC,DRUM_CRC),"checksum-only opcode")
    old.need(type(nonce) is int and 1<=nonce<16384,"nonce")
    old.need(type(item) is int and 0<=item<(4 if op==BANK_CRC else 56),"fixed bank/sector")
    p=old.PREFIX+bytes((op,nonce&127,nonce>>7,item,0,0,0))
    return p+bytes((old.checksum(p),))
def parse(raw,op,nonce,item):
    packet(op,nonce,item);raw=bytes(raw)
    old.need(old.belongs_to_session(raw,op=op,nonce=nonce,sector=item,index=0)
             and len(raw)==21 and all(x<128 for x in raw)
             and sum(raw)&127==127 and raw[11]==old.ACCEPT,"invalid checksum reply")
    p=raw[12:-1];old.need(len(p)==8 and all(x<16 for x in p),"bad CRC encoding")
    return int.from_bytes(bytes((p[i]<<4)|p[i+1] for i in range(0,8,2)),"little")
def exchange(rx,tx,mido,op,nonce,item,*,monotonic=None,sleep=None):
    monotonic=monotonic or time.monotonic;sleep=sleep or time.sleep
    tuple(rx.iter_pending());tx.send(mido.Message("sysex",data=packet(op,nonce,item)))
    end=monotonic()+4.
    while monotonic()<end:
        for msg in rx.iter_pending():
            if getattr(msg,"type",None)!="sysex":continue
            raw=bytes(msg.data)
            if old.belongs_to_session(raw,op=op,nonce=nonce,sector=item,index=0):
                return parse(raw,op,nonce,item)
        sleep(.002)
    raise RuntimeError("B187 checksum timeout; no retry/fallback")
def inventory(rx,tx,mido):
    nonce=secrets.randbelow(16383)+1
    return {"banks":tuple(exchange(rx,tx,mido,BANK_CRC,nonce,i) for i in range(4)),
            "drum_sectors":tuple(exchange(rx,tx,mido,DRUM_CRC,nonce,i) for i in range(56)),
            "advisory_only":True,"physical_backup_verified":False}
def compare(inv,verified_source):
    """Only identify candidate differences; matching CRC is NOT exact equality."""
    old.need(inv.get("advisory_only") is True,"invalid checksum inventory")
    bank=[verified_source["samples"][s] for s in "ABC"]+[verified_source["dx7_bass"]]
    drum=verified_source["drum_raw"]
    old.need([len(b) for b in bank]==[76800,76800,76800,8192] and len(drum)==229376,
             "incomplete source data")
    old.need(len(inv["banks"])==4 and len(inv["drum_sectors"])==56,"incomplete inventory")
    return {"candidate_changed_banks":[i for i,b in enumerate(bank) if zlib.crc32(b)!=inv["banks"][i]],
            "candidate_changed_drum_sectors":[i for i in range(56)
              if zlib.crc32(drum[i*4096:(i+1)*4096])!=inv["drum_sectors"][i]],
            "exact_equality_proven":False,"write_authorized":False}
