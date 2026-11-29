"""B183 REVIEW ONLY: strict 128B BBD1 bulk READ host transport on 0x07.

No run-to-device entrypoint. Do NOT send this protocol to owner FM-1_821;
new native bulk receiver and OTA 271-byte Tx have NOT been linked/proven.
All functions use injected virtual rx/tx to facilitate offline tests.

No write opcodes, no firmware image, no automatic USB connection.
"""
from __future__ import annotations
import hashlib
import secrets
import time
import zlib

import bboy_beta183_drum_bulk_wire as wire
import bboy_beta179_fm821_readonly_backup as original

POLL_SECONDS=0.002
CHUNKS=wire.BLOCKS_PER_SECTOR
SECTORS=wire.SECTORS
READS=2*CHUNKS*SECTORS
RAW_BYTES=wire.BANK_BYTES
SCHEMA="BBOY-FM821-B183-DRUM-BULK128-V1"

class Stop(RuntimeError):
    pass

def need(value,message):
    if not value:raise Stop("STOP B183 READ ONLY bulk128: "+message)

class Metrics:
    def __init__(self):
        self.acks=0
        self.bytes=0
        self.empty_polls=0
        self.retries=0
        self.reply_wait_s=0.0
    def ack(self,attempt,empty,elapsed):
        self.acks+=1
        self.bytes+=wire.BLOCK
        self.empty_polls+=empty
        self.retries+=attempt
        self.reply_wait_s+=max(0.,elapsed)
    def report(self):
        return {
            "schema":SCHEMA,"namespace":list(wire.PREFIX),
            "block_bytes":wire.BLOCK,
            "expected_double_read_acks":READS,
            "accepted_double_read_acks":self.acks,
            "expected_double_read_bytes":RAW_BYTES*2,
            "received_bytes":self.bytes,
            "empty_polls":self.empty_polls,
            "retries":self.retries,
            "mean_reply_wait_ms":round(
                1000*self.reply_wait_s/self.acks,3)
                if self.acks else None,
            "read_only":True,
            "native_271_byte_tx_proven":False,
            "bootloader_recovery_proven":False,
            "firmware_FM821_supports_this":False,
            "physical_hardware_speedup_measured":False,
        }

def exchange(rx,tx,mido,op,nonce,*,sector=0,index=0,
             metrics=None,monotonic=None,sleep=None):
    need(op in (wire.CAPS,wire.READ128),
         "non-read operation is FORBIDDEN")
    try:
        request=wire.packet(op,nonce,sector,index)
    except wire.BulkWireError as exc:
        raise Stop(str(exc)) from exc
    monotonic=monotonic or time.monotonic
    sleep=sleep or time.sleep
    for attempt in range(2):
        if attempt==0:tuple(rx.iter_pending())
        tx.send(mido.Message("sysex",data=request))
        start=monotonic()
        deadline=start+4.0
        empty=0
        while monotonic()<deadline:
            for msg in rx.iter_pending():
                if getattr(msg,"type",None)!="sysex":
                    continue
                raw=bytes(msg.data)
                if not raw.startswith(wire.PREFIX+bytes((wire.ACK,))):
                    continue
                if not wire.belongs_to_session(
                        raw,op=op,nonce=nonce,sector=sector,index=index):
                    continue
                try:
                    data=wire.parse_reply(raw,op=op,nonce=nonce,
                                          sector=sector,index=index)
                except wire.BulkWireError as exc:
                    raise Stop("corrupt/malformed matching bulk ACK: "+
                               str(exc)) from exc
                if metrics and op==wire.READ128:
                    metrics.ack(attempt,empty,monotonic()-start)
                return data
            empty+=1
            sleep(POLL_SECONDS)
    raise Stop(f"bulk 0x07 {op:#x} reply timeout sector={sector} "
               f"block={index}; NEVER write or silently fall back")

def probe_caps(rx,tx,mido,nonce=None,*,monotonic=None,sleep=None):
    """Explicit 0x07 capability handshake, required BEFORE bulk READ."""
    if nonce is None:nonce=secrets.randbelow(16383)+1
    data=exchange(rx,tx,mido,wire.CAPS,nonce,
                  monotonic=monotonic,sleep=sleep)
    need(data==b"","invalid bulk capability response")
    return nonce

def read_sector(rx,tx,mido,nonce,sector,metrics=None,*,caps_ok=False):
    need(caps_ok is True,
         "new 0x07 firmware capability CAPS MUST have passed first")
    need(type(sector) is int and 0<=sector<SECTORS,
         "sector exceeds BBD1 physical ownership")
    buf=bytearray()
    for index in range(CHUNKS):
        chunk=exchange(rx,tx,mido,wire.READ128,nonce,sector=sector,
                       index=index,metrics=metrics)
        need(len(chunk)==wire.BLOCK,"short 128-byte physical read")
        buf.extend(chunk)
    need(len(buf)==4096,"incomplete physical drum sector")
    return bytes(buf)

def capture_two_passes(read_sector_fn,progress=None):
    """Firmware-core-agnostic two physical reads per BBD1 sector.

    Strict original encrypted NOR bytes, decrypt with established flash
    address keystream, inspect all 16 pad CRCs. Returns same B179 'drum_raw'
    and 'drums' byte values; does not write an archive or contact hardware.
    """
    raw_sectors=[]
    for sector in range(SECTORS):
        one=read_sector_fn(sector)
        two=read_sector_fn(sector)
        need(type(one) is bytes and len(one)==4096 and
             type(two) is bytes and two==one,
             "sector "+str(sector)+" physical DOUBLE READ mismatch")
        raw_sectors.append(one)
        if progress:progress("Read 128B BBD1",sector+1,SECTORS)
    raw=b"".join(raw_sectors)
    need(len(raw)==RAW_BYTES,"full physical bank truncated")
    try:
        plain=original.legacy.decrypt_drum_raw(raw)
        kit=original.drum_kit.kit_from_bank(plain)
    except (original.legacy.Stop,original.kit_lib.DrumError,
            ValueError) as exc:
        raise Stop("BN25/BBD1 16-pad full decrypt/CRC invalid: "+str(exc)) from exc
    need(len(kit.samples)==16,"BBD1 missing some of 16 original pads")
    return {
        "drum_raw":raw,"drums":plain,
        "sha256_raw":hashlib.sha256(raw).hexdigest(),
        "sha256_decrypted":hashlib.sha256(plain).hexdigest(),
        "crc32_raw":zlib.crc32(raw)&0xffffffff,
        "double_read_56_sectors_verified":True,
        "all_16_pads_validated":True,
        "read_only":True,
    }

def capture_with_virtual_transport(rx,tx,mido,*,metrics=None):
    """Only for synthetic/link-tested transports, NOT FM-1_821 owner USB."""
    stats=metrics or Metrics()
    nonce=probe_caps(rx,tx,mido)
    result=capture_two_passes(
        lambda sector:read_sector(rx,tx,mido,nonce,sector,
                                  stats,caps_ok=True))
    need(stats.acks==READS and stats.bytes==RAW_BYTES*2,
         "missing 3,584 physical READ128 acknowledgements")
    result["bulk_profile"]=stats.report()
    return result
