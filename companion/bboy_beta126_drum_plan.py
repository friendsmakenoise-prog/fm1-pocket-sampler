"""Beta 1.2.6: exact-FM816 offline one-pad plan for FULL Companion.

No MIDI/USB imports, flash or NOR writes. Validates the owner-linked FM816
review FWSC, optional previous physically verified drum-transfer receipt,
and one prepared 16-pad .bbdk with exactly ONE voice replacement. Produces
encrypted physical sector images for the existing beta126_drum_swap client.

SOURCE: the original exact FM816 16-drum bank OR an audited receipt of a
successful prior FM816 transfer, NEVER an arbitrary new unverified bank.
"""
from __future__ import annotations
from pathlib import Path
import hashlib
import json

import stageaz_fwsc as fw
import stagebe_package as be
import bboy_beta124_drum_bank as drums
import beta125_crc_neutral_drum as neutral
import bboy_beta126_drum_wire as wire

IDENTITY="FM-1_816"
FWSC_SHA256="059ed626b03004e5e3bef67d9cfa5c3f4c9f99655b1e28cd7607c0f29a5cf840"
KICK_BBD1_SHA256="93aa1902440805e70aeb40d41ceec128175833ecaae325c05bc3958daa4f54db"
MAX_FWSC_BYTES=4_000_000
MAX_RECEIPT_BYTES=50_000
BANK_START=0x5A000
BANK_END=0x92000

class Stop(ValueError):pass
def need(ok,why):
    if not ok:raise Stop("STOP FM816 one-pad preparation: "+why)
def sha(blob):
    return hashlib.sha256(blob).hexdigest()

def _file(path,max_bytes):
    p=Path(path).expanduser()
    need(p.is_file() and not p.is_symlink() and
         0<p.stat().st_size<=max_bytes,"missing, symlinked or oversize source: "+str(p))
    return p.read_bytes()

def firmware_plain(path):
    raw=_file(path,MAX_FWSC_BYTES)
    need(sha(raw)==FWSC_SHA256,"not the exact independently audited FM816 FWSC")
    _,parts=fw.parse(raw,IDENTITY)
    need(len(parts)==8 and len(parts[0]["raw"])==fw.FLASH,
         "FM816 eight-member UFW geometry changed")
    plain=fw.decrypt_flash(parts[0]["raw"])
    rows=be.section_rows(plain)
    need((be.APP,be.CFG,be.CFG_LEN)==(0x4120,0x920dc,383) and
         fw.crc(plain[be.APP:be.CFG])==rows["app"]["data_crc"] and
         fw.crc(plain[0x4020:be.CFG+be.CFG_LEN])==rows["area"]["data_crc"],
         "parent FM816 app / area JLFS CRC invalid")
    need(sha(plain[BANK_START:BANK_END])==KICK_BBD1_SHA256,
         "FM816 baseline is not original custom Kick01")
    drums.inspect_image(plain[BANK_START:BANK_END])
    return plain

def _verified_prior_bank(folder):
    folder=Path(folder).expanduser()
    need(folder.is_dir() and not folder.is_symlink(),"prior receipt directory missing")
    manifest=json.loads(_file(folder/"manifest.json",MAX_RECEIPT_BYTES))
    receipt=json.loads(_file(folder/"physical_transfer_receipt.json",MAX_RECEIPT_BYTES))
    bank=_file(folder/"new_drums_expected.bbd1",drums.TOTAL_BYTES)
    need(len(bank)==drums.TOTAL_BYTES and
         receipt.get("firmware_identity")==IDENTITY and
         receipt.get("all_changed_raw_sectors_readback_verified") is True and
         manifest.get("format")=="BBOY-BETA126-DRUM-APP-TAIL-TRANSFER-SOURCE" and
         manifest.get("firmware_identity")==IDENTITY and
         receipt.get("new_bbd1_sha256")==sha(bank)==manifest.get("target_bbd1_sha256"),
         "previous physically verified receipt does not match new BBD1 bytes")
    need(len(neutral.inspect_compatible(bank)["pads"])==16,
         "previously sent 16-pad BBD1 / BN25 metadata corrupt")
    return bank

def prepare(firmware,kit,key,prior_receipt=None):
    """Exact offline plan, no hardware access and no files written."""
    parent=firmware_plain(firmware)
    need(type(key) is int and 1<=key<=16,"physical pad 01..16 required")
    if prior_receipt:
        old=_verified_prior_bank(prior_receipt)
        current=parent[:BANK_START]+old+parent[BANK_END:]
        orig=be.section_rows(parent)
        need(fw.crc(current[be.APP:be.CFG])==orig["app"]["data_crc"] and
             fw.crc(current[0x4020:be.CFG+be.CFG_LEN])==orig["area"]["data_crc"],
             "prior receipt's bank no longer retains immutable app CRC")
    else:
        current=parent
    updated=drums.Kit.load(Path(kit))
    plan=wire.build_transition(current,updated,key)
    need(plan.proof["crc16_unchanged"] is True and
         plan.proof["physical_key"]==key and
         len(plan.modified)>=3 and
         all(wire.allowed(key,s.index) for s in plan.modified) and
         [s.index for s in plan.modified[-2:]]==[0,1],
         "updated one-pad transfer exceeds its NOR sector ownership")
    return plan

def summary(plan):
    need(isinstance(plan,wire.DrumTransition),"no prepared one-pad transfer")
    return {
        "firmware_identity":IDENTITY,"physical_key":plan.key,
        "changed_sector_indices":[s.index for s in plan.modified],
        "changed_sector_addresses":[hex(s.address) for s in plan.modified],
        "read_before_write_required":True,
        "raw_sector_pre_erasure_backup_required":True,
        "new_16_drum_sha256":sha(plan.new_bank),
        "old_16_drum_sha256":sha(plan.old_bank),
        "device_access":False,
        "power_loss_atomic":False,
        "manufacturer_recovery_proven":False
    }
