"""BK11C self-contained read-only storage audit tests (no hardware)."""
import importlib.util,hashlib,json,pathlib,tempfile,unittest
from unittest import mock
HERE=pathlib.Path(__file__).resolve().parent
ROOT=HERE.parents[1]
SRC=ROOT/'scripts/stagebk11c_storage_audit.py'
spec=importlib.util.spec_from_file_location('bk11c',SRC)
bk=importlib.util.module_from_spec(spec)
spec.loader.exec_module(bk)
class BK11C(unittest.TestCase):
    def test_map_contiguous_and_within_one_mib(self):
        self.assertEqual(bk.REGIONS[0][1],0)
        self.assertEqual(bk.REGIONS[-1][2],bk.MiB)
        for a,b in zip(bk.REGIONS,bk.REGIONS[1:]):self.assertEqual(a[2],b[1])
    def test_only_three_sectors_unallocated_tail(self):
        x=next((v for v in bk.REGIONS if v[0]=='SAMPLE_TAIL_UNPROVEN'))
        self.assertEqual((x[1],x[2]),(0xD9000,0xDC000))
        self.assertEqual((x[2]-x[1])//bk.SECTOR,3)
    def test_critical_regions_preserved(self):
        regions={name:(a,b) for name,a,b,_ in bk.REGIONS}
        for name,rng in [('PROJECT_SAVE',(0x97000,0x9B000)),('SAMPLE_A',(0xA0000,0xB3000)),
                         ('SAMPLE_B',(0xB3000,0xC6000)),('SAMPLE_C',(0xC6000,0xD9000))]:
            self.assertEqual(regions[name],rng)
    def test_rejects_firmware_sized_non_raw_dump(self):
        with self.assertRaisesRegex(bk.Stop,'exactly 1,048,576'):
            bk.region_scan(b'FWSC'*1000)
    def test_blank_dump_no_write_authorisation(self):
        x=bk.region_scan(b'\xff'*bk.MiB)
        self.assertTrue(all(r['sectors_observed_non_ff']==0 for r in x))
        self.assertTrue(all(r['write_permission_granted'] is False for r in x))
    def test_single_non_ff_byte_localised(self):
        b=bytearray(b'\xff'*bk.MiB)
        b[0xD9000]=0
        r={d['region']:d for d in bk.region_scan(bytes(b))}
        self.assertEqual(r['SAMPLE_TAIL_UNPROVEN']['sectors_observed_non_ff'],1)
        self.assertEqual(r['SAMPLE_C']['sectors_observed_non_ff'],0)
    def test_installed_script_excludes_live_io_and_device_tools(self):
        s=SRC.read_text()
        for word in ('import mido','open_input(','open_output(','m-flasher','subprocess.run(',
                     'fl_erase','fl_write','serial.Serial','requests.get('):
            self.assertNotIn(word,s)
    def fake_repo(self, root):
        src=b'#include "stagebk9_nor_abc_playback.c"\n#include "stagebi_provisioner_service.c"\n#include "stagebe_bbu_flash_adapter.c"\n'
        frag=b'#define BK9_BASE 0x000A0000u\n#define BK9_STRIDE (19u*4096u)\n#define BK9_N_SLOTS 3u\n'
        sample=b'#define BF_BASE 0xA0000u\n#define BF_SLOTS 3u\n#define BF_SLOT_BYTES (19u*BF_SECTOR)\n#define BF_END (BF_BASE+3u*BF_SLOT_BYTES)\n'
        proj=b'#define BBU_BASE 0x00097000u\n#define BBU_END (BBU_BASE+4u*BBU_SECTOR)\n'
        image=b'\xff'*8192
        src_sha=bk.sha(src);frag_sha=bk.sha(frag);image_sha=bk.sha(image)
        vals={
          'hardware/ac791n/build/stagebk9_factory_free/StageBK9_FM808_FACTORY_FREE_REVIEW_ONLY.c':src,
          bk.FRAGMENT:frag,bk.PROJECT:proj,bk.SAMPLES:sample,
          'hardware/ac791n/build/stagebk11_dx7_offline/BK11_Lean50_NOR_LAYOUT_FIXTURE_DO_NOT_FLASH.bin':image,
          bk.LINK:json.dumps({'source_sha256':src_sha,'linked_app_bytes':339784,'ram_remaining':4352}).encode(),
          bk.PACKAGE:json.dumps({'identity':'FM-1_808','candidate_sha256':bk.PINNED_FM808_SHA,
            'OEM_vm_descriptor_original_and_candidate':{'offset':0x93000,'length':0x56000},
            'cfg_address_original_and_candidate':'0x920dc','app_bin_length_original_and_candidate':581564}).encode(),
          bk.BK11:json.dumps({'result':'HOST-ONLY BK11 DX7 DATA / VCED DECODER PARITY PASS',
            'source_sha256':src_sha,'included_bk9_fragment_sha256':frag_sha,
            'flash_ownership':'UNPROVEN','mapped_voice_count':50,
            'proposed_two_sector_layout_only_bytes':8192,
            'native_decode_parity':{'result':'PASS'},'image_sha256':image_sha,
            'outputs':{'image':'BK11_Lean50_NOR_LAYOUT_FIXTURE_DO_NOT_FLASH.bin'}}).encode(),
        }
        for rel,data in vals.items():
            q=root/rel;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(data)
        return src_sha,frag_sha,image_sha
    def test_verifier_positive_fixture_and_disallows_new_nor_allocation(self):
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d)
            a,b,c=self.fake_repo(root)
            with mock.patch.object(bk,'PINNED_SOURCE_SHA',a),mock.patch.object(bk,'PINNED_FRAGMENT_SHA',b),mock.patch.object(bk,'PINNED_IMAGE_SHA',c):
                evidence=bk.source_evidence(root)
                report=bk.make_report(root,None)
                self.assertEqual(evidence['source_and_fragment_pins'],'PASS')
                self.assertFalse(report['nor_candidate_approved'])
                self.assertIn('no DX7 NOR address allocated',report['decision'])
    def test_verifier_fails_closed_on_changed_source(self):
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d)
            a,b,c=self.fake_repo(root)
            src=root/'hardware/ac791n/build/stagebk9_factory_free/StageBK9_FM808_FACTORY_FREE_REVIEW_ONLY.c'
            src.write_bytes(src.read_bytes()+b'\nchanged')
            with mock.patch.object(bk,'PINNED_SOURCE_SHA',a),mock.patch.object(bk,'PINNED_FRAGMENT_SHA',b),mock.patch.object(bk,'PINNED_IMAGE_SHA',c):
                with self.assertRaisesRegex(bk.Stop,'source fingerprint mismatch'):bk.source_evidence(root)
    def test_actual_local_bk11c_contract_if_available(self):
        required=[ROOT/bk.BK11,ROOT/bk.LINK,ROOT/bk.PACKAGE,
                  ROOT/'hardware/ac791n/build/stagebk9_factory_free/StageBK9_FM808_FACTORY_FREE_REVIEW_ONLY.c']
        if not all(p.is_file() for p in required):self.skipTest('local generated FM808+BK11 reports not present')
        report=bk.make_report(ROOT,None)
        self.assertFalse(report['nor_candidate_approved'])
        self.assertFalse(report['device_access'])
        self.assertEqual(report['evidence']['source_and_fragment_pins'],'PASS')
if __name__=='__main__':unittest.main()
