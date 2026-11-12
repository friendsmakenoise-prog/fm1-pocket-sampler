"""FM816 B-BOY individual drum USB 0x05 physical upload client.

THIS CODE IS EXPERIMENTAL AND HAS NOT BEEN HARDWARE-VERIFIED.
It cannot run on FM814 or FM815: exact FM-1_816 identity is mandatory.
It never flashes firmware or allocates another NOR region. A successful
BEGIN deliberately permits rewriting BBD1 *inside* checksum-protected
app.bin; interruption can make FM-1 unbootable.

This module is the transfer backend for the EXISTING full Companion.
UI wiring and owner-authorised physical execution are separate gates.
"""
from __future__ import annotations
from datetime import datetime,timezone
import hashlib
import json
from pathlib import Path
import secrets
import time

import bboy_beta126_drum_wire as wire

IDENTITY="FM-1_816"
BACKUPS=Path.home()/"Documents/FM1 B-Boy/Beta126_Drum_Backups"

class Stop(RuntimeError):
    pass
def need(ok,message):
    if not ok:raise Stop(message)
def _usb():
    import bboy_usb
    return bboy_usb

def _exchange(rx,tx,mido,op,nonce,*,slot=0,index=0,payload=b"",
              timeout=4.0,retry=False):
    body=wire.packet(op,nonce,slot=slot,index=index,payload=payload)
    for attempt in range(2 if retry else 1):
        if attempt==0:tuple(rx.iter_pending())
        tx.send(mido.Message("sysex",data=body))
        stop=time.monotonic()+timeout
        while time.monotonic()<stop:
            for event in rx.iter_pending():
                if getattr(event,"type",None)!="sysex":continue
                raw=bytes(event.data)
                if not raw.startswith(wire.PFX+bytes((wire.ACK,))):continue
                if len(raw)<13:raise Stop("truncated FM816 drum acknowledgement")
                if (raw[5]!=op or raw[6:8]!=bytes((nonce&127,nonce>>7)) or
                    raw[8]!=slot or raw[9:11]!=bytes((index,0))):
                    continue
                has_data=op==wire.READ and len(raw)==77
                try:
                    status,data=wire.parse_reply(raw,op=op,nonce=nonce,
                                                 slot=slot,index=index,
                                                 with_data=has_data)
                except wire.DrumWireError as exc:
                    raise Stop("invalid FM816 drum acknowledgement: "+str(exc)) from exc
                need(status in (wire.OK,wire.ACCEPT,wire.VERIFIED),
                     f"FM816 refused op 0x{op:02X}, sector {slot}, "
                     f"chunk {index}: status {status}. DO NOT REBOOT after partial update.")
                if op==wire.READ:
                    need(has_data and len(data)==32,"incomplete raw sector response")
                return status,data
            time.sleep(0.006)
    raise Stop(f"FM816 drum USB timeout op 0x{op:02X} sector {slot} "
               f"chunk {index}. DO NOT REBOOT or restart a partial upload.")

def _read_sector(rx,tx,mido,sector,nonce,progress=None):
    read=bytearray()
    for i in range(128):
        status,blob=_exchange(rx,tx,mido,wire.READ,nonce,
                              slot=sector,index=i,retry=True)
        need(status==wire.ACCEPT,"raw read refused")
        read.extend(blob)
        if progress and i%16==15:
            progress("Reading pad sector",i+1,128)
    need(len(read)==4096,"readback sector size wrong")
    return bytes(read)

def _archive_before_begin(transition,actual_old,root=BACKUPS,source_reads=2):
    """Save a complete original 229KiB BBD1 and the exact raw NOR sectors.

    No full-chip backup is required, but physical write permission cannot
    be granted unless these per-pad source bytes are saved and reread.
    """
    need(source_reads in (1,2),
         "pre-erase read count must be 1 or 2")
    root=Path(root).expanduser()
    need(not root.is_symlink(),"backup root cannot be symlink")
    root.mkdir(parents=True,exist_ok=True)
    folder=root/("Pad%02d_"%transition.key+
                 datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ"))
    folder.mkdir(mode=0o700,exist_ok=False)
    old=folder/"old_drums.bbd1"
    with old.open("xb") as stream:stream.write(transition.old_bank)
    new=folder/"new_drums_expected.bbd1"
    with new.open("xb") as stream:stream.write(transition.new_bank)
    entries=[]
    for sector in transition.modified:
        data=actual_old[sector.index]
        need(data==sector.old,"sector source changed during local backup")
        name=f"old_sector_{sector.index:02d}_{sector.address:06x}.bin"
        with (folder/name).open("xb") as stream:stream.write(data)
        entries.append({"sector":sector.index,"physical_address":hex(sector.address),
                        "saved_file":name,"old_sha256":wire.sha(data),
                        "target_sha256":wire.sha(sector.new)})
    manifest={
        "format":"BBOY-BETA126-DRUM-APP-TAIL-TRANSFER-SOURCE",
        "firmware_identity":IDENTITY,"physical_key":transition.key,
        "old_bbd1_sha256":wire.sha(transition.old_bank),
        "target_bbd1_sha256":wire.sha(transition.new_bank),
        "two_physical_reads_per_changed_sector":source_reads==2,
        "pre_erase_physical_reads_per_sector":source_reads,
        "source_sector_verified_against_expected_crc32":True,
        "whole_flash_backup":False,
        "power_cut_recovery_proven":False,
        "before_nor_erase":True,"sectors":entries,
    }
    with (folder/"manifest.json").open("x",encoding="utf-8") as stream:
        json.dump(manifest,stream,indent=2);stream.write("\n")
    need(old.read_bytes()==transition.old_bank and
         new.read_bytes()==transition.new_bank and
         all((folder/row["saved_file"]).read_bytes()==actual_old[row["sector"]]
             for row in entries),"saved pad backup failed readback")
    return folder

def send(transition,port,typed,*,progress=None,confirm=None,
         backup_dir=BACKUPS,source_reads=2):
    """Explicit per-pad physical trial. This is NOT called by any GUI yet.

    The installed firmware must EXACTLY identify FM-1_816. Never use this
    with an unreviewed/unknown FWSC or stale local BBD1 source.
    """
    need(typed=="I ACCEPT FM816 APP FLASH RISK",
         "exact risk confirmation required before any physical BEGIN")
    need(type(source_reads) is int and source_reads in (1,2),
         "choose 1 or 2 actual pre-erase sector reads")
    need(isinstance(transition,wire.DrumTransition) and
         len(transition.modified)>=3 and
         [x.index for x in transition.modified[-2:]]==[0,1] and
         all(wire.allowed(transition.key,x.index) for x in transition.modified),
         "invalid single-pad sector authorisation")
    usb=_usb()
    ports=usb.list_ports()
    need(port and port in ports.inputs and port in ports.outputs,
         "select exact connected FM-1 MIDI input/output")
    identity=usb.probe_identity(port,port,timeout=3.0)
    need(identity==IDENTITY,
         f"connected {identity!r}: only owner-reviewed FM-1_816 can receive drum data")
    mido=usb._mido()
    nonce=secrets.randbelow(16383)+1
    with mido.open_input(port) as rx,mido.open_output(port) as tx:
        status,_=_exchange(rx,tx,mido,wire.CAPS,nonce)
        need(status==wire.OK,"device has no drum transfer capability")
        before={}
        for sector in transition.modified:
            # Fast mode reads the real 4KiB once; full mode twice.
            # Both match the authenticated expected RAW ciphertext and CRC32.
            # The firmware independently rechecks OLD CRC before every erase.
            first=_read_sector(rx,tx,mido,sector.index,nonce,progress)
            need(first==sector.old and
                 wire.crc(first)==sector.expected_old_crc,
                 f"NOR sector {hex(sector.address)} differs from host source. "
                 "No erase attempted.")
            if source_reads==2:
                second=_read_sector(rx,tx,mido,sector.index,nonce,progress)
                need(first==second,
                     f"NOR sector {hex(sector.address)} unstable between reads. "
                     "No erase attempted.")
            before[sector.index]=first
        folder=_archive_before_begin(
            transition,before,backup_dir,source_reads=source_reads)
        if confirm is None:
            print("Existing pad sectors backed up:",folder)
            print("STOP transport; open HOME, hold HOME + SELECT for BEGIN.")
            input("While holding both buttons, press ENTER to begin app flash writes. ")
        else:confirm()
        status,_=_exchange(rx,tx,mido,wire.BEGIN,nonce,slot=transition.key,
                          payload=wire.crc(transition.old_bank).to_bytes(4,"little"),
                          timeout=25,retry=True)
        need(status==wire.ACCEPT,"physical drum BEGIN refused; no erase occurred")
        print("BEGIN ACCEPTED: release HOME+SELECT. DO NOT DISCONNECT OR REBOOT.",
              flush=True)
        for number,sector in enumerate(transition.modified):
            payload=(sector.expected_old_crc.to_bytes(4,"little")+
                     sector.expected_new_crc.to_bytes(4,"little"))
            # The device only re-ACKs an IDENTICAL lost SELECT with zero
            # chunks sent; it never erases a second time.
            status,_=_exchange(rx,tx,mido,wire.SELECT,nonce,
                              slot=sector.index,payload=payload,timeout=30,retry=True)
            need(status==wire.ACCEPT,"sector erase refused")
            for i in range(128):
                data=sector.new[i*32:(i+1)*32]
                status,_=_exchange(rx,tx,mido,wire.DATA,nonce,slot=sector.index,
                                  index=i,payload=data,retry=True,timeout=8)
                need(status==wire.ACCEPT,"NOR page write refused")
                if progress and i%16==15:
                    progress(f"Writing sector {number+1}/{len(transition.modified)}",i+1,128)
            status,_=_exchange(rx,tx,mido,wire.SEAL,nonce,slot=sector.index,
                              timeout=25,retry=True)
            need(status==wire.VERIFIED,"NOR 4KiB sector CRC readback failed")
        status,_=_exchange(rx,tx,mido,wire.VERIFY,nonce,timeout=35)
        need(status==wire.VERIFIED,
             "final BN25 and BOTH JLFS app CRC verification failed")
        # Post-commit independent raw NOR bytes, not just a firmware ACK.
        for sector in transition.modified:
            actual=_read_sector(rx,tx,mido,sector.index,nonce,progress)
            need(actual==sector.new,
                 "physical post-VERIFY NOR read differs: "+hex(sector.address))
        receipt={"firmware_identity":IDENTITY,"physical_key":transition.key,
                 "new_bbd1_sha256":wire.sha(transition.new_bank),
                 "all_changed_raw_sectors_readback_verified":True,
                 "changed_sector_indices":[x.index for x in transition.modified],
                 "not_power_loss_atomic":True,
                 "pre_erase_physical_reads_per_sector":source_reads,
                 "post_verify_independent_raw_sector_readback":True}
        with (folder/"physical_transfer_receipt.json").open("x",encoding="utf-8") as fp:
            json.dump(receipt,fp,indent=2);fp.write("\n")
    return folder,receipt
