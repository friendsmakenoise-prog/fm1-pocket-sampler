"""B181 FM821 experiment: only read-only A/B/C host polling 6 ms -> 2 ms.

The existing B180 0x05 drum reader stays at 2 ms, the existing legacy
0x04 DX7 reader is unchanged, and all physical writer/restore modules
remain byte-for-byte intact. We send *only* BBX2 0x03 READ_BEGIN,
READ and READ_END with the exact existing 32-byte chunk framing and
ACK parser. Double-read each full slot + existing verified READ_END,
and preserve B179/B180 snapshot/kit verification unchanged.

No larger packets, no pipelining, no firmware/NOR/bootloader code,
no USB writes, and no claim of measured hardware speedup.
"""
from __future__ import annotations
from collections import defaultdict
import secrets
import time
import bboy_beta180_fm821_speed_profile as previous

POLL_SECONDS=0.002
ORIGINAL_ABC_POLL_SECONDS=0.006
EXPECTED_BYTES=76800
CHUNK=32
COUNT=2400
SCHEMA="BBOY-FM821-B181-ABC-READONLY-TIMING-V1"
# The B181 UI inherits B180's sidecar format. Re-export its filename so
# completion dialogs cannot raise AttributeError after verified saving.
REPORT_FILE=previous.REPORT_FILE

def need(condition,message):
    previous.previous.need(condition,"B181 "+message)

class Counters(previous.Counters):
    """Only aggregate timing/retry counters, not user audio or SysEx bytes."""
    def __init__(self,clock=None):
        super().__init__(clock)
        self.sample={slot:{"read_replies":0,"empty_polls":0,"retries":0,
                           "reply_wait_seconds":0.0,"begin_replies":0,
                           "end_replies":0} for slot in "ABC"}

    def sample_ack(self,slot,op,wire,attempt,empty,elapsed):
        s=self.sample[slot]
        if op==wire.READ:
            s["read_replies"]+=1
            s["retries"]+=attempt
        elif op==wire.READ_BEGIN:
            s["begin_replies"]+=1
        elif op==wire.READ_END:
            s["end_replies"]+=1
        s["empty_polls"]+=empty
        s["reply_wait_seconds"]+=max(0.,elapsed)

    def report(self):
        base=super().report()
        totals={"read_replies":0,"empty_polls":0,"retries":0,
                "reply_wait_seconds":0.}
        slots={}
        for slot in "ABC":
            s=self.sample[slot]
            n=s["read_replies"]
            slots[slot]={
                "read_replies":n,"begin_replies":s["begin_replies"],
                "end_replies":s["end_replies"],
                "empty_polls":s["empty_polls"],"retries":s["retries"],
                "mean_read_reply_wait_ms":round(
                    1000*s["reply_wait_seconds"]/n,3) if n else None,
                "read_reply_wait_seconds":round(s["reply_wait_seconds"],4)}
            for k in totals:totals[k]+=s[k]
        base["b181_sample_0x03"]={
            "schema":SCHEMA,
            "read_only":True,
            "original_host_empty_poll_seconds":ORIGINAL_ABC_POLL_SECONDS,
            "experimental_host_empty_poll_seconds":POLL_SECONDS,
            "sample_A_B_C":slots,
            "overall":{
                "read_replies":totals["read_replies"],
                "empty_polls":totals["empty_polls"],
                "retries":totals["retries"],
                "mean_read_reply_wait_ms":round(
                    1000*totals["reply_wait_seconds"]/
                    totals["read_replies"],3)
                    if totals["read_replies"] else None},
            "untouched_DX7_Bass_and_drums":True,
            "full_sample_double_reads_required":True,
            "hardware_speedup_measured":False,
            "ROM_light_B177_approved":False}
        return base

def exchange(rx,tx,mido,wire,slot,op,nonce,*,index=0,metrics=None,
             monotonic=None,sleep=None):
    """Allowlist exactly the original FM821 0x03 three read opcodes.

    Preserves the original beta100 read ACK/slot/nonce/CRC/READ_END rules,
    including missing slot detection, two bounded READ attempts and timeouts.
    On mismatch STOP; NEVER issue write BEGIN/DATA/COMMIT or HOME+SELECT.
    """
    need(wire.PFX==b"\x7d\x42\x42\x03" and
         wire.BYTES==EXPECTED_BYTES and wire.COUNT==COUNT and
         wire.CHUNK==CHUNK,
         "0x03 original sample wire contract changed")
    need(op in (wire.READ_BEGIN,wire.READ,wire.READ_END),
         "forbids any write-capable 0x03 command")
    need(type(slot) is str and slot in "ABC" and
         type(nonce) is int and 0<nonce<16384 and
         type(index) is int and 0<=index<COUNT and
         (op==wire.READ or index==0),
         "invalid slot, nonce, READ index or 0x03 read command")
    monotonic=monotonic or time.monotonic
    sleep=sleep or time.sleep
    packet=wire.packet(op,slot,nonce,index)
    timeout={wire.READ_BEGIN:12.,wire.READ:3.,wire.READ_END:10.}[op]
    for attempt in range(2 if op==wire.READ else 1):
        if attempt==0:tuple(rx.iter_pending())
        tx.send(mido.Message("sysex",data=packet))
        start=monotonic()
        deadline=start+timeout
        empty=0
        while monotonic()<deadline:
            for msg in rx.iter_pending():
                if getattr(msg,"type",None)!="sysex":
                    continue
                raw=bytes(msg.data)
                if not raw.startswith(wire.PFX+bytes((wire.ACK,))):
                    continue
                has_audio=(op==wire.READ and len(raw)==77)
                try:
                    status,read=wire.parse_ack(
                        raw,op=op,slot=slot,nonce=nonce,index=index,
                        with_audio=has_audio)
                except ValueError as exc:
                    if "Stale/wrong-session" in str(exc):
                        continue
                    raise previous.previous.Stop(
                        "B181 malformed 0x03 READ-only ACK: "+str(exc)) from exc
                if status==wire.STATUSES["missing"] and op==wire.READ_BEGIN:
                    if metrics:metrics.sample_ack(
                        slot,op,wire,attempt,empty,monotonic()-start)
                    return status,b""
                need(status in (wire.STATUSES["ok"],
                                wire.STATUSES["accepted"],
                                wire.STATUSES["verified"]),
                     "device refused read-only 0x03 command "+
                     hex(op)+" at index "+str(index))
                if op==wire.READ:
                    need(has_audio and len(read)==CHUNK,
                         "missing 32-byte sample readback")
                if metrics:metrics.sample_ack(
                    slot,op,wire,attempt,empty,monotonic()-start)
                return status,read
            empty+=1
            sleep(POLL_SECONDS)
    raise previous.previous.Stop(
        f"B181 READ ONLY 0x03 ACK timeout slot {slot} index {index}, "
        "original sample left unchanged")

def read_sample(rx,tx,mido,wire,slot,metrics=None,progress=None):
    """Exactly original READ_BEGIN, 2400 32-byte READ, verified READ_END."""
    nonce=secrets.randbelow(16383)+1
    status,_=exchange(rx,tx,mido,wire,slot,wire.READ_BEGIN,nonce,
                      metrics=metrics)
    if status==wire.STATUSES["missing"]:
        return None   # inherited B179 double-read check will refuse missing
    need(status==wire.STATUSES["accepted"],
         "sample READ_BEGIN did not accept")
    result=bytearray()
    for index in range(COUNT):
        status,data=exchange(rx,tx,mido,wire,slot,wire.READ,nonce,
                             index=index,metrics=metrics)
        need(status==wire.STATUSES["accepted"],"sample READ refused")
        result.extend(data)
        if progress and index%120==119:
            progress("Reading "+slot,index+1,COUNT)
    status,_=exchange(rx,tx,mido,wire,slot,wire.READ_END,nonce,
                      metrics=metrics)
    need(status==wire.STATUSES["verified"] and len(result)==EXPECTED_BYTES,
         "sample READ_END CRC/length not verified by FM821")
    return bytes(result)

def capture_profiled(read_sample_fn,read_dx7_fn,read_drum_fn,progress=None,
                     counters=None):
    c=counters or Counters()
    result=previous.capture_profiled(
        read_sample_fn,read_dx7_fn,read_drum_fn,progress,counters=c)
    result["b180_profile"]=c.report()
    return result

def read_connected(input_name,output_name=None,progress=None):
    """Full sound archive: B181 0x03 ONLY, B180 0x04 and 0x05 unchanged."""
    output_name=output_name or input_name
    base=previous.previous
    need(type(input_name) is str and bool(input_name) and
         type(output_name) is str and bool(output_name),
         "select connected FM821 USB-MIDI endpoints")
    ports=base.usb.list_ports()
    need(input_name in ports.inputs and output_name in ports.outputs,
         "FM821 input/output endpoints unavailable")
    first=base.usb.probe_identity(input_name,output_name,timeout=4.0)
    need(first==base.IDENTITY,
         "connected firmware "+repr(first)+" is not FM821")
    wire,_=base.abc.modules()
    need(wire.PFX==b"\x7d\x42\x42\x03" and wire.BYTES==EXPECTED_BYTES and
         wire.COUNT==COUNT and wire.CHUNK==CHUNK and
         (wire.READ_BEGIN,wire.READ,wire.READ_END)==(0x26,0x27,0x28),
         "read-only A/B/C wire contract changed")
    dxcodec,_=base.dx7._wire_and_usb()
    need(dxcodec.PFX==b"\x7d\x42\x42\x04" and dxcodec.SIZE==8192,
         "unchanged B180 DX7+Bass wire contract altered")
    drum=base.drum_wire
    need(drum.PFX==b"\x7d\x42\x42\x05" and drum.SIZE==229376 and
         drum.SECTOR==4096 and
         base.ALLOWED_DRUM_OPERATIONS==frozenset((0x20,0x27)),
         "unchanged B180 drum read-only wire contract altered")
    mido=base.usb._mido()
    c=Counters()
    with mido.open_input(input_name) as rx,mido.open_output(output_name) as tx:
        drum_nonce=secrets.randbelow(16383)+1
        previous._read_exchange(rx,tx,mido,drum.CAPS,drum_nonce)
        result=capture_profiled(
            lambda slot:read_sample(rx,tx,mido,wire,slot,c),
            lambda:base.dx7._read_bank(rx,tx,mido,dxcodec),
            lambda sector:previous._read_sector(
                rx,tx,mido,drum_nonce,sector,c),
            progress,c)
    after=base.usb.probe_identity(input_name,output_name,timeout=4.0)
    need(after==first,
         "FM821 identity changed during B181 sound backup")
    result["b180_profile"]=c.report()
    return result

def save_snapshot(root,name,data,now=None):
    """B180 verified full-seven-bank archive plus existing timing sidecar.

    Same original B179 bank bytes, no overwrites, no new firmware fields.
    New B181 metrics are optional additional fields within original B180
    timing JSON; maintain the B180 re-verifier and 7 sound bank checks.
    """
    need(type(data) is dict and
         type(data.get("b180_profile")) is dict and
         data["b180_profile"].get("b181_sample_0x03",{}).get("schema")==SCHEMA,
         "B181 read-only sample timing metrics missing")
    result=previous.save_snapshot(root,name,data,now=now)
    verify_snapshot(result)
    return result

def verify_snapshot(folder):
    report=previous.verify_snapshot(folder)
    sample=report["performance"].get("b181_sample_0x03")
    need(type(sample) is dict and sample.get("schema")==SCHEMA and
         sample.get("read_only") is True and
         sample.get("full_sample_double_reads_required") is True and
         sample.get("untouched_DX7_Bass_and_drums") is True and
         sample.get("ROM_light_B177_approved") is False,
         "B181 read-only sample timing guard invalid")
    for slot in "ABC":
        entry=sample.get("sample_A_B_C",{}).get(slot)
        need(type(entry) is dict and
             entry.get("read_replies")==COUNT*2 and
             entry.get("begin_replies")==2 and
             entry.get("end_replies")==2,
             "B181 incomplete sample double-read accounting "+slot)
    return report
