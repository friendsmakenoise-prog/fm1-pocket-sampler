import importlib.util
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

def imported(name,path):
    spec=importlib.util.spec_from_file_location(name,ROOT/path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

b288=imported('b288','scripts/b288_drum_only_source_edit.py')
runner=imported('b288_runner','scripts/beta288_cpu0_fm_cpu1_drum_only_native_review.py')

MAIN='''void b275_snapshot(void){}
void b275_worker(void){}
static void b275_commit(void){}
b275_snapshot();
if(b275_status==B250_DONE)b275_commit();
'''
TRANSPORT='''#define JOB_TICKS 24000u
#define HALF_TICKS 120000u
void b283_note_digest(void);
void worker(void){
    b250_worker(&b251_batch);
#ifdef B275_REVIEW_DRUM
    b275_worker(); /* FM scratch is dead here; drum result uses bus1[0..63]. */
#endif
}'''
RENDER='''typedef struct { bb_msfa_voice_t voice[3]; int32_t out[3][64]; bb_msfa_scratch_t scratch; } b250_batch;
_Static_assert(sizeof(bb_msfa_voice_t)==472 && sizeof(b250_batch)==2696,"FM846 ABI");
_Static_assert(_Alignof(bb_msfa_voice_t)>=4 && offsetof(b250_batch,out)%4==0,"word alignment");
#ifdef B275_REVIEW_DRUM
extern void b275_worker(void);
extern uint32_t b275_input_digest(uint32_t h),b275_output_digest(uint32_t h);
#endif
static inline uint32_t b250_input(const b250_batch *b){return b275_input_digest(0);}
static inline uint32_t b250_output(const b250_batch *b){return b275_output_digest(0);}
static inline void b250_voice(bb_msfa_voice_t *v,int32_t *o){}
static inline void b250_worker(b250_batch *b){}
 /* A transport may not return QUIESCENT */
typedef struct {void*ctx; b250_batch* batch; int (*submit)(void*,uint32_t);int (*join)(void*,uint32_t*);int (*retire)(void*);} b250_link;
enum {B250_FATAL=-1,B250_QUIESCENT=0,B250_DONE=1};
extern void b283_note_digest(void);
static inline int b250_render(b250_link *link,bb_msfa_voice_t *v[7],int32_t *o[7]){return B250_DONE;}
#endif
'''
ASM='''b228_ustack_top:
    .space 256
b251_batch:
    .space 2696
'''

class B288DrumOnlyTests(unittest.TestCase):
    def revised(self):
        return b288.transform(MAIN,TRANSPORT,RENDER,ASM)

    def test_all_seven_fm_voices_on_cpu0(self):
        _,transport,render,_=self.revised()
        self.assertIn('b250_voice(v[0],o[0]);',render)
        self.assertIn('for(unsigned i=1u;i<7u;i++)b250_voice(v[i],o[i]);',render)
        self.assertLess(render.index('b250_voice(v[0],o[0]);'),
                        render.index('link->join(link->ctx,&digest)'))
        self.assertLess(render.index('link->join(link->ctx,&digest)'),
                        render.index('for(unsigned i=1u;i<7u;i++)'))
        self.assertNotIn('b250_worker(',render)
        self.assertNotIn('b250_worker(',transport)
        self.assertIn('    b275_worker();',transport)

    def test_shared_state_is_only_256_byte_drum_bus(self):
        _,_,render,asm=self.revised()
        self.assertIn('sizeof(b250_batch)==256',render)
        self.assertIn('int32_t bus1[64]',render)
        self.assertIn('b251_batch:\n    .space 256',asm)
        self.assertNotIn('2696',asm)
        self.assertNotIn('voice[3]',render)
        self.assertNotIn('out[3]',render)

    def test_worker_snapshot_and_original_serial_fallback_survive(self):
        main,transport,render,_=self.revised()
        self.assertEqual(main,MAIN)
        self.assertIn('b275_snapshot();',main)
        self.assertIn('b275_commit();',main)
        self.assertIn('b275_input_digest',render)
        self.assertIn('b275_output_digest',render)
        self.assertIn('link->retire(link->ctx)',render)
        self.assertIn('b283_note_digest',transport)

    def test_digest_prototypes_visible_to_unmodified_auto_overlay(self):
        _,_,render,_=self.revised()
        self.assertLess(render.index('extern uint32_t b275_input_digest'),
                        render.index('static inline uint32_t b250_input'))
        self.assertNotIn('#ifdef B275_REVIEW_DRUM\nextern uint32_t b275_input_digest',render)
        self.assertIn('return b275_output_digest(2166136261u);',render)
        self.assertIn('b283_note_digest();',render)

    def test_join_precedes_full_fm_render(self):
        _,_,render,_=self.revised()
        self.assertEqual(render.count('link->join(link->ctx,&digest)'),1)
        self.assertEqual(render.count('b250_voice(v[0],o[0]);'),1)
        self.assertEqual(render.count('for(unsigned i=1u;i<7u;i++)'),1)
        self.assertIn('if(!link->retire(link->ctx))return B250_FATAL;',render)

    def test_timer_limits_intact(self):
        _,transport,_,_=self.revised()
        self.assertIn('JOB_TICKS 24000u',transport)
        self.assertIn('HALF_TICKS 120000u',transport)

    def test_changed_anchor_fails_closed(self):
        with self.assertRaisesRegex(ValueError,'STOP B288'):
            b288.transform(MAIN,TRANSPORT.replace('24000u','48000u'),RENDER,ASM)
        with self.assertRaisesRegex(ValueError,'STOP B288'):
            b288.transform(MAIN,TRANSPORT,RENDER,ASM.replace('2696','512'))

    def test_native_only_review_output(self):
        self.assertTrue(runner.OUTPUT.endswith('_REVIEW_ONLY.zip'))
        self.assertNotIn('.fwsc',runner.OUTPUT)
        self.assertEqual(runner.RESERVE,3072)
        self.assertEqual(runner.RAM_TOP,0x01c20000)
        self.assertIn('B254',runner.b275.ARCH.name)

if __name__=='__main__':
    unittest.main()
