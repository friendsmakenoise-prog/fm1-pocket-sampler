"""Beta 1.2.3 / FM812 Bass extension contract and source-extraction tests.

No device, USB, JieLi toolchain or firmware flashing required.
"""
from __future__ import annotations
import hashlib
import shutil
import subprocess
import tempfile
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'companion'))
sys.path.insert(0,str(ROOT/'scripts'))

import bboy_dx7_wire as v1
import bboy_beta123_bass_bank as b
import beta123_extract_bass as extract
import beta123_fm812_with_bass as fw


def legacy():
    keep=list(range(16))+list(range(32,48))+list(range(64,72))+[
        98,100,105,106,109,110,113,114,115,117]
    ids=[255]*128
    for i,original in enumerate(keep):ids[original]=i
    mapped=bytes(ids)
    packed=bytes([0])*6400
    h=bytearray(64)
    h[:4]=b'BK11'
    struct.pack_into('<6I',h,4,1,50,128,6400,v1.crc(mapped),v1.crc(packed))
    h[28:60]=hashlib.sha256(mapped+packed).digest()
    struct.pack_into('<I',h,60,v1.crc(h[:60]))
    image=bytes(h)+mapped+packed+b'\xff'*1600
    v1.inspect_bank(image)
    return image


def voice(i):
    sample=bytearray(b'\0'*155)
    sample[145:155]=f'BASS{i:06d}'.encode().ljust(10,b' ')
    b.inspect_vced(sample)
    return bytes(sample)


class BassBankTests(unittest.TestCase):
    def test_geometry_fit_without_new_sector(self):
        self.assertEqual((b.TAIL_OFFSET,b.BASS_START,b.BASS_END,b.SIZE),
                         (6592,6608,8158,8192))
        self.assertEqual(b.SIZE-b.BASS_END,34)
        self.assertEqual(b.VCED*b.BASS_COUNT,1550)

    def test_legacy_accepted_only_for_dx7(self):
        raw=legacy()
        self.assertEqual(b.inspect_bank(raw)['bass_voices'],0)
        with self.assertRaisesRegex(b.BassBankError,'missing BBS1'):
            b.inspect_bank(raw,require_bass=True)

    def test_bass_extension_retains_all_50_dx7_voices(self):
        before=legacy()
        filled=b.assemble_bass(before,[voice(i) for i in range(10)])
        self.assertEqual(len(filled),8192)
        self.assertEqual(before[:6592],filled[:6592])
        self.assertEqual(b.inspect_bank(filled,require_bass=True)['bass_voices'],10)
        self.assertEqual(filled[b.BASS_START:b.BASS_START+155],voice(0))
        self.assertEqual(filled[b.BASS_END:],b'\xff'*34)
        with self.assertRaises(v1.BankError):
            v1.inspect_bank(filled) # FM811 MUST reject new format

    def test_replace_one_bass_voice_without_damaging_others(self):
        initial=b.assemble_bass(legacy(),[voice(i) for i in range(10)])
        changed=b.replace_bass(initial,3,voice(9))
        self.assertEqual(changed[:6592],initial[:6592])
        for i in range(10):
            part=changed[b.BASS_START+i*155:b.BASS_START+(i+1)*155]
            self.assertEqual(part,voice(9) if i==3 else voice(i))
        self.assertEqual(b.inspect_bank(changed)['bass_voices'],10)

    def test_reject_tail_checksum_changes_and_invalid_vced(self):
        raw=bytearray(b.assemble_bass(legacy(),[voice(i) for i in range(10)]))
        raw[b.BASS_START+12]^=1
        with self.assertRaisesRegex(b.BassBankError,'CRC mismatch'):
            b.inspect_bank(raw)
        raw=bytearray(b.assemble_bass(legacy(),[voice(i) for i in range(10)]))
        raw[10]=123
        with self.assertRaises(b.BassBankError):
            b.inspect_bank(raw)
        invalid=bytearray(voice(0))
        invalid[11]=88
        with self.assertRaisesRegex(b.BassBankError,'operator'):
            b.inspect_vced(invalid)

    def test_exact_historical_bass_c_generator_with_operator_edit_helpers(self):
        """Run original 10-case Bass C with its real no-edit editor path."""
        path=ROOT/'hardware/ac791n/reference/FM793_verified_source.c'
        if not path.is_file():self.skipTest('historical pinned source fixture unavailable')
        src=path.read_text()
        with patch.object(extract,'PARENT_SHA',extract.sha(src.encode())):
            init,generator,names,apply,bass_apply=extract.source_parts(src)
        self.assertEqual(len(names),10)
        self.assertIn('bb691_apply_bass(patch,(uint32_t)bb65_preset);',generator)
        output=extract.compile_voices(init,generator,apply,bass_apply)
        self.assertEqual(len(output),1550)
        self.assertEqual(len(set(output[i*155:(i+1)*155]
                                 for i in range(10))),10)
        for i in range(10):
            b.inspect_vced(output[i*155:(i+1)*155])

    def test_real_c_bk11_validator_accepts_bbs1_and_legacy(self):
        """Compile actual modified BK11B C validator and validate both formats."""
        cc=shutil.which('clang') or shutil.which('gcc')
        if not cc:self.skipTest('host C compiler not installed')
        core=(ROOT/'hardware/ac791n/project/bk11b_bank.c').read_text()
        verified=fw.validator(core)
        c=('#include <stdint.h>\n#include <stdio.h>\n'
            +verified+'\n'
            'int main(void){uint8_t bankbytes[8192];bk11b_bank bank;'
            'if(fread(bankbytes,1u,8192u,stdin)!=8192u)return 2;'
            'return bk11b_bank_validate(bankbytes,8192u,&bank)==0?0:3;}\n')
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/'validator.c'
            exe=Path(d)/'validator'
            src.write_text(c)
            cmd=[cc,'-std=c11','-Os','-Wall','-Wextra','-Werror',
                 '-I'+str(ROOT/'hardware/ac791n/project'),
                 str(src),'-o',str(exe)]
            build=subprocess.run(cmd,capture_output=True,text=True)
            self.assertEqual(build.returncode,0,build.stderr)
            base=legacy()
            v2=b.assemble_bass(base,[voice(i) for i in range(10)])
            corrupt=bytearray(v2);corrupt[b.BASS_START]^=1
            for data,expected in ((base,0),(v2,0),(bytes(corrupt),3)):
                run=subprocess.run([str(exe)],input=data,capture_output=True)
                self.assertEqual(run.returncode,expected,run.stderr)

    def test_offline_bass_syx_patch_and_stale_base_guard(self):
        import bboy_dx7_patch_prep as syx
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            original=root/'starting.bin'
            original.write_bytes(legacy())
            seed=root/'bass_seed.bin'
            seed.write_bytes(b''.join(voice(i) for i in range(10)))
            rawvoices=[]
            for i in range(32):
                p=bytearray(128)
                p[118:128]=f'IMPORTED{i:02d}'.encode().ljust(10,b' ')
                rawvoices.append(bytes(p))
            block=b''.join(rawvoices)
            syx_file=root/'sounds.syx'
            syx_file.write_bytes(b'\xf0\x43\x00\x09\x20\x00'+block+
                                 bytes(((-sum(block))&127,0xf7)))
            syx.parse_syx(syx_file)
            first,_=b.prepare_patch(original,syx_file,2,3,seed,root/'prepared')
            self.assertEqual(b.verify_prepared(first,first.read_bytes()),b.sha(original.read_bytes()))
            first_image=b.read_bank(first,require_bass=True)
            self.assertEqual(first_image[:6592],original.read_bytes()[:6592])
            # A second edit STARTS FROM CURRENT v2 bank, retaining Bass slot 4.
            current=root/'current.bin'
            current.write_bytes(first_image)
            second,_=b.prepare_patch(current,syx_file,3,4,seed,root/'prepared')
            updated=b.read_bank(second,require_bass=True)
            self.assertEqual(updated[b.BASS_START+3*155:b.BASS_START+4*155],
                             first_image[b.BASS_START+3*155:b.BASS_START+4*155])
            self.assertEqual(updated[:6592],first_image[:6592])
            self.assertEqual(b.verify_prepared(second,updated),b.sha(first_image))
            with self.assertRaises(b.BassBankError):
                # A tampered local source must be rejected before any USB access.
                old=second.parent/'source_bank.bin'
                old.write_bytes(b'corrupt')
                b.verify_prepared(second,updated)

    def test_source_only_provenance_and_bass_architecture(self):
        self.assertEqual(fw.BASE_SOURCE,extract.PARENT_SHA)
        self.assertEqual(fw.DX7_BANK_SHA,'c874f8f1f38fe807d13ed117baaf29e3098732747cc14d05f6a06b8f15cb7d15')
        self.assertIn('b123_tail_check',(ROOT/'scripts/beta123_fm812_with_bass.py').read_text())
        script=(ROOT/'scripts/beta123_fm812_with_bass.py').read_text()
        self.assertIn("bk11k_boot_mount();",script)
        self.assertIn("bk11j_usb_service()",script)
        self.assertIn("NO BASS   ",script)
        self.assertIn('No new NOR allocation',script)
        self.assertNotIn("mido.open",script)
        self.assertNotIn("subprocess.run",script)


if __name__=='__main__':unittest.main()
