"""B241 named filter characters with safe live engine handover."""
import os, subprocess, tempfile
from pathlib import Path
import beta239_dj_filter_transform as old
sha,need,one=old.sha,old.need,old.one
PARENT='1c501680cae0d6a7d27bab1e44815e7963e3e39fa3d90a001cb2fe12e9e03ec2'
CANDIDATE='fb7404084e9c01a3f8e930e63f516908b6b228dfe8ec772b266749c224e60c50'
def patch(s):
    need(sha(s.encode())==PARENT,'exact FM845 main source')
    s=one(s,'extern uint8_t bb237_res;', 'extern uint8_t bb237_res,bb241_target,bb241_changed;')
    s=one(s,'uint32_t i;bb237_res=0;','uint32_t i;bb237_res=bb241_target=0;bb241_changed=0;')
    s=one(s,'static void bb75_filter_prepare(void)\n{\n    uint32_t c,l,idx;int32_t v,mod;', '''/* Audio block boundary only. No double processing or new per-sample work. */
static int bb241_handover(void)
{
    uint32_t c,wet=0;
    if(bb241_target==bb237_res)return 0;
    if(bb241_target && bb237_res){
        bb237_res=bb241_target;bb241_changed=1u;return 0;
    }
    for(c=0u;c<6u;c++){
        if(bb237_res){wet|=bb237_filter_bank[c].wet;bb237_filter_bank[c].want=0u;}
        else wet|=bb75_wet[c];
        bb75_enabled[c]=0u;
    }
    if(!wet){bb237_res=bb241_target;bb241_changed=1u;}
    /* One extra dry block after switch primes the legacy pole on entry. */
    return 1;
}
static void bb75_filter_prepare(void)
{
    uint32_t c,l,idx;int32_t v,mod;
    if(bb241_handover())return;''')
    start=s.index('        if(bb74_layer==BB74_FILTER && fm1_in.enc_steps[BB40_ENC_PRESETS]){')
    end=s.index('        for(c=0u;c<6u;c++){',start)
    s=s[:start]+'''        if(bb74_layer==BB74_FILTER && fm1_in.enc_steps[BB40_ENC_PRESETS]){
            int32_t r=(int32_t)bb241_target+fm1_in.enc_steps[BB40_ENC_PRESETS];
            if(r<0)r=0;if(r>4)r=4;
            if(bb241_target!=(uint8_t)r){bb241_target=(uint8_t)r;bb903_mark(0x0301u);}
        }
'''+s[end:]
    s=one(s,'    bb903_text(px,sy,77,16,layer_name[bb74_layer],0xFC00u,1);','''    bb903_text(px,sy,77,16,layer_name[bb74_layer],0xFC00u,1);
    if(bb74_layer==BB74_FILTER){
        static const char * const character[5]={"LEGACY","SOFT","WARM","DJ","EXTREME"};
        bb903_text(px,sy,140,9,character[bb241_target],0x07E0u,2);
    }''')
    s=one(s,'bb74_layer==BB74_FILTER?"ZERO FILTER/LFO TO SWITCH":"LOW KEYS MUTE / HI SPARE"','bb74_layer==BB74_FILTER?(bb241_target!=bb237_res?"SWITCHING FILTER":"PRESETS = CHARACTER"):"LOW KEYS MUTE / HI SPARE"')
    s=one(s,'''(bb237_res==0?"LEGACY / PRE=DJ 1-4":
             bb237_res==1?"DJ 1 / LP-HP / PRE":
             bb237_res==2?"DJ 2 / LP-HP / PRE":
             bb237_res==3?"DJ 3 / LP-HP / PRE":"DJ 4 / LP-HP / PRE")''','"LP - / OPEN / HP +"')
    s=one(s,'    (void)notes;\n\n    if (bb40_ui_dirty) {','''    (void)notes;
    if(bb241_changed){
        bb241_changed=0u;
        if(bb430_page==BB430_PAGE_MIXER && bb74_layer==BB74_FILTER)bb903_mark(0x0301u);
    }

    if (bb40_ui_dirty) {''')
    need(sha(s.encode())==CANDIDATE,'host tested source pin')
    return s
def refine(s):return patch(old.refine(s))
preview_codec=old.preview_codec
def inputs(root):
    files=old.inputs(root)
    files['b237_state.c']+=b'\nuint8_t bb241_target,bb241_changed;\n'
    return files
def host(root,files):old.host(root,files)
def host_controls(root,files,source):
    need(sha(source)==CANDIDATE,'control host source pin')
    s=source.decode()
    extracted=s[s.index('static const uint16_t bb75_lp_coeff[21]'):s.index('/* Beta 7.6:')]
    start=s.index('static void bb53_mixer_controls(void)\n{')
    extracted+=s[start:s.index('/* Beta68 compact display numerals',start)]
    with tempfile.TemporaryDirectory(prefix='b241-controls-') as td:
        d=Path(td)
        for n,v in files.items():(d/n).write_bytes(v)
        (d/'extracted.inc').write_text(extracted)
        (d/'test.c').write_bytes((root/'tests/beta124/b241_controls_host.c').read_bytes())
        subprocess.run([os.environ.get('CC','cc'),'-std=c11','-O2','-Wall','-Wextra','-Wno-misleading-indentation','-fsanitize=undefined','-fno-sanitize-recover=all',str(d/'test.c'),str(d/'b237_state.c'),'-o',str(d/'test')],check=True)
        subprocess.run([str(d/'test')],check=True)
