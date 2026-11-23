"""B180 FM821 READ-ONLY backup profiler + conservative 0x05 host polling.

This is an OPTIONAL backend for the existing complete B-Boy Companion.
B179's proven 0x03/0x04 bank readers, exact 56-sector DOUBLE READ,
legacy validators, and atomic archive remain intact. Only the read-only
0x05 host idle-poll delay changes (6 ms -> 2 ms); MIDI packet format,
strict nonce/sector/index validation, retries, timeouts, write guards and
every saved bank checksum are unchanged. No firmware/bootloader access.

This file does NOT generate an app, send a write command, or authorize
B177. The existing verified B179 backup remains the baseline.
"""
from __future__ import annotations
from collections import defaultdict
from datetime import datetime,timezone
import json
from pathlib import Path
import secrets
import time

import bboy_beta179_fm821_readonly_backup as previous

POLL_SECONDS=0.002
ORIGINAL_POLL_SECONDS=0.006
DRUM_SECTORS=56
READS_PER_SECTOR=128
BYTES_PER_READ=32
SCHEMA="BBOY-FM821-B180-READONLY-PERFORMANCE-V1"
REPORT_FILE="b180_read_performance.json"
CHUNK_REPLIES={
    "samples_ABC":3*2*(76800//32),
    "dx7_bass":2*(8192//32),
    "drums_BBD1":2*DRUM_SECTORS*READS_PER_SECTOR,
}
READ_REPLIES=sum(CHUNK_REPLIES.values())
READ_DATA_BYTES=READ_REPLIES*BYTES_PER_READ

def expected_work():
    """Pure geometry from the existing FM821 0x03/0x04/0x05 firmware protocols."""
    return {
        "per_bank_32byte_read_replies":dict(CHUNK_REPLIES),
        "total_32byte_read_replies":READ_REPLIES,
        "total_physical_audio_and_bank_read_bytes":READ_DATA_BYTES,
        "double_reads_preserved":True,
        "data_bytes_per_reply":BYTES_PER_READ,
        "0x05": {
            "sector_count":DRUM_SECTORS,
            "read_replies_per_sector_per_pass":READS_PER_SECTOR,
            "total_read_replies":CHUNK_REPLIES["drums_BBD1"],
            "no_larger_read_opcode_in_installed_FM821":True,
            "host_poll_sleep_before_s":ORIGINAL_POLL_SECONDS,
            "host_poll_sleep_review_s":POLL_SECONDS,
            "potential_sleep_delta_per_empty_poll_s":
                round(ORIGINAL_POLL_SECONDS-POLL_SECONDS,6),
            "potential_total_delta_if_exactly_one_empty_poll_per_drum_reply_s":
                round(CHUNK_REPLIES["drums_BBD1"]*
                      (ORIGINAL_POLL_SECONDS-POLL_SECONDS),3),
            "actual_hardware_speedup_proven":False
        },
        "firmware_upgrade_or_bootloader_change":False,
        "b179_archive_compatibility":"preserved"
    }

class Counters:
    """Observe wall time only; never log user's drum/sample/preset bytes."""
    def __init__(self,clock=None):
        self.clock=clock or time.monotonic
        self.started=self.clock()
        self.sections=defaultdict(lambda:{"calls":0,"elapsed_s":0.0})
        self.drums={"replies":0,"retries":0,"empty_polls":0,
                    "requested_bytes":0,"observed_reply_wait_s":0.0}
    def time_call(self,phase,reader,*args):
        start=self.clock()
        try:
            return reader(*args)
        finally:
            s=self.sections[phase]
            s["calls"]+=1
            s["elapsed_s"]+=max(0.,self.clock()-start)
    def ack(self,*,attempt,empty_polls,elapsed):
        self.drums["replies"]+=1
        self.drums["retries"]+=attempt
        self.drums["empty_polls"]+=empty_polls
        self.drums["requested_bytes"]+=BYTES_PER_READ
        self.drums["observed_reply_wait_s"]+=max(0.,elapsed)
    def report(self):
        phases={}
        for name in ("sample_A","sample_B","sample_C",
                     "dx7_bass","drums_BBD1","capture_total_including_double_reads"):
            s=self.sections.get(name,{"calls":0,"elapsed_s":0.})
            phases[name]={"calls":s["calls"],
                          "elapsed_seconds":round(s["elapsed_s"],4)}
        reads=self.drums["replies"]
        return {
            "schema":SCHEMA,"firmware_identity":previous.IDENTITY,
            "read_only":True,"device_modified":False,
            "drum_read_transport_only":True,
            "poll_interval_seconds":POLL_SECONDS,
            "physical_double_read_required":True,
            "total_elapsed_seconds":round(max(0.,self.clock()-self.started),4),
            "sections":phases,
            "drum_0x05_ack_stats":{
                **{k:v for k,v in self.drums.items()
                   if k not in ("observed_reply_wait_s",)},
                "observed_reply_wait_seconds":
                    round(self.drums["observed_reply_wait_s"],4),
                "mean_reply_wait_ms":
                    round(1000*self.drums["observed_reply_wait_s"]/reads,3)
                    if reads else None
            },
            "expected_work":expected_work(),
            "this_report_is_not_independent_device_readback_proof":True,
            "bootloader_rescue_proven":False,
            "ROM_light_B177_approved":False
        }

def _read_exchange(rx,tx,mido,op,nonce,*,sector=0,index=0,metrics=None,
                   monotonic=None,sleep=None):
    """STRICT 0x05 CAPS/READ allowlist, original frame/reply format and retry.
    
    No pipelining, no increased payload size, no read beyond 0x92000.
    The only performance change is the wait between empty MIDI polls.
    """
    wire=previous.drum_wire
    previous.need(op in (wire.CAPS,wire.READ),
                  "B180 forbids any write-capable drum command")
    previous.need(type(sector) is int and 0<=sector<DRUM_SECTORS and
                  type(index) is int and 0<=index<READS_PER_SECTOR,
                  "B180 physical drum read out of original 56-sector range")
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
                    raise previous.Stop("malformed B180 read-only 0x05 reply")
                if (raw[5]!=op or raw[6:8]!=bytes((nonce&127,nonce>>7)) or
                    raw[8]!=sector or raw[9:11]!=bytes((index,0))):
                    continue
                try:
                    status,data=wire.parse_reply(
                        raw,op=op,nonce=nonce,slot=sector,index=index,
                        with_data=(op==wire.READ))
                except wire.DrumWireError as exc:
                    raise previous.Stop(
                        "invalid B180 read-only 0x05 reply: "+str(exc)) from exc
                required=wire.OK if op==wire.CAPS else wire.ACCEPT
                previous.need(status==required,
                              f"B180 read-only refused sector {sector} block {index} "
                              f"(status {status})")
                previous.need((op==wire.CAPS and data==b"") or
                              (op==wire.READ and len(data)==BYTES_PER_READ),
                              "incorrect B180 drum read payload size")
                if metrics is not None and op==wire.READ:
                    metrics.ack(attempt=attempt,empty_polls=empty,
                                elapsed=monotonic()-start)
                return data
            empty+=1
            sleep(POLL_SECONDS)
    raise previous.Stop(
        f"B180 read-only drum timeout sector {sector} block {index}; no writes")

def _read_sector(rx,tx,mido,nonce,sector,counters):
    previous.need(type(sector) is int and 0<=sector<DRUM_SECTORS,
                  "B180 drum sector out of range")
    buf=bytearray()
    for index in range(READS_PER_SECTOR):
        buf.extend(_read_exchange(rx,tx,mido,previous.drum_wire.READ,nonce,
                                 sector=sector,index=index,metrics=counters))
    previous.need(len(buf)==previous.drum_wire.SECTOR,
                  "incomplete physical B180 drum sector")
    return bytes(buf)

def capture_profiled(read_sample,read_dx7,read_drum,progress=None,
                     counters=None):
    """Pure host reader-injection boundary; no MIDI/device access required."""
    counters=counters or Counters()
    def sample(slot):
        return counters.time_call("sample_"+slot,read_sample,slot)
    def dx():
        return counters.time_call("dx7_bass",read_dx7)
    def drum(index):
        return counters.time_call("drums_BBD1",read_drum,index)
    def completion(p,d,t):
        if progress:progress(p,d,t)
    result=counters.time_call(
        "capture_total_including_double_reads",
        previous.capture_from_readers,sample,dx,drum,completion)
    result["b180_profile"]=counters.report()
    return result

def read_connected(input_name,output_name=None,progress=None):
    """FM821 physically read only, using unchanged 0x03 and 0x04 B179 readers.

    Mirrors B179 identity, port and wire checks. Only 0x05 read idle polling
    is shortened. Actual speed benefit must be measured on owner hardware.
    """
    output_name=output_name or input_name
    previous.need(type(input_name) is str and bool(input_name) and
                  type(output_name) is str and bool(output_name),
                  "select exact FM821 MIDI input/output")
    ports=previous.usb.list_ports()
    previous.need(input_name in ports.inputs and
                  output_name in ports.outputs,
                  "FM821 input and output endpoints not both available")
    c=Counters()
    first=previous.usb.probe_identity(input_name,output_name,timeout=4.0)
    previous.need(first==previous.IDENTITY,
                  "connected identity "+repr(first)+" is not installed FM821")
    abc_codec,_=previous.abc.modules()
    previous.need(abc_codec.PFX==b"\x7d\x42\x42\x03" and
                  abc_codec.BYTES==76800 and previous.abc_wire.BYTES==76800,
                  "sample read-only wire format changed")
    dxcodec,_=previous.dx7._wire_and_usb()
    previous.need(dxcodec.PFX==b"\x7d\x42\x42\x04" and
                  dxcodec.SIZE==8192,"DX7 read-only wire format changed")
    wire=previous.drum_wire
    previous.need(wire.SIZE==229376 and wire.SECTOR==4096 and
                  wire.PFX==b"\x7d\x42\x42\x05" and
                  previous.ALLOWED_DRUM_OPERATIONS==frozenset((0x20,0x27)),
                  "0x05 drum read-only wire format changed")
    mido=previous.usb._mido()
    with mido.open_input(input_name) as rx,mido.open_output(output_name) as tx:
        nonce=secrets.randbelow(16383)+1
        _read_exchange(rx,tx,mido,wire.CAPS,nonce)
        result=capture_profiled(
            lambda slot:previous.abc._read(rx,tx,mido,abc_codec,slot),
            lambda:previous.dx7._read_bank(rx,tx,mido,dxcodec),
            lambda sector:_read_sector(rx,tx,mido,nonce,sector,c),
            progress,c)
    after=previous.usb.probe_identity(input_name,output_name,timeout=4.0)
    previous.need(after==first,
                  "FM821 identity changed during B180 read-only backup")
    # Log only numeric timing, never user audio/preset bytes or MIDI events.
    result["b180_profile"]=c.report()
    return result

def save_snapshot(root,name,data,now=None):
    """Use the exact existing B179 verified bank/archive writer, then attach
    optional, privacy-minimal read-only timing JSON. Never overwrite.
    """
    profile=data.get("b180_profile")
    previous.need(type(profile) is dict and
                  profile.get("schema")==SCHEMA and
                  profile.get("read_only") is True and
                  profile.get("firmware_identity")==previous.IDENTITY,
                  "missing B180 read-only timing report")
    saved=previous.save_snapshot(root,name,data,now=now)
    previous.verify_snapshot(saved)
    timing_path=saved/REPORT_FILE
    previous.need(not timing_path.exists() and not timing_path.is_symlink(),
                  "B180 snapshot already has performance sidecar")
    with timing_path.open("x",encoding="utf-8") as f:
        json.dump(profile,f,indent=2,sort_keys=True)
        f.write("\n")
    verify_snapshot(saved)
    return saved

def verify_snapshot(folder):
    """No degradation of original seven-bank verification; sidecar is NOT a
    firmware backup or a replacement for physical double-read evidence.
    """
    folder=Path(folder)
    base=previous.verify_snapshot(folder)
    path=folder/REPORT_FILE
    previous.need(path.is_file() and not path.is_symlink() and
                  0<path.stat().st_size<12000,
                  "missing/unsafe B180 timing report")
    p=json.loads(path.read_text(encoding="utf-8"))
    previous.need(p.get("schema")==SCHEMA and
                  p.get("firmware_identity")==previous.IDENTITY and
                  p.get("read_only") is True and
                  p.get("device_modified") is False and
                  p.get("physical_double_read_required") is True and
                  p.get("ROM_light_B177_approved") is False and
                  p.get("expected_work",{}).get("total_32byte_read_replies")==READ_REPLIES,
                  "B180 timing report schema or read-only flags drift")
    return {"bank_manifest":base,"performance":p}
