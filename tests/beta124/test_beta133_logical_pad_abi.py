"""Beta133 stable logical pad name/address contract, native C + Python.

All tests run against validated BBD1 memory on the HOST. No FM-1
firmware is modified, no USB/NOR access, and no write opcode is enabled.
"""
from __future__ import annotations
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import bboy_beta124_drum_bank as drums

HARNESS=r"""
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "beta133_logical_sound_read_adapter.c"

static void req(uint8_t *p,uint8_t op,uint8_t key,uint16_t index){
    unsigned i,checksum=0u;
    p[0]=0x7du;p[1]=0x42u;p[2]=0x42u;p[3]=0x06u;p[4]=op;
    p[5]=1u;p[6]=0u;p[7]=key;
    p[8]=(uint8_t)(index&127u);p[9]=(uint8_t)(index>>7u);
    p[10]=0u;
    for(i=0u;i<11u;i++)checksum+=p[i];
    p[11]=(uint8_t)((127u-(checksum&127u))&127u);
}
int main(int argc,char**argv){
    static uint8_t bank[B124_BYTES];
    b133_logical_view view;
    bbls_backend backend;
    bbls_pad_info snare2,snare3,kick;
    bbls_answer answer;
    uint8_t request[12],reply[BBLS_REPLY_WITHDATA];
    FILE*in;
    size_t count;
    assert(argc==2);
    in=fopen(argv[1],"rb");assert(in);
    count=fread(bank,1u,B124_BYTES,in);
    assert(count==B124_BYTES);
    assert(fgetc(in)==EOF);
    assert(fclose(in)==0);
    assert(b133_logical_open(&view,bank,B124_BYTES)==0);
    assert(b133_pad_info(&view,2u,&snare2)==0);
    assert(b133_pad_info(&view,3u,&snare3)==0);
    assert(b133_pad_info(&view,1u,&kick)==0);
    assert(snare2.physical_key==2u && snare3.physical_key==3u);
    assert(snare2.voice==6u && snare3.voice==4u);
    assert(!strncmp((const char*)snare2.label,"SNARE",5u));
    assert(!strncmp((const char*)snare3.label,"SNARE",5u));
    assert(kick.voice==7u && kick.physical_key==1u);
    assert(snare2.bytes==777u && snare3.bytes==888u);
    backend=b133_logical_backend(&view,"FM-1_817",1u);
    req(request,BBLS_HELLO,0u,0u);
    assert(bbls_receive(&backend,request,sizeof(request),&answer)==1);
    assert(answer.status==BBLS_ACCEPT && answer.with_data);
    assert(answer.data[0]==1u && answer.data[2]==16u);
    assert(answer.data[4]==BBLS_CAP_READ); /* NEVER advertises WRITE */
    assert(bbls_reply(&answer,reply,sizeof(reply))==79u);
    assert(reply[0]==0xf0u&&reply[78]==0xf7u);

    /* Same label is accepted on different physical keys. */
    req(request,BBLS_PAD_INFO,2u,0u);
    assert(bbls_receive(&backend,request,sizeof(request),&answer)==1);
    assert(answer.status==BBLS_ACCEPT&&answer.data[0]==2u);
    assert(answer.data[1]==6u);
    assert(!strncmp((char*)(answer.data+20),"SNARE",5u));
    req(request,BBLS_PAD_INFO,3u,0u);
    assert(bbls_receive(&backend,request,sizeof(request),&answer)==1);
    assert(answer.status==BBLS_ACCEPT&&answer.data[0]==3u);
    assert(answer.data[1]==4u);
    assert(!strncmp((char*)(answer.data+20),"SNARE",5u));

    req(request,BBLS_PAD_READ,2u,0u);
    assert(bbls_receive(&backend,request,sizeof(request),&answer)==1);
    assert(answer.status==BBLS_ACCEPT&&answer.with_data);
    assert(answer.data[0]==0x77u);
    req(request,BBLS_PAD_READ,3u,0u);
    assert(bbls_receive(&backend,request,sizeof(request),&answer)==1);
    assert(answer.status==BBLS_ACCEPT&&answer.with_data);
    assert(answer.data[0]==0x88u);
    req(request,BBLS_PAD_READ,2u,127u);
    assert(bbls_receive(&backend,request,sizeof(request),&answer)==1);
    assert(answer.status==BBLS_INVALID);
    req(request,BBLS_BEGIN_STAGE,2u,0u);
    assert(bbls_receive(&backend,request,sizeof(request),&answer)==1);
    assert(answer.status==BBLS_UNSUPPORTED);
    req(request,BBLS_STAGE_DATA,2u,0u);
    assert(bbls_receive(&backend,request,sizeof(request),&answer)==1);
    assert(answer.status==BBLS_UNSUPPORTED);
    req(request,BBLS_STAGE_COMMIT,2u,0u);
    assert(bbls_receive(&backend,request,sizeof(request),&answer)==1);
    assert(answer.status==BBLS_UNSUPPORTED);
    /* Exact same bytes read with disabled idle must NOT be readable. */
    backend.idle=0u;
    req(request,BBLS_PAD_INFO,2u,0u);
    assert(bbls_receive(&backend,request,sizeof(request),&answer)==1);
    assert(answer.status==BBLS_LOCKED);
    bank[B124_BYTES-1u]^=1u;
    assert(b133_logical_open(&view,bank,B124_BYTES)!=0);
    assert(!view.mounted);
    return 0;
}
"""

class LogicalPadLabels(unittest.TestCase):
    def test_native_c_16_pad_readonly_abi_allows_duplicate_labels(self):
        cc=shutil.which("cc")
        if not cc:self.skipTest("native C compiler unavailable")
        labels=list(drums.SAMPLE_NAMES)
        labels[drums.KEY_TO_VOICE[1]]="SNARE"
        labels[drums.KEY_TO_VOICE[2]]="SNARE"
        chunks=[bytes((i+21,))*size for i,size in
                enumerate(drums.ORIGINAL_LENGTHS)]
        chunks[drums.KEY_TO_VOICE[1]]=b"\x77"*777
        chunks[drums.KEY_TO_VOICE[2]]=b"\x88"*888
        kit=drums.Kit(chunks,labels)
        bank=drums.image_from_kit(kit)
        with tempfile.TemporaryDirectory() as temp:
            base=Path(temp)
            (base/"test.c").write_text(HARNESS)
            (base/"bank.bin").write_bytes(bank)
            exe=base/"core-test"
            proc=subprocess.run([
                cc,"-std=c11","-O2","-Wall","-Wextra","-Werror",
                "-I",str(ROOT/"hardware/ac791n/project"),
                str(base/"test.c"),
                str(ROOT/"hardware/ac791n/project/beta124_drum_image.c"),
                "-o",str(exe)
            ],text=True,capture_output=True)
            self.assertEqual(proc.returncode,0,
                             "C ABI compile failed: "+proc.stderr)
            run=subprocess.run([str(exe),str(base/"bank.bin")],
                               text=True,capture_output=True)
            self.assertEqual(run.returncode,0,
                             "read-only logical service failed: "+run.stderr)

if __name__=="__main__":
    unittest.main()
