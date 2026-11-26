#!/usr/bin/env python3
"""Owner-controlled read-only capture of saved song and all sound banks."""
import argparse
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"companion"),str(ROOT/"scripts")]
import bboy_beta183_complete_capture as capture
import bboy_usb as usb

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--capture",action="store_true",required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--input-port")
    p.add_argument("--output-port")
    args=p.parse_args()
    try:
        ports=usb.list_ports()
        if args.input_port or args.output_port:
            pair=(args.input_port,args.output_port)
        else:pair=usb.likely_pair(ports)
        if not pair or pair[0] not in ports.inputs or pair[1] not in ports.outputs:
            raise ValueError("unique FM-1 MIDI pair unavailable; specify both ports")
        print("Selected MIDI pair:",pair,flush=True)
        print("READ ONLY: no firmware or device writes. Keep the FM-1 idle.",flush=True)
        seen={}
        def progress(label,done,total):
            percent=int(100*done/total) if total else 0
            if seen.get(label,-10)+10<=percent or percent==100:
                seen[label]=percent
                print(f"{label}: {done}/{total}",flush=True)
        result=capture.capture(args.output,*pair,progress=progress)
        print(json.dumps(result,indent=2,sort_keys=True))
        print("Saved complete project:",args.output.expanduser())
        return 0
    except (ValueError,RuntimeError,OSError,KeyError,TypeError) as exc:
        print("STOP:",exc,file=sys.stderr)
        return 1
if __name__=="__main__":raise SystemExit(main())
