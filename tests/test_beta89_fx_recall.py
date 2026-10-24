"""Source-level and native-C regression gates for FM-1_782 FX snapshots."""
from __future__ import annotations
import ast,hashlib,importlib.util,subprocess,tempfile,unittest,shutil,struct,zlib,zipfile,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
TOOLS=ROOT/'hardware/ac791n/tools'
SCRIPTS=ROOT/'scripts'
sys.path.insert(0,str(TOOLS));sys.path.insert(0,str(SCRIPTS))
import beta89_fx_recall_controls as ctrl
import importlib
inspector=importlib.import_module('inspect-beta89-project-fx')
BASE=(ROOT/'tests/fixtures/beta89_fm781_stage_d.cfrag').read_text()
TARGET=(ROOT/'tests/fixtures/beta89_fm782_stage_d_expected.cfrag').read_text()

def fixture(mix:bytes):
    tags=[(i,bytes((i,))) for i in range(1,9)]
    tags[4]=(5,mix)
    data=b''.join(struct.pack('<HH',tag,len(blob))+blob for tag,blob in tags)
    out=bytearray(56+len(data));out[:4]=b'BBP1'
    struct.pack_into('<HHIII',out,4,1,56,len(out),1,0)
    struct.pack_into('<H',out,52,8)
    out[56:]=data
    struct.pack_into('<I',out,16,zlib.crc32(out)&0xffffffff)
    return bytes(out)

class FXSnapshotTests(unittest.TestCase):
    def test_source_lineage_exact_and_reversible(self):
        self.assertEqual(ctrl.sha(BASE),ctrl.PARENT_SHA)
        self.assertEqual(ctrl.sha(TARGET),ctrl.TARGET_SHA)
        self.assertEqual(ctrl.patch(BASE),TARGET)
        self.assertEqual(ctrl.shadow(TARGET),BASE)
        self.assertEqual(len(ctrl.EDITS),6)
    def test_fail_closed_on_unknown_source(self):
        with self.assertRaisesRegex(ValueError,'wrong generated'):
            ctrl.patch(BASE.replace('BB71D_MIX_LEN','BB71D_MIXLENGTH',1))
        with self.assertRaisesRegex(ValueError,'unknown new'):
            ctrl.shadow(TARGET+' // altered')
    def test_existing_sequencer_usb_section_count_not_changed(self):
        for marker in ('bb71_section sections[8]','bb71_encode(bb71_record,BB721_WIRE_CAP',
                       'bb71_decode(bb71_record,bb71_record_size,bb71_bank,sections,8u',
                       'bb71_restore_snapshot(uint32_t notes)'):
            self.assertIn(marker,TARGET)
        self.assertIn('BB71D_MIX_LEGACY_LEN==36u && BB71D_MIX_LEN==78u',TARGET)
        self.assertIn('bb89d_valid_fx(sections[4].bytes,sections[4].length)',TARGET)
        self.assertIn('bb71d_unpack_mix(sections[4].bytes,sections[4].length)',TARGET)
        restore=TARGET.split('static void bb71_restore_snapshot(',1)[1]
        self.assertLess(restore.index('bb89d_valid_fx('),restore.index('bb71d_unpack_mix('))
        # The code neither calls flash write primitives nor adds a NOR API.
        for forbidden in ('fl_write(', 'fl_erase(', 'ota_prog(', 'flash_write(', 'flash_erase('):
            self.assertNotIn(forbidden,TARGET)
    def test_mac_builder_hooks_precompile_source_regeneration_and_fails_closed(self):
        builder=(TOOLS/'build_beta89_fx_recall.py').read_text()
        self.assertIn('musical.regen = make_fx_regen(original_regen, include, called)',builder)
        self.assertIn('parent.main()',builder)
        self.assertIn('ctrl.patch(original)',builder)
        self.assertIn('app.count(ctrl.MARKER.encode()) != 1',builder)
        self.assertIn("raise RuntimeError('STOP: FX snapshot marker absent/duplicated IN LINKED APP",builder)
        self.assertIn('for path in (OUT, REPORT, PREFLIGHT, BUNDLE):\n            path.unlink(missing_ok=True)',builder)
        self.assertIn('musical.regen = original_regen',builder)
        self.assertIn('parent.TARGET = original_target',builder)
        self.assertNotIn("SEED['build_app']=fx_build",builder)
        self.assertNotIn('flash_erase(',builder)
    def test_materialisation_hook_edits_actual_include_and_rejects_repeat(self):
        # Load only pure wrapper function via AST; Mac-only firmware imports unavailable in offline tests.
        code=(TOOLS/'build_beta89_fx_recall.py').read_text()
        tree=ast.parse(code)
        func=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='make_fx_regen')
        module=ast.Module(body=[func],type_ignores=[])
        ns={'ctrl':ctrl,'hashlib':hashlib,'Path':Path}
        exec(compile(module,'hook','exec'),ns)
        make_regen=ns['make_fx_regen']
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'bb71_stage_d.c';called=[0]
            def legacy_regen():
                path.write_text(BASE)
                return {'bboy_beta43.c':'old sha'}
            regen=make_regen(legacy_regen,path,called)
            hashes=regen()
            self.assertEqual(called,[1]);self.assertEqual(path.read_text(),TARGET)
            self.assertEqual(hashes['bb71_stage_d.c'],hashlib.sha256(TARGET.encode()).hexdigest())
            with self.assertRaisesRegex(RuntimeError,'unexpected number'):
                regen()
    def test_materialisation_hook_rejects_wrong_inherited_source(self):
        code=(TOOLS/'build_beta89_fx_recall.py').read_text()
        func=next(n for n in ast.parse(code).body if isinstance(n,ast.FunctionDef) and n.name=='make_fx_regen')
        ns={'ctrl':ctrl,'hashlib':hashlib,'Path':Path}
        exec(compile(ast.Module(body=[func],type_ignores=[]),'hook','exec'),ns)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'bb71_stage_d.c'
            def bad_regen():
                path.write_text(BASE+'\n// not approved')
                return {}
            with self.assertRaisesRegex(ValueError,'wrong generated'):
                ns['make_fx_regen'](bad_regen,path,[0])()
    def test_linked_validator_rejects_version_only_image(self):
        from types import SimpleNamespace
        code=(TOOLS/'build_beta89_fx_recall.py').read_text()
        func=next(n for n in ast.parse(code).body if isinstance(n,ast.FunctionDef) and n.name=='validate_linked')
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'bboy_beta43.c').write_text('parent DSP')
            (root/'bb71_stage_d.c').write_text(TARGET)
            data=SimpleNamespace(**dict(TARGET='FM-1_782',MARKER='BB89 FULL FX PROJECT RECALL 782',
                                        DSP_MAIN_SHA=hashlib.sha256(b'parent DSP').hexdigest(),TARGET_SHA=ctrl.TARGET_SHA,sha=ctrl.sha))
            base=b'FM-1_782'*2 + b'BBOY RAM MUSICAL STATE 71 STAGE D' + b'BBOY COMPLETE MUSICAL ARP 721' + b'BB882 FIVE SECOND TAIL FADE 781' + b'BB881 WET OUTPUT DECLICK 780' + b'BB87 DUAL COMP 773'
            app=[base]
            ns={'GEN':root,'TARGET':data.TARGET,'ctrl':data,'inspect':lambda image,target:(None,None,None,None,app[0]),'RuntimeError':RuntimeError}
            exec(compile(ast.Module(body=[func],type_ignores=[]),'validator','exec'),ns)
            fn=ns['validate_linked']
            with self.assertRaisesRegex(RuntimeError,'version-only build'):
                fn(root/'bb71_stage_d.c',b'fake fwsc')
            app[0]+=data.MARKER.encode()
            self.assertEqual(fn(root/'bb71_stage_d.c',b'fake fwsc'),len(app[0]))
            app[0]+=data.MARKER.encode()
            with self.assertRaisesRegex(RuntimeError,'absent/duplicated'):
                fn(root/'bb71_stage_d.c',b'fake fwsc')
    def test_legacy_project_identified(self):
        rec=fixture(bytes(36))
        d=inspector.inspect_bbp1(rec)
        self.assertEqual(d['format'],'legacy')
        self.assertFalse(d['fx_saved'])
    def test_fully_populated_fx_project_identified(self):
        values=bytearray(78)
        values[36:42]=bytes((256-21,5,0,20,35,0))
        values[42:66]=bytes((12,22,33,44,55,66))*4
        values[66:74]=bytes((2,78,62,82,6,10,120,1))
        values[74:78]=bytes((0,15,256-11,4))
        rec=fixture(bytes(values))
        data=inspector.inspect_bbp1(rec)
        self.assertEqual(data['mixer_fx_bytes'],78)
        self.assertEqual(data['fx']['feedback'],78)
        self.assertEqual(data['fx']['filter'][0],-21)
        self.assertEqual(data['fx']['lfo_filter_routing'],[[0,15],[-11,4]])
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'song.bboyproj'
            with zipfile.ZipFile(p,'w') as z:z.writestr('song.bbp1',rec)
            self.assertEqual(inspector.inspect_project(p),data)
    def test_fx_values_crc_and_lengths_refuse_bad_data(self):
        good=bytearray(78);good[72]=120
        bad=bytearray(good);bad[67]=99 # feedback must <= 78
        with self.assertRaisesRegex(ValueError,'malformed FX'):
            inspector.inspect_bbp1(fixture(bytes(bad)))
        badcrc=bytearray(fixture(bytes(good)));badcrc[-1]^=0x01
        with self.assertRaisesRegex(ValueError,'CRC mismatch'):
            inspector.inspect_bbp1(bytes(badcrc))
        with self.assertRaisesRegex(ValueError,'unrecognised mixer'):
            inspector.inspect_bbp1(fixture(bytes(40)))
    def test_native_C_validation(self):
        cc=shutil.which('clang') or shutil.which('gcc') or shutil.which('cc')
        if cc is None:self.skipTest('native C compiler unavailable')
        source=TARGET.split('static int bb89d_valid_fx(',1)[1].split('static void bb71d_unpack_mix(',1)[0]
        fx='static int bb89d_valid_fx('+source
        test=r'''
#include <stdio.h>
#include <stdint.h>
#include <stddef.h>
#define BB71D_MIX_LEGACY_LEN 36u
#define BB71D_MIX_LEN 78u
'''+fx+r'''
int main(void){
    uint8_t a[78]={0};
    a[36+36]=120; /* duck release */
    printf("%d ",bb89d_valid_fx(a,36));
    printf("%d ",bb89d_valid_fx(a,78));
    a[36+31]=79;printf("%d ",bb89d_valid_fx(a,78));
    a[36+31]=78;a[36+34]=16;printf("%d ",bb89d_valid_fx(a,78));
    a[36+34]=0;printf("%d ",bb89d_valid_fx(a,77));
    a[36+30]=6;printf("%d\n",bb89d_valid_fx(a,78));
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'c.c';p.write_text(test)
            exe=Path(tmp)/'c'
            result=subprocess.run([cc,'-std=c11','-Wall','-Wextra','-Werror',str(p),'-o',str(exe)],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            output=subprocess.run([str(exe)],check=True,capture_output=True,text=True)
            self.assertEqual(output.stdout.strip(),'1 1 0 0 0 0')
if __name__=='__main__': unittest.main()
