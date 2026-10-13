"""Compile new USB handler with mocked USB hooks, check real C byte output.

No hardware flash access or JieLi toolchain. This exercises the SAME C handler
which the source overlay injects into the compiled firmware, including its
frame matching, 7-bit boundaries, checksum, read-only source and reply shape.
"""
import importlib.util,os,shutil,subprocess,tempfile,unittest
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'hardware'/'ac791n'/'tools'))
import beta694_readonly_caps as caps
# App companion folder separately supplied when run outside this kit.

HARNESS_HEAD='''#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
static uint8_t flash_ok=1;
static uint8_t frame[16]={0x7d,0x42,0x42,1,1,13,9};
static uint32_t frame_len=7,frame_ready=1;
static uint8_t reply[256];
static uint32_t reply_len,done_count;
static int ota_frame_get(const uint8_t **p,uint32_t *n){if(!frame_ready)return 0;*p=frame;*n=frame_len;return 1;}
static void ota_frame_done(void){frame_ready=0;done_count++;}
static int ota_wire_send(const uint8_t *p,uint32_t n){if(n>sizeof reply)return -1;memcpy(reply,p,n);reply_len=n;return 0;}
'''
HARNESS_TAIL='''
int main(void){
  uint32_t i;
  if(bb694_caps_service()!=1u || done_count!=1u || reply_len!=39u)return 1;
  if(reply[0]!=0xF0 || reply[38]!=0xF7)return 2;
  for(i=1;i+1<reply_len;i++)if(reply[i]>127)return 3;
  /* Emit exactly the SysEx payload without F0 and F7 to Python parser. */
  for(i=1;i<38;i++)printf("%02x",reply[i]);
  puts("");
  /* Unknown command MUST be left in the original OTA queue. */
  frame_ready=1;frame[4]=0x7e;
  if(bb694_caps_service()!=0u || !frame_ready || done_count!=1u)return 4;
  return 0;
}
'''

class CompiledCHostTests(unittest.TestCase):
    def test_compile_execute_and_decode_wire_reply(self):
        cc=shutil.which('clang') or shutil.which('gcc')
        if not cc:self.skipTest('No host C compiler installed')
        with tempfile.TemporaryDirectory() as path:
            src=Path(path)/'caps.c';exe=Path(path)/'caps'
            src.write_text(HARNESS_HEAD+caps.CORE+HARNESS_TAIL)
            p=subprocess.run([cc,'-std=c11','-Wall','-Wextra','-Werror','-Os',str(src),'-o',str(exe)],capture_output=True,text=True)
            self.assertEqual(p.returncode,0,p.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True)
            self.assertEqual(run.returncode,0,run.stderr+run.stdout)
            raw=bytes.fromhex(run.stdout.strip())
            self.assertEqual(len(raw),37)
            self.assertEqual(raw[:5],b'\x7dBB\x01\x41')
            self.assertEqual((raw[5],raw[6]),(13,9))
            self.assertEqual(sum(raw)&0x7f,0x7f)
            def word(start):return sum(raw[start+i]<<(i*7) for i in range(5))
            self.assertEqual([word(i) for i in (11,16,21,26,31)],
                             [1048576,230400,0x97000,0xED000,0])
            self.assertEqual(raw[10],0)

if __name__=='__main__':unittest.main()
