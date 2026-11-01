"""BK11F review-only first custom bank / caption / FM808 link integration."""
from __future__ import annotations
import hashlib
import importlib.util
import json
import pathlib
import unittest
from unittest import mock

HERE=pathlib.Path(__file__).resolve()
ROOT=next((p for p in HERE.parents if (p/'scripts/stagebk11f_custom_rom_link.py').is_file()),None)
if ROOT is None:raise RuntimeError('BK11F repository root not found')
import sys
sys.path.insert(0,str(ROOT/'scripts'))
import stagebk11f_custom_rom_link as f
import stagebk11d_rom_bridge_review as d
import stagebk11e_dx7_sysex_import as e

# Synthetic FM808 source skeleton that exercises the BK11D contract exactly.
SOURCE='''#include "stagebk9_nor_abc_playback.c"
#include "stagebe_bbu_flash_adapter.c"
#include "stagebi_provisioner_service.c"
#define BB54_COMPACT_COUNT 50u
static const uint8_t BB54_PACKED[BB54_COMPACT_COUNT][128] = {0};
_Static_assert(sizeof(BB54_PACKED)==6400u,"FM1 Lean50 VMEM bank length");
static const uint8_t *bb54_voice_data(void){
    b=BB54_PACKED[bb54_slot_for_index(idx)];
    for(op=0u;op<6u;op++){
        p=op*17u;u=op*21u;
    }
    for(i=0u;i<10u;i++)v[145u+i]=b[118u+i];
    /* Human-friendly 001..128 label, same preset throughout note lifetime. */
    bb54_label[i+4u]=(char)((b[118u+i]>=97u && b[118u+i]<=122u)?(b[118u+i]-32u):b[118u+i]);
    return 0;
}
void fm1_cstart(void){
    bk9_check_slots_before_audio();
    bb_audio_init();
}
'''

class BK11FTests(unittest.TestCase):
    def test_voice_names_change_to_custom_bank_vced(self):
        t=f.transform_firmware(SOURCE,d)
        self.assertNotIn(f.LABEL_STOCK,t)
        self.assertIn(f.LABEL_NEW,t)
        self.assertEqual(t.count(f.MARK),1)
        self.assertIn('bk11b_bank_decode(&bk11d_bank, (unsigned)idx+1u, v)',t)
        self.assertLess(t.index('bk9_check_slots_before_audio();'),
                        t.index('bk11d_prepare_before_audio();'))
        self.assertLess(t.index('bk11d_prepare_before_audio();'), t.index('bb_audio_init();'))
        self.assertIn('#include "'+f.HEADER+'"',t)
        self.assertIn('if(!bk11d_bank.valid ||',t)
    def test_original_fm808_sample_project_includes_retained(self):
        t=f.transform_firmware(SOURCE,d)
        for a in ('stagebk9_nor_abc_playback.c','stagebe_bbu_flash_adapter.c',
                  'stagebi_provisioner_service.c'):
            self.assertEqual(t.count(a),1)
    def test_missing_original_caption_anchor_hard_stops(self):
        with self.assertRaisesRegex(f.Stop,'old firmware label anchor'):
            f.transform_firmware(SOURCE.replace(f.LABEL_STOCK,'no caption here'),d)
    def test_second_source_patch_refused(self):
        patch=f.transform_firmware(SOURCE,d)
        with self.assertRaises(d.Stop):f.transform_firmware(patch,d)
    def test_custom_byte_layout_and_native_parity(self):
        v0=[]
        for i in range(50):
            v=bytearray(128);v[118:128]=f'VOICE {i:03d}'.encode().ljust(10,b' ')
            v0.append(bytes(v))
        ids=bytes(list(range(50))+[255]*78)
        base=e.image_for(ids,b''.join(v0))
        chosen=list(v0)
        for i in range(32):
            v=bytearray(v0[i]);v[118:128]=f'NEW   {i:03d}'.encode().ljust(10,b' ')
            chosen[i]=bytes(v)
        img=e.image_for(ids,b''.join(chosen))
        vced=b''.join(e.decode(v) for v in chosen)
        report={
            'stage':'BK11E','mode':'CUSTOM DX7 SYX OFFLINE IMPORT',
            'result':'PASS: YAMAHA DX7 SYSEX IMPORT AND NATIVE PARITY — OFFLINE ONLY',
            'newly_imported_voices_strictly_validated':True,
            'firmware_modified':False,'firmware_flash_permitted':False,
            'nor_address_allocated':False,'device_access':False,
            'physical_nor_ownership_established':False,
            'bytes':8192,'imported_voice_slots':32,
            'unchanged_stock_slots':18,'different_from_original_voice_slots':32,
            'image_sha256':f.sha(img),'baseline_bk11_sha256':f.sha(base),
            'id_map_sha256':f.sha(ids),'bank_sha256':f.sha(b''.join(chosen)),
            'changed_preset_ids':list(range(1,33)),
            'inputs':[{'sha256':'c14dd377752e3da5215dfaf3518101da107d79ad06baa640bdf422b56ddd853f'}],
            'native_c_vced_sha256':f.sha(vced)
        }
        with mock.patch.object(f,'FIRST_CUSTOM_PIN',f.sha(img)), \
             mock.patch.object(f,'BASE_PIN',f.sha(base)), \
             mock.patch.object(e,'PIN_BASE',f.sha(base)), \
             mock.patch.object(e,'native_compare',return_value=f.sha(vced)):
            _,packed,h=f.validate_custom(ROOT,report,img,base,e)
            self.assertEqual(packed[-18*128:],base[192+32*128:6592])
            self.assertEqual(h,f.sha(vced))
            self.assertIn('static const uint8_t bk11d_image[8192]',f.image_header(img,e))
            wrong=bytearray(img);wrong[200]^=1
            with self.assertRaises(e.Stop):f.image_header(bytes(wrong),e)
            changed=dict(report);changed['mode']='DEMO / NO CUSTOM VOICES'
            with self.assertRaisesRegex(f.Stop,'demo'):
                f.validate_custom(ROOT,changed,img,base,e)
    def test_test_image_does_not_assign_nor_physical_address(self):
        raw=pathlib.Path(f.__file__).read_text()
        for token in ('mido.open_input(', 'mido.open_output(', 'M-UPGRADE', 'upload_firmware(',
                      'fl_erase(', 'fl_program('):
            self.assertNotIn(token,raw)
        self.assertIn("'firmware_packaged':False",raw)
        self.assertIn("'nor_write_enabled':False",raw)
        self.assertIn("p.add_argument('--link',action='store_true'",raw)
    def test_real_import_bank_if_available(self):
        p=ROOT/f.E_OUT/('BK11E_DX7_'+f.FIRST_CUSTOM_PIN[:12]+'_Review_Report.json')
        b=ROOT/f.E_OUT/('BK11E_DX7_'+f.FIRST_CUSTOM_PIN[:12]+'_OFFLINE_DO_NOT_FLASH.bin')
        base=ROOT/d.IMG_REL
        if not(p.exists() and b.exists() and base.exists()):
            self.skipTest('Mac BK11E custom image and report not available here')
        r=json.loads(p.read_text())
        i=b.read_bytes()
        _ids,packed,digest=f.validate_custom(ROOT,r,i,base.read_bytes(),e)
        self.assertEqual(digest,r['native_c_vced_sha256'])
        self.assertEqual(len(packed),6400)
        self.assertEqual(f.sha(i),f.FIRST_CUSTOM_PIN)
    def test_real_fm808_source_transform_if_available(self):
        p=ROOT/d.SRC_REL
        if not p.exists():self.skipTest('FM808 generated Mac source not available here')
        raw,_=d.check_sources(ROOT)
        new=f.transform_firmware(raw,d)
        self.assertEqual(new.count(f.MARK),1)
        self.assertEqual(new.count(f.LABEL_NEW),1)

if __name__=='__main__':unittest.main()
