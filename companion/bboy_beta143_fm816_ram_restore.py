"""FM816-specific, format-verified RAM-only project restore.

Strictly ONE identity: FM-1_816, whose unchanged BB72 0x10..0x15 RAM-only
project-sync protocol has been reviewed in the native linked source.
Unlike the firmware-neutral DOWNLOAD helper, destructive uploads are never
enabled for arbitrary new firmware IDs.

The checked BBP1 archive is loaded by bboy_projectfile.open_file() in UI,
and validated again here. The remote bank SHA is inspected BEFORE USB BEGIN.
The existing pinned sync._upload() is the sole wire-state machine; it
verifies nonce/index/CRC, device bank and BBP1, and sends ABORT on failure.

READ/STATUS preflight can be used independently of a subsequent operator
approved write; this helper does NOT write firmware or persistent NOR.
CAUTION: a successful upload REPLACES the current VOLATILE RAM snapshot
and recalls the project, but does NOT repair the flash SAVE journal.
"""
from __future__ import annotations

import hashlib
import secrets

import bboy_usb
import bboy_projectsync as sync
import bboy_fxproject_783 as fx

SUPPORTED_WRITE_IDENTITY="FM-1_816"
BBP1_STATUS=0x10
READ_ONLY_OPS=(BBP1_STATUS,)
WIRE_WRITE_OPS=(0x12,0x13,0x14,0x15)


class Stop(RuntimeError):
    pass


def need(ok,what):
    if not ok: raise Stop("STOP FM816 project RAM restore: "+what)


def validated_record(record:bytes) -> tuple[dict,bytes]:
    parsed=sync.parse_bbp1(record)
    need(parsed["sections"] in ([1,2,3,4,5,6,7],[1,2,3,4,5,6,7,8]),
         "unexpected BBP1 project sections")
    fx_metadata=fx.inspect_record(record,parsed["sections"])
    need(fx_metadata["fx_section_bytes"] in (36,78),
         "project mixer/FX payload layout not FM816 compatible")
    need(parsed["length"]==len(record) and
         parsed["sha256"]==hashlib.sha256(record).hexdigest(),
         "project BBP1 source bytes changed")
    bank=bytes.fromhex(parsed["bank_sha256"])
    need(len(bank)==32, "invalid prepared audio bank digest")
    return parsed,bank


def trusted_ports(input_name:str,output_name:str):
    need(isinstance(input_name,str) and bool(input_name)
         and isinstance(output_name,str) and bool(output_name),
         "select exact FM-1 MIDI input and output ports")
    ports=bboy_usb.list_ports()
    need(input_name in ports.inputs and output_name in ports.outputs,
         "FM-1 USB MIDI ports missing; refresh and select exact ports")


def trusted_identity(input_name:str,output_name:str):
    identity=bboy_usb.probe_identity(input_name,output_name,timeout=3.0)
    need(identity==SUPPORTED_WRITE_IDENTITY,
         "RAM upload approved for FM-1_816 only; device reports "+repr(identity))
    return identity


def readonly_status(rx,tx) -> tuple[bool,bytes]:
    """Request only BB72 STATUS. An empty RAM record is not an error."""
    nonce=secrets.randbelow(16384)
    # sync.exchange() returns the length in ack and the device's bank SHA,
    # irrespective of status 0 (present) vs status 1 (no RAM snapshot).
    size,bank=sync.exchange(rx,tx,BBP1_STATUS,nonce,allow_empty=True)
    need(type(size) is int and 0<=size<=sync.LIMIT and
         type(bank) is bytes and len(bank)==32,
         "invalid FM816 project status reply")
    return size!=0,bank


def preflight(input_name:str,output_name:str,record:bytes):
    """Only identity, STATUS and explicit SHA check. NO USB writes."""
    parsed,bank=validated_record(record)
    trusted_ports(input_name,output_name)
    trusted_identity(input_name,output_name)
    midi=bboy_usb._mido()
    with midi.open_input(input_name) as rx,midi.open_output(output_name) as tx:
        tuple(rx.iter_pending())
        has_ram,device_bank=readonly_status(rx,tx)
    trusted_identity(input_name,output_name)
    need(device_bank==bank,
         "FM816 prepared A/B/C audio bank differs from project; "
         "DO NOT send, restore matching sample banks separately first")
    return {
        "identity":SUPPORTED_WRITE_IDENTITY,
        "record_sha256":parsed["sha256"],
        "record_bytes":parsed["length"],
        "project_bank_sha256":parsed["bank_sha256"],
        "device_bank_sha256":device_bank.hex(),
        "current_ram_snapshot_present":has_ram,
        "write_allowed_only_after_separate_user_confirmation":True,
        "firmware_write":False,
        "nor_write":False,
        "project_flash_save_or_repair":False,
    }


def send_to_device(input_name:str,output_name:str,record:bytes,
                   progress=lambda done,total:None):
    """USER-CONFIRMED RAM overwrite only; sender can't touch flash/NOR."""
    parsed,bank=validated_record(record)
    trusted_ports(input_name,output_name)
    trusted_identity(input_name,output_name)
    midi=bboy_usb._mido()
    with midi.open_input(input_name) as rx,midi.open_output(output_name) as tx:
        tuple(rx.iter_pending())
        # Hard pre-BEGIN gate independent of legacy _upload's own check.
        _,device_bank=readonly_status(rx,tx)
        need(device_bank==bank,
             "FM816 device sound bank differs; no BEGIN, no RAM overwritten")
        # This is the legacy BBP1 RAM-only writer already linked into FM816.
        # NEVER call sync.send_to_device or sync._open: their FM790 identity
        # allow-list is stale, but their upload protocol is still authenticated.
        sync._upload(rx,tx,record,bank,progress)
    trusted_identity(input_name,output_name)
    return {
        "firmware_identity":SUPPORTED_WRITE_IDENTITY,
        "record_sha256":parsed["sha256"],
        "state":"RAM song recalled; flash journal NOT modified",
        "physical_firmware_update":False,
        "persistent_project_saved":False,
    }
