"""B237 exact FM843 resonant filter preview; no project schema change."""
import hashlib,os,subprocess,tempfile
from pathlib import Path
from beta237_filter_coeff import table
PARENT_SHA="b9ca3e7cf90f34d06c5e859f50e6fe3732a815512befc3a1a2fb4eb0120078c7"
CODEC_SHA="88c3f08ab67bbf2de759d1b38e2ab90c71241419b23efbafaa6ff95032438a6a"
COEFF_SHA="734978c4a1f0cde5b58683bdab5bdef5395a2ea1377b9b4c02e55d28cfcdb89b"
HEADER_SHA="d482aa9336c71409a7ae9115f0d95cf63acece41594605b1ab80a91bb12aae24"
def sha(b):return hashlib.sha256(b).hexdigest()
def need(ok,msg):
    if not ok:raise RuntimeError("STOP B237 "+msg)
def one(s,a,b):
    need(s.count(a)==1,"anchor "+a[:80]);return s.replace(a,b,1)
def refine(s):
    need(sha(s.encode())==PARENT_SHA,"exact FM843 source")
    s=one(s,"static int32_t bb75_pole[6];",'''#include "b237_filter.h"
extern b237_filter bb237_filter_bank[6];
extern uint8_t bb237_res;
static void bb237_reset(void){
    uint32_t i;bb237_res=0;
    for(i=0;i<6u;i++)bb237_filter_bank[i]=(b237_filter){0};
}
static int32_t bb75_pole[6];''')
    s=one(s,"            bb75_alpha[c]=bb75_mode[c]==1u?bb75_lp_coeff[idx]:bb75_hp_coeff[idx];\n        }\n    }\n}",'''            bb75_alpha[c]=bb75_mode[c]==1u?bb75_lp_coeff[idx]:bb75_hp_coeff[idx];
        }
        if(bb237_res)b237_prepare(&bb237_filter_bank[c],bb75_enabled[c]?bb75_mode[c]:0u,bb75_enabled[c]?idx:0u,bb237_res);
    }
}''')
    s=one(s,"    if(channel>=6u)return input;\n    /* Keep internal arithmetic bounded","    if(channel>=6u)return input;\n    if(bb237_res)return b237_run(&bb237_filter_bank[channel],input);\n    /* Keep internal arithmetic bounded")
    s=one(s,"    }else{\n        for(c=0u;c<6u;c++){\n            delta=fm1_in.enc_steps[enc[c]];",'''    }else{
        if(bb74_layer==BB74_FILTER && fm1_in.enc_steps[BB40_ENC_PRESETS]){
            int32_t r=(int32_t)bb237_res+(fm1_in.enc_steps[BB40_ENC_PRESETS]>0?1:-1);
            uint32_t clear=1u,l;
            if(r<0)r=0;if(r>4)r=4;
            /* Enter/leave the preview only with all filters dry and LFO
             * routes cleared. Resonance changes inside preview are live. */
            if((!r)!=(!bb237_res)){
                for(l=0u;l<6u;l++)if(bb74_filter[l]||bb75_wet[l]||bb237_filter_bank[l].wet)clear=0u;
                for(l=0u;l<2u;l++)if(bb75_lfo_filter[l][0]||bb75_lfo_filter[l][1])clear=0u;
                if(clear){bb237_reset();bb237_res=(uint8_t)r;}
            }else bb237_res=(uint8_t)r;
            bb903_mark_full();
        }
        for(c=0u;c<6u;c++){
            delta=fm1_in.enc_steps[enc[c]];''')
    s=one(s,'"AUDIBLE LP / OPEN / HP - LFO":','''(bb237_res==0?"LEGACY / PRE=RES 1-4":
             bb237_res==1?"RES 1 / LP-HP / PRE":
             bb237_res==2?"RES 2 / LP-HP / PRE":
             bb237_res==3?"RES 3 / LP-HP / PRE":"RES 4 / LP-HP / PRE"):''')
    s=one(s,'bb903_text(px,sy,8,209,"LOW KEYS MUTE / HI SPARE",0x07E0u,1);','bb903_text(px,sy,8,209,bb74_layer==BB74_FILTER?"ZERO FILTER/LFO TO SWITCH":"LOW KEYS MUTE / HI SPARE",0x07E0u,1);')
    return s
def preview_codec(raw):
    need(sha(raw)==CODEC_SHA,"exact FM843 codec")
    return one(raw.decode()," bb686_cached_bpm=0u;\n}"," bb686_cached_bpm=0u;\n bb237_reset(); /* session preview is never persisted */\n}").encode()
def inputs(root):
    h=(root/"hardware/ac791n/project/b237_filter.h").read_bytes()
    g=table().encode()
    need(sha(h)==HEADER_SHA and sha(g)==COEFF_SHA,"filter header/table pins")
    return {"b237_filter.h":h,"b237_coeff.h":g,
            "b237_state.c":b'#include "b237_filter.h"\nb237_filter bb237_filter_bank[6];\nuint8_t bb237_res;\n'}
def host(root,files):
    with tempfile.TemporaryDirectory(prefix="b237-host-") as td:
        d=Path(td)
        for n,v in files.items():(d/n).write_bytes(v)
        (d/"test.c").write_bytes((root/"tests/beta124/b237_filter_host.c").read_bytes())
        subprocess.run([os.environ.get("CC","cc"),"-std=c11","-O2","-Wall","-Wextra","-Werror","-fsanitize=undefined","-fno-sanitize-recover=all",str(d/"test.c"),"-o",str(d/"test")],check=True)
        subprocess.run([str(d/"test")],check=True)
