"""B182 FM821 drum sound backup: 1ms READ-ONLY host-poll experiment.

Only 0x05 CAPS/READ host idle poll sleep changes from 2 ms to 1 ms.
The installed FM821 32-byte opcode, 56-sector limits, existing full
double-read, ACK CRC/nonce/index/status/4s timeout x2 and old validators
remain unchanged. B181 ABC 2ms + original DX7+Bass stay untouched.

No write-authorising 0x05 opcode, pipelining, bigger frame, firmware,
NOR/bootloader operation, or claim of real hardware speedup.
"""
from __future__ import annotations
import secrets
import time

import bboy_beta181_fm821_abc_readonly as previous

POLL_SECONDS=0.001
ORIGINAL_DRUM_POLL_SECONDS=0.002
SCHEMA="BBOY-FM821-B182-DRUM-READONLY-1MS-V1"
# The owner's original signed B181 1.3.14 may predate the popup fix
# and have no previous.REPORT_FILE attribute. Use the reviewed B180
# ancestor that actually owns the saved timing-file format.
REPORT_FILE=previous.previous.REPORT_FILE
DRUM_SECTORS=56
CHUNKS_PER_SECTOR=128
READ_BYTES=32
EXPECTED_REPLIES=2*DRUM_SECTORS*CHUNKS_PER_SECTOR

class Counters(previous.Counters):
    """Inherit all B181 ABC metrics, only report 0x05 1ms and measured polls."""
    def report(self):
        result=super().report()
        result["poll_interval_seconds"]=POLL_SECONDS
        d=result["drum_0x05_ack_stats"]
        result["b182_drum_0x05"]={
            "schema":SCHEMA,
            "read_only":True,
            "firmware_identity":"FM-1_821",
            "original_B180_B181_drum_poll_s":ORIGINAL_DRUM_POLL_SECONDS,
            "experimental_drum_poll_s":POLL_SECONDS,
            "requested_host_idle_sleep_s":round(
                d["empty_polls"]*POLL_SECONDS,4),
            "read_replies":d["replies"],
            "expected_double_read_replies":EXPECTED_REPLIES,
            "empty_polls":d["empty_polls"],
            "retries":d["retries"],
            "larger_read_requests_implemented":False,
            "pipelining_implemented":False,
            "original_32byte_packets_preserved":True,
            "original_56_sector_double_read_preserved":True,
            "physical_speedup_confirmed":False,
            "B177_flash_approved":False
        }
        return result

def need(ok,message):
    previous.previous.previous.need(ok,"B182 "+message)

def read_exchange(rx,tx,mido,op,nonce,*,sector=0,index=0,metrics=None,
                  monotonic=None,sleep=None):
    """Preserve exact B180 0x05 request/parser, timeout/retry, and idle gate.

    Only the time.sleep after an EMPTY receive poll changes. No arbitrary
    op codes, no writes, no pipelining and no larger USB SysEx packets.
    """
    b179=previous.previous.previous
    wire=b179.drum_wire
    need(wire.PFX==b"\x7d\x42\x42\x05" and
         wire.SECTOR==4096 and wire.SIZE==229376 and
         wire.CAPS==0x20 and wire.READ==0x27 and
         wire.ACK==0x60 and
         b179.ALLOWED_DRUM_OPERATIONS==frozenset((0x20,0x27)),
         "original 0x05 drum firmware wire contract changed")
    need(op in (wire.CAPS,wire.READ),
         "forbids any drum write-capable command")
    need(type(sector) is int and 0<=sector<DRUM_SECTORS and
         type(index) is int and 0<=index<CHUNKS_PER_SECTOR and
         (op==wire.READ or index==0),
         "sector, index or read-only request out of bounds")
    need(type(nonce) is int and 0<nonce<16384,
         "missing/unsafe read-only nonce")
    monotonic=monotonic or time.monotonic
    sleep=sleep or time.sleep
    packet=wire.packet(op,nonce,slot=sector,index=index)
    for attempt in range(2):
        if attempt==0:tuple(rx.iter_pending())
        tx.send(mido.Message("sysex",data=packet))
        start=monotonic()
        deadline=start+4.0
        empty=0
        while monotonic()<deadline:
            for event in rx.iter_pending():
                if getattr(event,"type",None)!="sysex":
                    continue
                raw=bytes(event.data)
                if not raw.startswith(wire.PFX+bytes((wire.ACK,))):
                    continue
                if len(raw) not in (13,77):
                    raise b179.Stop("B182 malformed read-only drum ACK length")
                if (raw[5]!=op or
                    raw[6:8]!=bytes((nonce&127,nonce>>7)) or
                    raw[8]!=sector or
                    raw[9:11]!=bytes((index,0))):
                    continue  # stale/foreign ACK, never treat as our data
                try:
                    status,data=wire.parse_reply(
                        raw,op=op,nonce=nonce,slot=sector,index=index,
                        with_data=(op==wire.READ))
                except wire.DrumWireError as exc:
                    raise b179.Stop(
                        "B182 invalid CRC/read-only drum ACK: "+str(exc)) from exc
                required=wire.OK if op==wire.CAPS else wire.ACCEPT
                need(status==required,
                     f"drum sector {sector} index {index} refused ({status})")
                need((op==wire.CAPS and data==b"") or
                     (op==wire.READ and len(data)==READ_BYTES),
                     "unexpected drum READ reply data length")
                if metrics is not None and op==wire.READ:
                    metrics.ack(attempt=attempt,empty_polls=empty,
                                elapsed=monotonic()-start)
                return data
            empty+=1
            sleep(POLL_SECONDS)
    raise b179.Stop(
        f"B182 READ ONLY drum timeout sector {sector} chunk {index}, no writes")

def read_sector(rx,tx,mido,nonce,sector,counters):
    need(type(sector) is int and 0<=sector<DRUM_SECTORS,
         "physical drum sector out of range")
    b179=previous.previous.previous
    out=bytearray()
    for index in range(CHUNKS_PER_SECTOR):
        out.extend(read_exchange(rx,tx,mido,b179.drum_wire.READ,nonce,
                                sector=sector,index=index,metrics=counters))
    need(len(out)==4096,"incomplete physical drum sector read")
    return bytes(out)

def capture_profiled(sample,dx7,drum,progress=None,counters=None):
    c=counters or Counters()
    data=previous.capture_profiled(sample,dx7,drum,progress,counters=c)
    data["b180_profile"]=c.report()
    return data

def read_connected(input_name,output_name=None,progress=None):
    """Full sound bank read using EXACT existing B181 ABC and DX7 service."""
    output_name=output_name or input_name
    b179=previous.previous.previous
    need(type(input_name) is str and bool(input_name) and
         type(output_name) is str and bool(output_name),
         "select exact FM821 MIDI endpoints")
    ports=b179.usb.list_ports()
    need(input_name in ports.inputs and output_name in ports.outputs,
         "FM821 MIDI input/output endpoint not available")
    first=b179.usb.probe_identity(input_name,output_name,timeout=4.0)
    need(first==b179.IDENTITY,
         "device firmware identity is not installed FM821")
    abc_wire,_=b179.abc.modules()
    need((abc_wire.PFX,abc_wire.BYTES,abc_wire.COUNT,abc_wire.CHUNK)==
         (b"\x7d\x42\x42\x03",76800,2400,32) and
         (abc_wire.READ_BEGIN,abc_wire.READ,abc_wire.READ_END)==
         (0x26,0x27,0x28),"original B181 0x03 A/B/C read format changed")
    dxcodec,_=b179.dx7._wire_and_usb()
    need(dxcodec.PFX==b"\x7d\x42\x42\x04" and dxcodec.SIZE==8192,
         "original DX7+Bass read format changed")
    wire=b179.drum_wire
    need(wire.PFX==b"\x7d\x42\x42\x05" and wire.SIZE==229376 and
         wire.SECTOR==4096 and
         b179.ALLOWED_DRUM_OPERATIONS==frozenset((0x20,0x27)),
         "original drum BBD1 read format changed")
    mido=b179.usb._mido()
    c=Counters()
    with mido.open_input(input_name) as rx,mido.open_output(output_name) as tx:
        nonce=secrets.randbelow(16383)+1
        read_exchange(rx,tx,mido,wire.CAPS,nonce)
        data=capture_profiled(
            lambda slot:previous.read_sample(
                rx,tx,mido,abc_wire,slot,c),
            lambda:b179.dx7._read_bank(rx,tx,mido,dxcodec),
            lambda sector:read_sector(rx,tx,mido,nonce,sector,c),
            progress,c)
    after=b179.usb.probe_identity(input_name,output_name,timeout=4.0)
    need(after==first,"FM821 identity changed during B182 read-only capture")
    data["b180_profile"]=c.report()
    return data

def save_snapshot(root,name,data,now=None):
    perf=data.get("b180_profile",{})
    need(type(perf) is dict and
         type(perf.get("b182_drum_0x05")) is dict and
         perf["b182_drum_0x05"].get("schema")==SCHEMA,
         "missing B182 read-only timing report")
    saved=previous.save_snapshot(root,name,data,now=now)
    verify_snapshot(saved)
    return saved

def verify_snapshot(folder):
    verified=previous.verify_snapshot(folder)
    perf=verified["performance"]
    c=perf.get("b182_drum_0x05")
    d=perf["drum_0x05_ack_stats"]
    need(type(c) is dict and
         c.get("schema")==SCHEMA and c.get("read_only") is True and
         c.get("original_56_sector_double_read_preserved") is True and
         c.get("original_32byte_packets_preserved") is True and
         c.get("larger_read_requests_implemented") is False and
         c.get("pipelining_implemented") is False and
         c.get("B177_flash_approved") is False and
         c.get("expected_double_read_replies")==EXPECTED_REPLIES and
         c.get("read_replies")==EXPECTED_REPLIES and
         d.get("replies")==EXPECTED_REPLIES and
         d.get("requested_bytes")==EXPECTED_REPLIES*READ_BYTES and
         c.get("empty_polls")==d.get("empty_polls") and
         c.get("retries")==d.get("retries") and
         c.get("experimental_drum_poll_s")==POLL_SECONDS and
         perf.get("poll_interval_seconds")==POLL_SECONDS and
         c.get("requested_host_idle_sleep_s")==
         round(d.get("empty_polls",0)*POLL_SECONDS,4),
         "B182 original full 56-sector double-read/timing integrity mismatch")
    return verified
