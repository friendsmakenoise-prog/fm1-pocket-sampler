"""Beta 8.8.2 source/host DSP regression. No JieLi or hardware writes."""
from __future__ import annotations
import hashlib,subprocess,tempfile,unittest,sys,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
TOOLS=ROOT/'hardware/ac791n/tools';sys.path.insert(0,str(TOOLS))
import beta882_tail_tune_controls as ctrl
FRAGMENT=ROOT/'tests/fixtures/beta882_fx1_parent.cfrag'
FRAGMENT_SHA='663ededffda277acaca619e6f52531356f60d64731e36a3a359d540d556697b6'

def updated_fragment():
    s=FRAGMENT.read_text()
    for old,new,label in ctrl.EDITS:
        if label in ('marker','feedback knob cap'):continue
        assert s.count(old)==1,(label,s.count(old))
        s=s.replace(old,new,1)
    return s

PREFIX=r'''#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define BB77_RING 2560u
#define BB77_DECIM 8u
static uint8_t bb77_ring[BB77_RING];
static uint16_t bb430_bpm=120u,bb77_bpm_cache=120u,bb77_frames=8u,bb77_pos=32u;
static uint8_t bb77_mode_cache=2u,bb74_delay_mode=2u,bb74_feedback=88u,bb74_delay[6]={100u};
static uint8_t bb77_phase,bb77_clamped;
static int32_t bb77_frame_send,bb77_sum,bb77_wet_hold,bb881_wet_out,bb881_wet_step;
static uint32_t bb77_active,bb77_tail;
'''
MAIN=r'''
int main(void){
    uint32_t i; int64_t wet[6]={0};
    bb77_delay_prepare(120u); // cached mode/tempo; 781 must still cap restored FB
    printf("FEEDBACK %u\n",(unsigned)bb74_feedback);
    bb77_delay_tap_bus(0u,12000);
    printf("TAIL %u\n",(unsigned)bb77_tail);
    bb77_frame_send=0;bb77_sum=0;bb77_wet_hold=0;
    bb77_active=1u;bb77_tail=2048u;bb77_pos=32u;bb77_phase=0u;
    bb77_frames=2000u;bb74_feedback=0u;
    memset(bb77_ring,0,sizeof(bb77_ring));
    for(i=0u;i<BB77_RING;i++)bb77_ring[i]=(uint8_t)(bb77_ulaw_encode(12000)^0xFFu);
    for(i=0u;i<2048u;i++){
        int64_t out=bb77_delay_mix(3000);
        if(i==0u)wet[0]=out;
        if(i==512u)wet[1]=out;
        if(i==1024u)wet[2]=out;
        if(i==1536u)wet[3]=out;
        if(i==2046u)wet[4]=out;
        if(i==2047u)wet[5]=out;
    }
    printf("WET %lld %lld %lld %lld %lld %lld\n",
        (long long)wet[0],(long long)wet[1],(long long)wet[2],
        (long long)wet[3],(long long)wet[4],(long long)wet[5]);
    printf("FINAL %u %u\n",(unsigned)bb77_active,(unsigned)bb77_tail);
    for(i=0u;i<BB77_RING;i++)printf(" %u",(unsigned)bb77_ring[i]);
    putchar('\n');
    return 0;
}
'''

def run_native(frag):
    cc=shutil.which('clang') or shutil.which('cc')
    if not cc:raise unittest.SkipTest('No host C compiler found')
    with tempfile.TemporaryDirectory(prefix='beta882_native_') as tmp:
        src=Path(tmp)/'fx1.c';out=Path(tmp)/'fx1'
        src.write_text(PREFIX+frag+MAIN)
        p=subprocess.run([cc,'-std=c11','-O2','-Wall','-Wextra',str(src),'-o',str(out)],capture_output=True,text=True)
        if p.returncode:raise AssertionError(p.stderr)
        r=subprocess.run([str(out)],capture_output=True,text=True,timeout=8,check=True)
    lines=r.stdout.splitlines()
    final=list(map(int,lines[3].split()[1:]))
    return dict(feedback=int(lines[0].split()[1]), tail=int(lines[1].split()[1]),
                wet=list(map(int,lines[2].split()[1:])),
                final=final[:2], ring=list(map(int,lines[4].split())))

class Beta882Tests(unittest.TestCase):
    def test_pinned_fixture(self):
        self.assertEqual(hashlib.sha256(FRAGMENT.read_bytes()).hexdigest(),FRAGMENT_SHA)
        self.assertIn('bb77_tail=352800u;',FRAGMENT.read_text())
        self.assertIn('bb881_wet_out',FRAGMENT.read_text())

    def test_unique_reversible_edits(self):
        self.assertEqual(len(ctrl.EDITS),6)
        frag=FRAGMENT.read_text()
        revised=updated_fragment()
        for a,b,label in ctrl.EDITS:
            if label in ('marker','feedback knob cap'):continue
            self.assertEqual(frag.count(a),1,label)
            self.assertEqual(revised.count(b),1,label)
        for a,b,label in reversed(ctrl.EDITS):
            if label in ('marker','feedback knob cap'):continue
            revised=revised.replace(b,a,1)
        self.assertEqual(revised,frag)

    def test_native_feedback_cap_and_timer(self):
        original=run_native(FRAGMENT.read_text())
        new=run_native(updated_fragment())
        self.assertEqual(original['feedback'],88)
        self.assertEqual(new['feedback'],78)
        self.assertEqual(original['tail'],352800)
        self.assertEqual(new['tail'],220500)
        self.assertEqual(original['final'][:2],[0,0])
        self.assertEqual(new['final'][:2],[0,0])

    def test_native_end_fade_retains_dry_and_cleans_click(self):
        old=run_native(FRAGMENT.read_text())['wet']
        new=run_native(updated_fragment())['wet']
        self.assertGreater(old[-1],100000) # old has a hard discontinuity after this
        self.assertGreater(new[0],3000)
        self.assertLess(new[0],old[0]*0.13)
        self.assertGreater(new[0],new[1])
        self.assertGreater(new[1],new[2])
        self.assertGreater(new[2],new[3])
        self.assertGreater(new[3],new[4])
        self.assertLess(new[-1],old[-1]*0.003)
        # No send, no wet after expiry: no dry fade.
        self.assertGreaterEqual(new[-1],3000)

    def test_audio_feedback_ring_is_unchanged(self):
        # The new fade never feeds back into ring storage. Compare all
        # 2560 actual encoded audio bytes, not just the source spelling.
        before=run_native(FRAGMENT.read_text())
        after=run_native(updated_fragment())
        self.assertEqual(len(after['ring']),2560)
        self.assertEqual(after['ring'],before['ring'])
        orig=FRAGMENT.read_text();patched=updated_fragment()
        token='input+=(int32_t)(((int64_t)bb77_wet_hold*(int64_t)bb74_feedback)/100LL);'
        self.assertIn(token,orig)
        self.assertIn(token,patched)
        self.assertIn('bb77_ring[bb77_pos]=(uint8_t)(bb77_ulaw_encode(write_sample)^0xFFu);',patched)
        self.assertEqual(patched.count('BB77_RING'),orig.count('BB77_RING'))

    def test_preserved_sample_delay_references(self):
        for token in ('bb881_wet_step=(next-bb77_wet_hold)>>3u;',
                      'bb881_wet_out+=bb881_wet_step;',
                      'sum=dry+wet;','if(!bb77_frame_send && bb77_tail<16384u)'):
            self.assertIn(token,updated_fragment())
        self.assertEqual(220500/44100,5.0)
        self.assertTrue(0.37<(16384/44100)<0.38)

    def test_full_source_chain_on_owner_mac(self):
        baseline=ROOT/'hardware/ac791n/baselines/bboy_fm773_source.c'
        if not baseline.is_file():self.skipTest('Full pinned 773 baseline is on owner Mac')
        s780,s781=ctrl.validate_lineage(ROOT)
        self.assertEqual(ctrl.sha(s780),ctrl.PARENT_SHA)
        self.assertEqual(ctrl.sha(s781),ctrl.TARGET_SHA)
        self.assertEqual(ctrl.shadow(s781),s780)
        self.assertNotIn('bb78_output_mix(',s781)
        self.assertIn('#define BB77_RING 2560u',s781)
        self.assertIn('BB881 WET OUTPUT DECLICK 780',s781)
        self.assertIn('BB882 FIVE SECOND TAIL FADE 781',s781)

    def test_refuses_unknown_parent_or_output(self):
        with self.assertRaisesRegex(ValueError,'expected exact FM-1_780'):
            ctrl.patch('tampered')
        with self.assertRaisesRegex(ValueError,'unverified 781'):
            ctrl.shadow('tampered')

if __name__=='__main__':unittest.main()
