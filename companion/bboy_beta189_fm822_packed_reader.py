"""FM822 packed reader: exact identity, canonical read-only wire, full verification."""
from __future__ import annotations
import time
import bboy_usb as usb
import bboy_beta179_fm821_readonly_backup as archive
import bboy_beta186_packed_bank_review as packed
import bboy_beta187_checksum_review as checksums
import bboy_beta183_packed128_wire as drum
IDENTITY="FM-1_822"

class ReadOnlyTx:
    def __init__(self,tx):
        self.tx=tx;self.count=0
    def send(self,msg):
        archive.need(getattr(msg,"type",None)=="sysex","only read-only SysEx")
        raw=bytes(msg.data)
        archive.need(len(raw)==12 and raw[:4]==b"\x7d\x42\x42\x07","unexpected packed namespace/length")
        op=raw[4];nonce=raw[5]|raw[6]<<7;item=raw[7];index=raw[8]|raw[9]<<7
        if op in (packed.CAPS,packed.OPEN,packed.READ,packed.END):
            expected=packed.packet(op,nonce,item,index)
        elif op in (drum.CAPS,drum.READ):
            expected=drum.packet(op,nonce,item,index)
        elif op in (checksums.BANK_CRC,checksums.DRUM_CRC):
            expected=checksums.packet(op,nonce,item)
        else:raise ValueError("non-read-only opcode")
        archive.need(raw==expected,"noncanonical packed request")
        self.tx.send(msg);self.count+=1

def read_connected(input_name,output_name=None,progress=None):
    output_name=output_name or input_name
    archive.need(archive.IDENTITY==IDENTITY,"requires installed FM822 Companion runtime")
    ports=usb.list_ports()
    archive.need(input_name in ports.inputs and output_name in ports.outputs,"select connected MIDI endpoints")
    archive.need(usb.probe_identity(input_name,output_name,timeout=4.)==IDENTITY,"expected FM822")
    mido=usb._mido()
    with mido.open_input(input_name) as rx,mido.open_output(output_name) as endpoint:
        tx=ReadOnlyTx(endpoint)
        if progress:progress("FM822 checksum inventory",0,61)
        start=time.monotonic()
        inventory=checksums.inventory(rx,tx,mido)
        crc_time=time.monotonic()-start
        archive.need(tx.count==60,"incomplete checksum inventory")
        start=time.monotonic()
        data=packed.capture_review(rx,tx,mido,progress)
        read_time=time.monotonic()-start
        archive.need(tx.count==7390,"incomplete packed double-read")
    archive.need(usb.probe_identity(input_name,output_name,timeout=4.)==IDENTITY,"identity changed")
    result=checksums.compare(inventory,data)
    archive.need(not result["candidate_changed_banks"] and not result["candidate_changed_drum_sectors"],
                 "checksum inventory differs from captured audio; stop, no retry")
    archive.validate(data)
    data["transport_source"]="device_USB_07_packed_read_only"
    data["fm822_timing"]={"checksum_seconds":round(crc_time,3),
                           "packed_double_read_seconds":round(read_time,3),
                           "data_replies":7312,"checksum_requests":60}
    if progress:progress(f"Verified packed reads {read_time:.1f}s; checksums {crc_time:.1f}s",61,61)
    return data
