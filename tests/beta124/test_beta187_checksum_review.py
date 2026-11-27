"""B187 host C/Python parity, strict bounds, idle denial, no destructive commands."""
from pathlib import Path
import sys,subprocess,tempfile,unittest
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"companion"),str(ROOT/"scripts")]
import bboy_beta187_checksum_review as w
import bboy_beta183_drum_bulk_wire as old
import beta187_fm821_packed_checksums_native_review as builder
class Review(unittest.TestCase):
    def test_transform(self):
        source=builder.DRUM+'\n'+builder.BANK+'\n'+builder.DISPATCH
        changed=builder.transform(source)
        self.assertEqual(builder.reverse(changed,source),source)
        self.assertIn("#define b170_idle b187_idle",changed)
        self.assertIn("#undef b170_idle",changed)
        self.assertIn(builder.NEW_DISPATCH,changed)
        with self.assertRaises(Exception):builder.transform(changed)
    def test_c_wire(self):
        c=r"""
#include <stdio.h>
#include "beta187_checksum_core.h"
static unsigned calls;
static int digest(void *ctx,uint8_t op,uint8_t item,uint32_t *out){
    (void)ctx;calls++;*out=0x89abcdefu+item+op;return 0;
}
int main(void){
    uint8_t p[13],out[23];b183_answer a;
    while(fread(p,1,13,stdin)==13){
        unsigned before=calls;
        int rc=b187_receive(digest,0,p[0],p+1,12,&a);
        size_t n=rc?b187_reply(&a,out,sizeof(out)):0;
        putchar((int)n);putchar((int)(calls-before));
        if(fwrite(out,1,n,stdout)!=n)return 1;
    }return 0;
}
"""
        good=w.packet(w.BANK_CRC,7,3)
        drum=w.packet(w.DRUM_CRC,7,55)
        bad=bytearray(good);bad[7]=4;bad[-1]=old.checksum(bad[:-1])
        corrupted=bytearray(good);corrupted[-1]^=1
        packets=[b"\x01"+good,b"\x01"+drum,b"\x00"+good,b"\x01"+bytes(bad),b"\x01"+bytes(corrupted)]
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);(p/"t.c").write_text(c)
            subprocess.run(["cc","-std=c99","-I",str(ROOT/"hardware/ac791n/project"),
                            str(p/"t.c"),"-o",str(p/"t")],check=True,capture_output=True)
            raw=subprocess.run([str(p/"t")],input=b"".join(packets),check=True,capture_output=True).stdout
        frames=[];calls=[];pos=0
        while pos<len(raw):
            n=raw[pos];calls.append(raw[pos+1]);frames.append(raw[pos+2:pos+2+n]);pos+=2+n
        self.assertEqual(calls,[1,1,0,0,0])
        self.assertEqual(w.parse(frames[0][1:-1],w.BANK_CRC,7,3),0x89abcdef+3+w.BANK_CRC)
        self.assertEqual(w.parse(frames[1][1:-1],w.DRUM_CRC,7,55),0x89abcdef+55+w.DRUM_CRC)
        for frame in frames[2:]:self.assertEqual(len(frame),15)
    def test_crc_match_never_authorizes(self):
        import zlib
        a=bytes(76800);d=bytes(8192);raw=bytes(229376)
        source={"samples":dict.fromkeys("ABC",a),"dx7_bass":d,"drum_raw":raw}
        inv={"advisory_only":True,"banks":(zlib.crc32(a),)*3+(zlib.crc32(d),),
             "drum_sectors":(zlib.crc32(bytes(4096)),)*56}
        result=w.compare(inv,source)
        self.assertEqual(result["candidate_changed_banks"],[])
        self.assertEqual(result["candidate_changed_drum_sectors"],[])
        self.assertFalse(result["exact_equality_proven"]);self.assertFalse(result["write_authorized"])
        for op,i in ((w.BANK_CRC,4),(w.DRUM_CRC,56),(0x23,0)):
            with self.assertRaises(ValueError):w.packet(op,7,i)
if __name__=="__main__":unittest.main()
