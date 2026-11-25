"""Offline negotiated wire tests; no actual device or FWSC."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import subprocess
import sys
import unittest
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"companion"),str(ROOT/"scripts")]
import bboy_beta183_packed128_wire as wire
import bboy_beta183_packed128_read as reader
import bboy_beta183_drum_bulk_wire as old
import test_beta183_bulk_protocol as prev
import test_beta180_fm821_speed_profile as assets

class PackedWireTests(unittest.TestCase):
    def test_geometry_and_legacy_refusal(self):
        for op in (old.CAPS,old.READ128,0x21,0x23,0x7f):
            with self.assertRaises(ValueError):wire.packet(op,1)
        for sector,index in ((56,0),(0,32),(-1,0)):
            with self.assertRaises(ValueError):wire.packet(wire.READ,1,sector,index)
        self.assertEqual(len(wire.packet(wire.READ,7,55,31)),12)
        self.assertEqual(len(wire.encode_reply(wire.CAPS,7)),13)
        self.assertEqual(len(wire.encode_reply(wire.READ,7,55,31,bytes(128))),160)

    def test_bad_ack(self):
        good=wire.encode_reply(wire.READ,7,1,2,bytes(128))
        corrupt=bytearray(good);corrupt[13]^=1
        badmask=bytearray(good);badmask[156]=4;badmask[-1]=old.checksum(badmask[:-1])
        for raw in (bytes(corrupt),bytes(badmask),good[:-1],
                    wire.encode_reply(wire.READ,7,1,2,status=old.LOCKED),
                    old.encode_reply(old.READ128,7,1,2,bytes(128))):
            with self.assertRaises(ValueError):
                wire.parse_reply(raw,op=wire.READ,nonce=7,sector=1,index=2)

    def test_timeout_aborts_without_retry(self):
        clock=prev.Clock();rx=prev.Rx(lambda req:());tx=prev.Tx(rx)
        with self.assertRaisesRegex(RuntimeError,"no automatic retry"):
            reader.exchange(rx,tx,prev.MIDO,wire.CAPS,7,
                            monotonic=clock.monotonic,sleep=clock.sleep)
        self.assertEqual(len(tx.sent),1)

    def test_full_dual_read(self):
        assets.B180PerfReviewTests.setUpClass()
        bank=assets.B180PerfReviewTests.raw
        plain=assets.B180PerfReviewTests.plain
        def reply(req):
            op=req[4];nonce=req[5]|req[6]<<7
            sector=req[7];index=req[8]|req[9]<<7
            offset=sector*4096+index*128
            payload=bank[offset:offset+128] if op==wire.READ else b""
            return [SimpleNamespace(type="sysex",data=wire.encode_reply(
                op,nonce,sector,index,payload))]
        rx=prev.Rx(reply);tx=prev.Tx(rx)
        report=reader.capture_with_virtual_transport(rx,tx,prev.MIDO)
        self.assertEqual(report["drum_raw"],bank)
        self.assertEqual(report["drums"],plain)
        self.assertEqual(report["packed_profile"]["reads"],3584)
        self.assertEqual(len(tx.sent),3585)
        self.assertEqual(tx.sent[0][4],wire.CAPS)
        self.assertTrue(all(req[4]==wire.READ for req in tx.sent[1:]))

    def test_native_c_wire_parity_and_rejection(self):
        src=r'''
#include <stdio.h>
#include "beta183_packed128_wire.h"
static unsigned reads;
static int read_data(void *ctx,uint32_t addr,uint8_t *dst,uint32_t n){
    (void)ctx;reads++;
    for(uint32_t i=0;i<n;i++)dst[i]=(uint8_t)((addr-B183_BASE+i)*7u+3u);
    return 0;
}
int main(void){
    uint8_t req[12],out[272];
    b183_answer ans;
    b183_read_backend backend={read_data,0};
    while(fread(req,1,12,stdin)==12){
        unsigned before=reads;
        int rc=b183_packed_receive(&backend,1,1,req,12,&ans);
        size_t n=rc?b183_packed_reply(&ans,out,sizeof(out)):0;
        if(putchar((int)(n&255))==EOF||putchar((int)(n>>8))==EOF||
           putchar((int)(reads-before))==EOF)return 1;
        if(fwrite(out,1,n,stdout)!=n)return 2;
    }
    return 0;
}
'''
        valid=wire.packet(wire.READ,123,55,31)
        corrupt=bytearray(valid);corrupt[-1]^=1
        forbidden=bytearray(valid);forbidden[4]=0x23
        forbidden[-1]=old.checksum(forbidden[:-1])
        legacy=bytearray(valid);legacy[3]=6;legacy[-1]=old.checksum(legacy[:-1])
        bad_sector=bytearray(valid);bad_sector[7]=56;bad_sector[-1]=old.checksum(bad_sector[:-1])
        old_read=old.packet(old.READ128,123,55,31)
        packets=[wire.packet(wire.CAPS,123),valid,bytes(corrupt),
                 bytes(forbidden),bytes(legacy),bytes(bad_sector),old_read]
        with TemporaryDirectory() as td:
            c=Path(td)/"wire.c";exe=Path(td)/"wire"
            c.write_text(src)
            subprocess.run(["cc","-std=c99","-Wall","-Wextra","-Werror",
                            "-I",str(ROOT/"hardware/ac791n/project"),
                            str(c),"-o",str(exe)],check=True,capture_output=True)
            result=subprocess.run([str(exe)],input=b"".join(packets),
                                  check=True,capture_output=True).stdout
        frames=[];counts=[];pos=0
        while pos<len(result):
            n=int.from_bytes(result[pos:pos+2],"little")
            counts.append(result[pos+2]);frames.append(result[pos+3:pos+3+n])
            pos+=3+n
        offset=55*4096+31*128
        payload=bytes(((offset+i)*7+3)&255 for i in range(128))
        self.assertEqual(counts,[0,1,0,0,0,0,1])
        self.assertEqual(frames[0],b"\xf0"+wire.encode_reply(wire.CAPS,123)+b"\xf7")
        self.assertEqual(frames[1],b"\xf0"+wire.encode_reply(wire.READ,123,55,31,payload)+b"\xf7")
        self.assertEqual(frames[4],b"")
        self.assertEqual(frames[6],b"\xf0"+old.encode_reply(old.READ128,123,55,31,payload)+b"\xf7")

if __name__=="__main__":unittest.main()
