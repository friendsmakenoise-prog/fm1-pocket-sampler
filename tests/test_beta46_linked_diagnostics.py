#!/usr/bin/env python3
"""Simulate the relevant --gc-sections optimization (not a hardware build).

If the live voice-init call no longer references the old A-E bank, the original
PITCH TEST and four companion labels disappear from a linked image. This is the
precise regression behind the Beta 4.6 initial linked-marker STOP.
"""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

CC=shutil.which('clang') or shutil.which('gcc')
LABELS=['PITCH TEST','FM STACK  ','FEEDBACK  ','FIXED316  ','MULTI ALG5']


def make_source(keep_diagnostics=True):
    old='\n'.join(
        'static const unsigned char test_%d[155] = {[145] = '%i + ','.join(str(ord(c)) for c in label) + '};'
        for i,label in enumerate(LABELS)
    )
    dispatch=('factory_index < 8 ? factory[factory_index] : diagnostics[diag_index]'
              if keep_diagnostics else 'factory[factory_index]')
    return f'''#include <stdint.h>
{old}
static const unsigned char * const diagnostics[5] = {{test_0,test_1,test_2,test_3,test_4}};
static const unsigned char factory[8][155] = {{{{[145]=80}},{{[145]=79}},{{[145]=76}},{{[145]=83}},{{[145]=71}},{{[145]=68}},{{[145]=66}},{{[145]=67}}}};
static volatile unsigned char factory_index;
static volatile unsigned char diag_index;
static volatile unsigned char sink;
__attribute__((noinline)) void play(void) {{
  const unsigned char *voice = {dispatch};
  for (int i=0;i<155;i++) sink=voice[i];
}}
int main(int argc,char **argv) {{
  factory_index=(unsigned char)(argc-1);
  diag_index=(unsigned char)(argc>=10 ? 0 : argc%5);
  play();
  return 0;
}}
'''


@unittest.skipUnless(CC,'clang/gcc not available for linker retention smoke test')
class TestLinkedDiagnostics(unittest.TestCase):
    def compile_and_read(self, source, lto=False):
        with tempfile.TemporaryDirectory(prefix='beta46_link_') as folder:
            root=Path(folder);src=root/'test.c';exe=root/'test';src.write_text(source)
            cmd=[CC,'-std=c11','-Os','-ffunction-sections','-fdata-sections',
                 '-Wl,--gc-sections',str(src),'-o',str(exe)]
            if lto:cmd.insert(1,'-flto')
            subprocess.run(cmd,check=True,capture_output=True,text=True)
            return exe.read_bytes()

    def test_old_patches_were_garbage_collected_without_fallback(self):
        linked=self.compile_and_read(make_source(False))
        self.assertNotIn(b'PITCH TEST',linked)

    def test_all_five_survive_with_the_live_fallback(self):
        linked=self.compile_and_read(make_source(True))
        for label in LABELS:
            self.assertEqual(linked.count(label.encode()),1,label)

if __name__=='__main__':unittest.main()
