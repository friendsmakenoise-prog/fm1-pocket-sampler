#!/usr/bin/env python3
"""FM816 native USB 0x05 *READ-ONLY* physical snare preflight.

Run only AFTER separately installing/booting the independently audited
FM816 image. Checks exact live FM-1_816 identity and USB 0x05 CAPS;
then reads each of physical pad02's four expected 4KiB NOR sectors
TWICE and compares with the SHA-pinned, separately reviewed FWSC.
This does NOT flash, erase, write any NOR byte, request M-UPGRADE,
or send BEGIN/SELECT/DATA/SEAL/VERIFY/ABORT. Only CAPS and READ.
A failure does NOT authorise trying the destructive transfer.

The full Companion remains the primary application. This is a small
read-only diagnostic for the first hardware bring-up, not a second app.
"""
from __future__ import annotations
import argparse
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import beta126_fm816_prepare_manual_trial as staging
import bboy_beta126_drum_plan as planner
import bboy_beta126_drum_wire as wire
import beta126_drum_swap as live

class Stop(RuntimeError):
    pass
def need(ok,message):
    if not ok:raise Stop("STOP FM816 physical READ-ONLY preflight: "+message)

def plan_from_trial(trial_dir=staging.DEST):
    root=Path(trial_dir).expanduser()
    need(root.is_dir() and not root.is_symlink(),
         "verified FM816 manual trial folder missing")
    need(staging.verify(root) is True,
         "trial bundle manifest/firmware/4-bank archive changed")
    preview=planner.prepare(root/staging.TRIAL_FWSC,
                            root/staging.SNARE_KIT,2)
    need(preview.key==2 and
         [x.index for x in preview.modified]==[17,18,0,1] and
         all(wire.allowed(2,x.index) for x in preview.modified),
         "prepared source isn't the reviewed physical SNARE 02 plan")
    return preview

def compare_double_read(sector,first,second):
    need(len(first)==len(second)==wire.SECTOR,
         f"sector {hex(sector.address)} read was incomplete")
    need(first==second,
         f"sector {hex(sector.address)} changed between independent reads")
    need(first==sector.old,
         f"sector {hex(sector.address)} does not match encrypted FM816 source; "
         "NO NOR ERASE MAY BE ATTEMPTED")
    need(wire.crc(first)==sector.expected_old_crc,
         f"sector {hex(sector.address)} raw physical CRC mismatch")
    return wire.sha(first)

def probe(trial_dir,port):
    transition=plan_from_trial(trial_dir)
    usb=live._usb()
    ports=usb.list_ports()
    need(isinstance(port,str) and bool(port) and
         port in ports.inputs and port in ports.outputs,
         "choose a matching FM-1 MIDI input+output port explicitly")
    identity=usb.probe_identity(port,port,timeout=3.0)
    need(identity==live.IDENTITY=="FM-1_816",
         f"live firmware is {identity!r}; expected FM-1_816, NO WRITE")
    mido=usb._mido()
    import secrets
    nonce=secrets.randbelow(16383)+1
    verified=[]
    with mido.open_input(port) as rx,mido.open_output(port) as tx:
        status,_=live._exchange(rx,tx,mido,wire.CAPS,nonce,timeout=4.0,retry=True)
        need(status==wire.OK,"FM816 physical device did not acknowledge USB05 CAPS")
        for position,sector in enumerate(transition.modified,1):
            print(f"READ ONLY {position}/{len(transition.modified)}: "
                  f"sector {hex(sector.address)} twice",flush=True)
            first=live._read_sector(rx,tx,mido,sector.index,nonce)
            second=live._read_sector(rx,tx,mido,sector.index,nonce)
            digest=compare_double_read(sector,first,second)
            verified.append({"sector":sector.index,
                             "address":hex(sector.address),
                             "raw_sha256":digest})
            print("PASS: double physical READ matched source",
                  hex(sector.address),digest,flush=True)
    result={
        "firmware_identity":identity,
        "physical_pad":2,
        "read_only":True,
        "device_nor_writes":False,
        "physical_sector_count":4,
        "double_reads_per_sector":2,
        "source_reviewed_fm816_fwsc_sha256":planner.FWSC_SHA256,
        "all_four_old_encrypted_sectors_match":True,
        "bootloader_recovery_proven":False,
        "app_tail_write_proven":False,
        "sectors":verified,
    }
    print("PASS FM816 PHYSICAL USB05 READ-ONLY FOUR-SECTOR PREFLIGHT")
    print("All 4 physical sectors read twice and matched exact reviewed FM816")
    print("NO BEGIN / NO SELECT / NO DATA / NO SEAL / NO VERIFY / NO NOR WRITE")
    print("WRITER REMAINS UNTESTED; POWER-CUT BOOT RECOVERY UNPROVEN")
    return result

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    choices=parser.add_mutually_exclusive_group(required=True)
    choices.add_argument("--list-ports",action="store_true",
                         help="Only list MIDI endpoints; send zero MIDI messages")
    choices.add_argument("--check-offline",action="store_true",
                         help="Only verify staged firmware+kit; zero MIDI")
    choices.add_argument("--probe",action="store_true",
                         help="FM816 identity, 0x05 CAPS then four double-READs")
    parser.add_argument("--port",help="Exact name shared by FM-1 MIDI input/output")
    parser.add_argument("--trial-dir",type=Path,default=staging.DEST)
    args=parser.parse_args(argv)
    try:
        if args.list_ports:
            usb=live._usb()
            ports=usb.list_ports()
            print("Inputs:",*["  "+p for p in ports.inputs],sep="\n")
            print("Outputs:",*["  "+p for p in ports.outputs],sep="\n")
            print("NO MIDI SENT")
        elif args.check_offline:
            transition=plan_from_trial(args.trial_dir)
            print("PASS FM816 SOURCE-ONLY PRECHECK — Pad02 sectors:",
                  [hex(s.address) for s in transition.modified])
            print("NO USB / NO MIDI / NO NOR / NO M-UPGRADE")
        else:
            need(bool(args.port),"--probe requires exact --port name")
            probe(args.trial_dir,args.port)
        return 0
    except (Stop,staging.Stop,planner.Stop,wire.DrumWireError,
            live.Stop,RuntimeError,OSError,ValueError,ImportError,TimeoutError) as e:
        print("STOP FM816 READ-ONLY probe:",e,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
