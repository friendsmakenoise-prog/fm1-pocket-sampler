"""Host-only equivalence test for actual pinned FM835 and B222 render functions."""
import os, re, shutil, subprocess, sys, tempfile, unittest, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
import beta222_sampler_pair_transform as t
ZIP='Beta217_FM835_AUDIO_PRIORITY_Native_REVIEW_ONLY_DO_NOT_FLASH.zip'
ZIP_SHA='41e647859d6526d6f89e74a56f3f6985c4f192b4b7262fd8820b9fe8f915e5d4'
SOURCE='B217_FM835_AUDIO_PRIORITY_REVIEW_ONLY_DO_NOT_FLASH.c'
def extract(s,name):
    m=re.search(r'^static [^\n]*\b'+name+r'\([^\n]*\)\n\{',s,re.M)
    if not m:raise AssertionError(name)
    end=s.index('\n}',m.end())+2
    return s[m.start():end]
def harness(old,new):
    table=old[old.index('static const int16_t BB420_ULAW_DECODE[256] = {'):old.index('\n};',old.index('static const int16_t BB420_ULAW_DECODE[256] = {'))+3]
    voice=old[old.rindex('typedef struct {',0,old.index('} bb_chop_voice_t;')):old.index('} bb_chop_voice_t;')+len('} bb_chop_voice_t;')]
    pair=new[new.index('typedef struct {\n    uint32_t key;\n    int16_t s0,s1;'):new.index('static int32_t bb_chop_render_voice')]
    common='''#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <assert.h>
#define BB_CHOP_BREAK_FRAMES 76800u
#define BB_CHOP_EDGE_SOURCE_FRAMES 16u
#define BB_CHOP_MIX_SHIFT 9
#define BB_CHOP_CROSSFADE 64u
#define BB410_TRACKS 3u
#define BB203_REV 1u
#define BB203_GATE 2u
#define BB207_LOOP 4u
#define BK9_N_SLOTS 3u
#define BK9_SIZE 76800u
#define BK9_BASE 0u
#define BK9_STRIDE 76800u
#define BK9_HEADER 0u
static uint8_t audio[3*76800];
static volatile uint8_t bk9_slot_ready[3]={1,1,1};
static unsigned long long reads;
static uintptr_t fake_xip(uint32_t off){assert(off<sizeof(audio));reads++;return (uintptr_t)(audio+off);}
#define FM1_XIP(off) fake_xip(off)
static int32_t bb53_gain_i32(int32_t x,uint32_t t){return (int32_t)(((int64_t)x*(83u+t))/100);}
static int64_t bb76_insert_bus(uint32_t t,int64_t x){(void)t;return x;}
'''
    functions=table+'\n'+voice+'\n'+pair+'\n'+ '\n'.join(extract(old,n) for n in ('bbah_phrase_code','bb420_sample_at','bb_chop_voice_clear'))+'\n'
    for tag,s in [('old',old),('new',new)]:
        for n,typ in [('bb_chop_current','bb_chop_voice_t'),('bb_chop_tail','bb_chop_voice_t'),('bb_chop_tail_fade','uint32_t')]:
            functions+=f'static {typ} {tag}_{n}[3];\n'
        for n in ('bb_chop_render_voice','bb_chop_mix_one'):
            body=extract(s,n)
            for field in ('bb_chop_render_voice','bb_chop_mix_one','bb_chop_current','bb_chop_tail_fade','bb_chop_tail'):
                body=re.sub(r'\b'+field+r'\b',tag+'_'+field,body)
            functions+=body+'\n'
    main='''
static uint32_t rng=0xa1991u;
static uint32_t next(void){rng=rng*1664525u+1013904223u;return rng;}
static void reset_pairs(bb222_pair_t p[3][2]){for(unsigned t=0;t<3;t++)for(unsigned v=0;v<2;v++)p[t][v].key=0xffffffffu;}
static bb_chop_voice_t make(uint32_t start,uint32_t end,uint32_t step,uint32_t mode,uint32_t gain){bb_chop_voice_t v={0};v.phase_q16=(uint64_t)start<<16;v.end_q16=(uint64_t)end<<16;v.start_frame=start;v.step_q16=step;v.gain_q15=gain;v.mode=mode;v.active=1;return v;}
static void same(bb_chop_voice_t a,bb_chop_voice_t b){assert(a.phase_q16==b.phase_q16 && a.end_q16==b.end_q16 && a.step_q16==b.step_q16 && a.gain_q15==b.gain_q15 && a.age==b.age && a.start_frame==b.start_frame && a.active==b.active && a.mode==b.mode && a.key==b.key && a.owner==b.owner);}
int main(int argc,char **argv){
 for(unsigned i=0;i<sizeof(audio);i++)audio[i]=(uint8_t)(next()>>24);
 if(argc==2){FILE*f=fopen(argv[1],"rb");assert(f);assert(fread(audio,1,sizeof(audio),f)==sizeof(audio));assert(fgetc(f)==EOF);fclose(f);}
 unsigned long long comparisons=0,old_reads=0,new_reads=0;
 bb222_pair_t pairs[3][2];
 for(unsigned run=0;run<3000;run++){
   unsigned t=run%3,mode=run%8,start=next()%76790u,end=start+2u+next()%((76800u-start)-1u);
   uint32_t step=1u+next()%250000u,gain=next()%65536u;
   bb_chop_voice_t a=make(start,end,step,mode,gain),b=a;
   bk9_slot_ready[t]=(run%13!=0);
   reset_pairs(pairs);
   for(unsigned i=0;i<512;i++){
     if(i%256==0)reset_pairs(pairs);
     if(i==91 || i==201){a=make(start,end,step,mode^1u,gain);b=a;}
     if(i==111)bk9_slot_ready[t]=0;
     if(i==121)bk9_slot_ready[t]=1;
     int32_t g=i%3==0?32767:(int32_t)((i%65)*512u);
     int32_t x=old_bb_chop_render_voice(t,&a,g),y=new_bb_chop_render_voice(t,&b,g,&pairs[t][0]);
     assert(x==y);same(a,b);comparisons++;
   }
   bk9_slot_ready[t]=1;
 }
 // Actual mixer functions, two voice entries per track, retriggers and tail expiry.
 for(unsigned run=0;run<128;run++){
  for(unsigned t=0;t<3;t++){
   old_bb_chop_current[t]=make(t*4800u, t*4800u+4800u,9533u+(run%4)*7000u,(run+t)%8,32767u);
   new_bb_chop_current[t]=old_bb_chop_current[t];
   bb_chop_voice_clear(&old_bb_chop_tail[t]);new_bb_chop_tail[t]=old_bb_chop_tail[t];old_bb_chop_tail_fade[t]=new_bb_chop_tail_fade[t]=0;
  }
  reset_pairs(pairs);
  for(unsigned i=0;i<1024;i++){
   if(i%256==0)reset_pairs(pairs);
   if(i%127==0){unsigned t=(i/127)%3;old_bb_chop_tail[t]=old_bb_chop_current[t];new_bb_chop_tail[t]=new_bb_chop_current[t];old_bb_chop_tail_fade[t]=new_bb_chop_tail_fade[t]=64;old_bb_chop_current[t]=make(4800u,9600u,9533u,(run+t)%8,32767u);new_bb_chop_current[t]=old_bb_chop_current[t];}
   int32_t x=old_bb_chop_mix_one(123),y=new_bb_chop_mix_one(123,pairs);assert(x==y);
   for(unsigned t=0;t<3;t++){same(old_bb_chop_current[t],new_bb_chop_current[t]);same(old_bb_chop_tail[t],new_bb_chop_tail[t]);assert(old_bb_chop_tail_fade[t]==new_bb_chop_tail_fade[t]);}
   comparisons++;
  }
 }
 // Exactly one 256-frame half at the owner's -14-semitone playback step.
 bb_chop_voice_t a=make(9600,14400,9533,0,32767),b=a;
 reset_pairs(pairs);
 for(unsigned i=0;i<256;i++){reads=0;int32_t x=old_bb_chop_render_voice(0,&a,32767);old_reads+=reads;reads=0;int32_t y=new_bb_chop_render_voice(0,&b,32767,&pairs[0][0]);new_reads+=reads;assert(x==y);same(a,b);comparisons++;}
 assert(old_reads==512 && new_reads==76);
 printf("%llu output/state comparisons; -14 semitone half XIP reads %llu -> %llu\\n",comparisons,old_reads,new_reads);
 return 0;
}
'''
    return common+functions+main
class SamplerPair(unittest.TestCase):
    def test_wrong_parent(self):
        with self.assertRaises(RuntimeError):t.refine('wrong')
    def test_no_persistent_cache(self):
        self.assertIn('bb222_pair_t pairs[BB410_TRACKS][2];',t.CHANGES[-1][1])
        self.assertIn('0xffffffffu',t.CHANGES[-1][1])
    def test_actual_source(self):
        paths=[Path(os.environ['B222_PARENT_ZIP'])] if 'B222_PARENT_ZIP' in os.environ else list((ROOT/'hardware/ac791n/build/beta217_fm835_audio_priority_review').glob('source-*/'+ZIP))+[Path.home()/'Downloads'/ZIP]
        paths=[p for p in paths if p.is_file() and t.sha(p.read_bytes())==ZIP_SHA]
        if not paths:self.skipTest('exact owner ZIP absent')
        with zipfile.ZipFile(paths[0]) as z:old=z.read(SOURCE).decode()
        new=t.refine(old)
        self.assertEqual(t.sha(new.encode()),t.CANDIDATE_SHA)
        self.assertEqual(old.count('bb_audio_service();'),new.count('bb_audio_service();'))
        for name in ('bb_audio_service','bb_chop_trigger','bb430_seq_trigger_sampler','bb_sample_mix_one','bb40_preview_mix_one'):
            self.assertEqual(extract(old,name),extract(new,name))
        cc=shutil.which('cc')
        self.assertIsNotNone(cc,'host C compiler required')
        with tempfile.TemporaryDirectory() as d:
            c=Path(d)/'check.c'; exe=Path(d)/'check';c.write_text(harness(old,new))
            subprocess.run([cc,'-std=c11','-O2','-fsanitize=undefined','-fno-sanitize-recover=all',str(c),'-o',str(exe)],check=True)
            subprocess.run([str(exe)],check=True)
            if 'B222_PROJECT' in os.environ:
                with zipfile.ZipFile(os.environ['B222_PROJECT']) as z:data=b''.join(z.read('sounds/'+n+'.ulaw') for n in 'ABC')
                self.assertEqual(len(data),230400)
                bank=Path(d)/'bank';bank.write_bytes(data)
                subprocess.run([str(exe),str(bank)],check=True)
if __name__=='__main__':unittest.main()
