from pathlib import Path
import ast,types,sys,importlib.util
from unittest.mock import patch
import unittest
import textwrap

class Beta54SourceFixture(unittest.TestCase):
    def test_complete_source_transform_and_compile_order(self):
        p=Path(__file__).resolve().parents[1]/'hardware/ac791n/tools/build_beta54.py'
        spec=importlib.util.spec_from_file_location('b54bank',str(p.parent/'beta54/factory54_bank.py'))
        bank=importlib.util.module_from_spec(spec);spec.loader.exec_module(bank)

        def once(s,old,new,why):
         n=s.count(old)
         if n!=1: raise SystemExit(f'ANCHOR FAILED {why} : {n}')
         return s.replace(old,new,1)
        def end(s,a):
         d=0
         for i in range(a,len(s)):
          if s[i]=='{':d+=1
          if s[i]=='}':
           d-=1
           if not d:return i+1
         raise Exception('brace')
        def edit(src,sig,old,new,why):
         if src.count(sig)!=1:raise SystemExit('signature '+sig)
         a=src.index(sig);op=src.index('{',a+len(sig));b=end(src,op)
         return src[:a]+once(src[a:b],old,new,why)+src[b:]

        fns={n.name:n for n in ast.parse(p.read_text()).body if isinstance(n,ast.FunctionDef)}
        b53=types.SimpleNamespace(once=once,edit_function=edit)
        f=types.SimpleNamespace(packed_voices=lambda:[])
        b531=types.SimpleNamespace(b53=types.SimpleNamespace(b521=types.SimpleNamespace(b51=types.SimpleNamespace(b47=types.SimpleNamespace(b46=types.SimpleNamespace(factory=f))))))
        ns={'b53':b53,'b531':b531,'bank54':bank,'base':types.SimpleNamespace(_find_matching_brace=lambda src,pos:end(src,pos)-1)}
        exec(compile(ast.fix_missing_locations(ast.Module(body=[fns[x] for x in ['edit','validate_source','patch_source']],type_ignores=[])),str(p),'exec'),ns)
        src='''
        "BBOY STARTUP 957" "FM MONO SEQ RULES 957"
        "SEQ DESKTOP PARITY 957"
        "FM PERFORMANCE CHORD ARP 957"
        "FM VOICE PRIORITY CLEAR 957"
        "BB01 SIXTEEN DRUMS 956" "MIXER REAL FIVE BUS 956"
        "FM-1_957"
        #define BB52_PADS 16u
        #define BB_SAMPLE_PAD_COUNT 16u
        static volatile uint8_t bb46_factory_index;
        static __attribute__((noinline,used)) void bb903_ui_service(uint32_t notes){
            uint32_t now=fm1_ticks();
            if (!bb903_due(now)) return;
            bb903_mark(1u);
        }
        static __attribute__((noinline,used)) void bb48_drive(uint32_t notes) {if(bb49_mode==1u){(void)notes;}}
        static __attribute__((noinline,used)) void bb_fm_start_now(uint32_t key){bb_msfa_voice_init(&bb_voice, bb46_factory_index < BB46_FACTORY_COUNT ? BB46_FACTORY_VCED[bb46_factory_index] : BB_DX7_VOICE_BANK[bb_patch_index], (uint8_t)(53u + key), 100u);}
        static __attribute__((noinline,used)) void bb47_poly_keys(uint32_t notes){
            bb_msfa_voice_init(&bb47_extra_voice,
                        bb46_factory_index < BB46_FACTORY_COUNT
                        ? BB46_FACTORY_VCED[bb46_factory_index]
                        : BB_DX7_VOICE_BANK[bb_patch_index],
                        (uint8_t)(53u + notes), 100u);
        }
        static __attribute__((noinline,used)) void bb_patch_select_steps(int32_t steps){
            n=(int32_t)bb46_factory_index + steps;
            while (n<0) n+=BB46_FACTORY_COUNT;
            while (n>=BB46_FACTORY_COUNT) n-=BB46_FACTORY_COUNT;
            bb46_factory_index=(uint8_t)n;
        }
        static void bb430_render_synth(uint16_t *px,uint32_t sy){
            const char *p=bb46_factory_index < BB46_FACTORY_COUNT ? BB46_FACTORY_NAMES[bb46_factory_index] : "ENGINEERING";
            bb903_text(px,sy,10,40,"PRESETS = 8 FACTORY PATCHES",0,1);
        }
        '''
        raw=bytearray()
        for i in range(128):
         v=bytearray(((i+j*7)%99) for j in range(128));v[118:128]=f'PRESET{i:04d}'.encode();raw+=v
        with patch.object(bank,'validate_bank',return_value=[]):result=ns['patch_source'](textwrap.dedent(src),bytes(raw))
        assert len(result)>50000 and result.index('static uint8_t bb49_mode;')<result.index('void bb48_drive')
        assert result.count('bb54_voice_data(),')==2
        assert result.index('#define BB54_FACTORY_COUNT 128u') < result.index('void bb_patch_select_steps')
        assert result.count('#define BB54_FACTORY_COUNT 128u')==1
        assert 'bb903_not_before=now; /* refresh signed-tick deadline, wrap safe */' in result
