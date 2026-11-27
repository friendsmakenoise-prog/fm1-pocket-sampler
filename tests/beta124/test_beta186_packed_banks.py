"""Host C/Python parity and bounded session tests. No USB device."""
from pathlib import Path
import sys
import subprocess
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"companion"),str(ROOT/"scripts")]
import bboy_beta186_packed_bank_review as w
import bboy_beta183_packed128_wire as drum
import test_beta183_bulk_protocol as v
import test_beta180_fm821_speed_profile as assets

class PackedBanks(unittest.TestCase):
    def test_full_capture(self):
        assets.B180PerfReviewTests.setUpClass()
        f=assets.B180PerfReviewTests()
        banks=[f.sample_reader(s) for s in "ABC"]+[f.dx7_reader()]
        def reply(req):
            op=req[4];nonce=req[5]|req[6]<<7
            bank=req[7];index=req[8]|req[9]<<7
            if op in (drum.CAPS,drum.READ):
                off=bank*4096+index*128
                raw=f.raw[off:off+128] if op==drum.READ else b""
                body=drum.encode_reply(op,nonce,bank,index,raw)
            else:
                raw=banks[bank][index*128:(index+1)*128] if op==w.READ else b""
                body=w.encode_reply(op,nonce,bank,index,raw)
            return [SimpleNamespace(type="sysex",data=body)]
        rx=v.Rx(reply);tx=v.Tx(rx)
        with patch.object(w.drums.original.bass,"inspect_bank",return_value={"dx7_voices":50,"bass_voices":10}):
            data=w.capture_review(rx,tx,v.MIDO)
        self.assertEqual(data["samples"],dict(zip("ABC",banks[:3])))
        self.assertEqual(data["dx7_bass"],banks[3]);self.assertEqual(data["drum_raw"],f.raw)
        self.assertEqual(data["packed_all_bank_review"]["total_data_replies"],7312)
        self.assertEqual(len(tx.sent),7330)
    def test_bounds_and_timeout(self):
        for op,bank,index in ((w.READ,0,600),(w.READ,3,64),(w.READ,4,0),(w.OPEN,0,1),(0x23,0,0)):
            with self.assertRaises(ValueError):w.packet(op,1,bank,index)
        clock=v.Clock();rx=v.Rx(lambda req:());tx=v.Tx(rx)
        with self.assertRaisesRegex(RuntimeError,"no retry"):
            w.exchange(rx,tx,v.MIDO,w.CAPS,1,monotonic=clock.monotonic,sleep=clock.sleep)
        self.assertEqual(len(tx.sent),1)
    def test_c_session_and_wire_parity(self):
        source=r"""
#include <stdio.h>
#include "beta186_packed_bank_core.h"
static unsigned reads;
static uint32_t checksum(uint32_t c,const uint8_t *p,size_t n){
    for(size_t i=0;i<n;i++)c+=p[i];return c;
}
static int validate(void *ctx,uint8_t bank,uint32_t *crc){
    (void)ctx;*crc=(uint32_t)b186_blocks(bank)*128u*bank;return 0;
}
static int rd(void *ctx,uint8_t bank,uint32_t off,uint8_t *out,uint32_t n){
    (void)ctx;if(bank>=4||off+n>(uint32_t)b186_blocks(bank)*128u||n!=128)return -1;
    reads++;for(unsigned i=0;i<n;i++)out[i]=bank;return 0;
}
int main(void){
    b186_session s={0};b186_backend f={validate,rd,checksum,0};b183_answer a;
    uint8_t req[12],out[162];uint32_t now=0;
    while(fread(req,1,12,stdin)==12){
        unsigned before=reads;
        int rc=b186_receive(&s,&f,1,now++,req,12,&a);
        size_t n=rc?b186_reply(&a,out,sizeof(out)):0;
        putchar((int)n);putchar((int)(reads-before));
        if(fwrite(out,1,n,stdout)!=n)return 1;
    }
    return 0;
}
"""
        packets=[w.packet(w.CAPS,7),w.packet(w.OPEN,7,3)]
        packets += [w.packet(w.READ,7,3,i) for i in range(64)]
        packets += [w.packet(w.END,7,3),w.packet(w.READ,7,3,0),
                    w.packet(w.OPEN,8,0),w.packet(w.READ,8,0,1),
                    w.packet(w.READ,8,0,0)]
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);(p/"test.c").write_text(source)
            subprocess.run(["cc","-std=c99","-I",str(ROOT/"hardware/ac791n/project"),
                           str(p/"test.c"),"-o",str(p/"test")],check=True,capture_output=True)
            raw=subprocess.run([str(p/"test")],input=b"".join(packets),check=True,capture_output=True).stdout
        frames=[];reads=[];pos=0
        while pos<len(raw):
            n=raw[pos];reads.append(raw[pos+1]);frames.append(raw[pos+2:pos+2+n]);pos+=2+n
        self.assertEqual(sum(reads),64)
        for i in range(64):
            self.assertEqual(frames[i+2],b"\xf0"+w.encode_reply(w.READ,7,3,i,b"\x03"*128)+b"\xf7")
        self.assertEqual(frames[66],b"\xf0"+w.encode_reply(w.END,7,3)+b"\xf7")
        for i in (67,69,70):self.assertEqual(frames[i][12],8)
if __name__=="__main__":unittest.main()
