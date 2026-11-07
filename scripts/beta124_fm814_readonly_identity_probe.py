#!/usr/bin/env python3
"""READ ONLY: identify firmware presently running on FM-1 via existing probe.

Useful if the manufacturer's M-UPGRADE says the requested package has
the same identity as an installed/pending FM813 upgrade. This sends
ONLY the established identity request, never begins sound-bank
transfer, firmware update, NOR programming or project reset.
"""
from __future__ import annotations
import argparse
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"companion"))

class Stop(RuntimeError):pass
def need(cond,msg):
    if not cond:raise Stop("STOP FM-1 identity-only probe: "+msg)

def probe(port="Felucca"):
    import beta100_sample_swap as sample
    _,usb=sample.modules()
    ports=usb.list_ports()
    need(port in ports.inputs and port in ports.outputs,
         "USB MIDI device must exist as both IN and OUT: "+port)
    name=usb.probe_identity(port,port,timeout=3.0)
    need(isinstance(name,str) and
         name.startswith("FM-1_") and len(name)==8,
         "unexpected firmware identity: "+repr(name))
    print("PASS: PHYSICAL FM-1 FIRMWARE IDENTITY (READ ONLY):",name)
    print("Reviewed version-bumped trial package identity: FM-1_814")
    print("Neither sound-bank nor firmware flashing performed.")
    if name=="FM-1_814":
        print("STOP: device ALREADY reports FM-1_814; do not repeat same-identity M-UPGRADE.")
    elif name in ("FM-1_812","FM-1_813"):
        print("PASS: reviewed FM-1_814 uses a DISTINCT UFW/device identity.")
    else:
        print("NOTICE: device has a different FM-1 identity; confirm rollback before update.")
    return name

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--port",default="Felucca")
    args=ap.parse_args(argv)
    try:
        name=probe(args.port)
        return 1 if name=="FM-1_814" else 0
    except (RuntimeError,OSError,ValueError,ImportError,KeyboardInterrupt) as exc:
        print("STOP read-only FM-1 identity probe:",exc,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
