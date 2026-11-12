"""B-BOY Beta 1.2.7 — no-firmware-change FM816 drum workflow.

Replace WAV -> immutable current 16-voice bank -> CRC-neutral single pad
sector plan. Auto-discovers the SHA-pinned FM816 firmware and most recent
physically verified drum receipt. No MIDI or writes are performed here.

The running device is checked by beta126_drum_swap BEFORE every erase;
an automatically found receipt is NOT trusted merely due to its name.
"""
from __future__ import annotations
from pathlib import Path
from dataclasses import dataclass
import re

import bboy_beta124_drum_bank as drums
import bboy_beta126_drum_plan as plan
import bboy_beta126_drum_wire as wire
import beta125_crc_neutral_drum as neutral

KIT_ROOT=Path.home()/"Documents/FM1 B-Boy/Drum Kits"
BACKUP_ROOT=Path.home()/"Documents/FM1 B-Boy/Beta126_Drum_Backups"
REPO_ROOT=Path.home()/"Documents/GitHub/fm1-pocket-sampler"
FIRMWARE_CANDIDATES=(
 REPO_ROOT/"hardware/ac791n/build/beta126_fm816_manual_trial/FM816_OnePad_Drum_Writer_MANUAL_TRIAL_CANDIDATE.fwsc",
 REPO_ROOT/"hardware/ac791n/build/beta126_fm816_live_drum_review/BBOY_Beta126_FM-1_816_DRUM_WRITER_REVIEW_ONLY_DO_NOT_FLASH.fwsc"
)

class Stop(ValueError):pass
def need(ok,message):
    if not ok:raise Stop("STOP simplified drum workflow: "+message)

@dataclass(frozen=True)
class Current:
    firmware:Path
    receipt:Path|None
    bank:bytes
    kit:drums.Kit

def discover_firmware(explicit=None):
    if explicit:
        path=Path(explicit).expanduser()
        plan.firmware_plain(path)
        return path
    for path in FIRMWARE_CANDIDATES:
        if path.is_file() and not path.is_symlink():
            plan.firmware_plain(path) # NEVER silently accept another FWSC.
            return path
    raise Stop("verified FM816 firmware not found; select it in Advanced")

def latest_receipt(folder=BACKUP_ROOT):
    folder=Path(folder).expanduser()
    if not folder.exists():return None
    need(folder.is_dir() and not folder.is_symlink(),
         "physical receipt storage is unsafe")
    candidates=[p for p in folder.glob("Pad??_*")
                if p.is_dir() and not p.is_symlink()]
    if not candidates:return None
    need(all(re.fullmatch(r"Pad\d{2}_\d{8}T\d{12}Z",p.name)
             for p in candidates),
         "unrecognised physical drum receipt folder name")
    # Sort by UTC timestamp AFTER the pad number, never by the pad
    # number itself. Otherwise Pad09 incorrectly beats newer Pad03.
    newest=max(candidates,key=lambda p:p.name.split("_",1)[1])
    # Fail closed on newest, rather than reverting to an older snapshot.
    plan._verified_prior_bank(newest)
    return newest

def kit_from_bank(bank):
    parsed=neutral.inspect_compatible(bank)
    samples=[];names=[];offset=drums.HEADER_BYTES
    for voice,size in enumerate(drums.CAPACITY):
        info=parsed["pads"][voice]
        used=info["length"]
        need(type(used) is int and 0<used<=size,
             f"voice {voice} length invalid")
        encoded=bank[offset:offset+used]
        need(drums.sha(encoded)==info["sha256"],
             f"voice {voice} sound checksum changed")
        samples.append(encoded);names.append(info["name"])
        offset+=size
    need(offset==drums.TOTAL_BYTES,"BBD1 bank allocation changed")
    return drums.Kit(samples,names)

def current(firmware=None,receipt=None,backup_root=BACKUP_ROOT):
    exact_fw=discover_firmware(firmware)
    raw=plan.firmware_plain(exact_fw)
    chosen=Path(receipt).expanduser() if receipt else latest_receipt(backup_root)
    bank=plan._verified_prior_bank(chosen) if chosen else raw[plan.BANK_START:plan.BANK_END]
    return Current(exact_fw,chosen,bank,kit_from_bank(bank))

def prepare_wav(key,wav,start=0.0,duration=None,*,firmware=None,
                receipt=None,backup_root=BACKUP_ROOT,name=None):
    base=current(firmware,receipt,backup_root)
    need(type(key) is int and 1<=key<=16,"physical pad must be 01–16")
    edited=base.kit.replace_wav(key,Path(wav),start=start,duration=duration,
                                name=name)
    # Produce the exact transition from the current BN25 bank, not the
    # original shipped kit. One-pad whitelist is independently checked.
    flash=plan.firmware_plain(base.firmware)
    present=flash[:plan.BANK_START]+base.bank+flash[plan.BANK_END:]
    transition=wire.build_transition(present,edited,key)
    need(transition.old_bank==base.bank and
         [sector.index for sector in transition.modified[-2:]]==[0,1] and
         all(wire.allowed(key,s.index) for s in transition.modified) and
         transition.proof["crc16_unchanged"] is True,
         "one-pad transfer changed another voice or JLFS checksum")
    return base,edited,transition
