#!/usr/bin/env python3
"""BK11J: validated DX7 bank protocol preview or native simulated end-to-end USB.

NO CoreMIDI/USB/serial device opens, no FWSC output, no flash commands to FM-1.
"""
from __future__ import annotations
import argparse,hashlib,importlib.util,json,subprocess,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
COMP=ROOT/'companion/bboy_dx7_wire.py'
SIM=ROOT/'tests/stageBK11J/bk11j_host_server.c'
PROJ=ROOT/'hardware/ac791n/project'

def load():
    spec=importlib.util.spec_from_file_location('bboy_dx7_wire',COMP)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module

def run_sim(w,bank):
    nonce=917
    with tempfile.TemporaryDirectory(prefix='bk11j_sim_') as temp:
        exe=Path(temp)/'bk11j_mock'
        cmd=['cc','-std=c11','-O2','-Wall','-Wextra','-Werror','-DBK11I_HOST_SIMULATION=1',
             '-I',str(PROJ),str(SIM),str(PROJ/'bk11j_wire.c'),
             str(PROJ/'bk11i_bank_write.c'),str(PROJ/'bk11b_bank.c'),'-o',str(exe)]
        build=subprocess.run(cmd,capture_output=True,text=True)
        if build.returncode:raise RuntimeError('host compile failed:\n'+build.stderr[-2000:])
        process=subprocess.Popen([str(exe)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE,text=True,bufsize=1)
        received=bytearray()
        try:
            for i,frame in enumerate(w.planned_frames(bank,nonce)):
                process.stdin.write(frame.hex()+'\n');process.stdin.flush()
                line=process.stdout.readline()
                if not line:raise RuntimeError('simulator terminated mid-transfer')
                op=frame[4];idx=frame[8]|frame[9]<<7
                status,chunk=w.parse_reply(bytes.fromhex(line.strip()),op=op,nonce=nonce,index=idx,
                                            with_data=(op==w.READ))
                expected=w.OK if op==w.CAPS else (w.VERIFIED if op in (w.VERIFY,w.READ_END) else w.ACCEPT)
                if status!=expected:raise RuntimeError(f'simulator rejected request #{i} op=0x{op:02x}: status={status}')
                if chunk:received.extend(chunk)
                if op==w.BEGIN:
                    # Lost BEGIN ACK retry: must ACK without re-erasing.
                    process.stdin.write(frame.hex()+'\n');process.stdin.flush()
                    retry=process.stdout.readline()
                    state,_=w.parse_reply(bytes.fromhex(retry.strip()),op=op,nonce=nonce)
                    if state!=w.ACCEPT:raise RuntimeError('duplicate BEGIN did not ACK')
                if op==w.DATA and idx==8:
                    # A stale BEGIN after data begins must never erase again.
                    retry=w.packet(w.BEGIN,nonce,payload=__import__('struct').pack('<I',w.crc(bank)))
                    process.stdin.write(retry.hex()+'\n');process.stdin.flush()
                    response=process.stdout.readline()
                    state,_=w.parse_reply(bytes.fromhex(response.strip()),op=w.BEGIN,nonce=nonce)
                    if state!=w.BUSY:raise RuntimeError('late BEGIN was not refused')
            process.stdin.write('QUIT\n');process.stdin.flush();process.stdin.close()
            rc=process.wait(timeout=5)
            if rc:raise RuntimeError('simulator exit code '+str(rc))
        finally:
            if process.poll() is None:process.kill();process.wait()
            if process.stdout:process.stdout.close()
            if process.stderr:process.stderr.close()
            if process.stdin and not process.stdin.closed:process.stdin.close()
        if bytes(received)!=bank:raise RuntimeError('simulated NOR readback differed from input!')
    return {'native_compiled':True,'chunks_sent':256,'chunks_read_back':256,
            'byte_exact_readback':True,'bank_sha256':hashlib.sha256(bank).hexdigest()}

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--bank',required=True,type=Path,help='BK11E generated 8192-byte bank image')
    mode=ap.add_mutually_exclusive_group(required=True)
    mode.add_argument('--preflight',action='store_true',help='validate image and frame plan, no C simulator')
    mode.add_argument('--simulate',action='store_true',help='compile native C and run full 0x04 upload+readback in RAM')
    args=ap.parse_args(argv)
    try:
        w=load();bank=w.read_bank(args.bank);info=w.inspect_bank(bank)
        if args.simulate:info.update(run_sim(w,bank))
        print('PASS BK11J:', 'native 256-chunk upload + readback' if args.simulate else 'validated transfer plan')
        print(json.dumps(info,indent=2))
        print('NO DEVICE ACCESS. PRODUCTION ERASE/PROGRAM LOCKED. NO NOR ADDRESS. DO NOT FLASH.')
        return 0
    except (OSError,ValueError,RuntimeError,subprocess.TimeoutExpired) as e:
        print('STOP BK11J:',e);return 1
if __name__=='__main__':raise SystemExit(main())
