"""B242 isolate filter character handover from original global groups."""
import beta241_filter_controls as previous
import beta239_dj_filter_transform as old
import os,subprocess,tempfile
from pathlib import Path
sha,need,one=old.sha,old.need,old.one
PARENT=previous.PARENT
CANDIDATE="23db55230155cc3769e0879687a4421b84b5e9c388a8928c6dab40e8bcc5bb58"
STATE_SHA="abaecf7c8b9e3b54f3fd48aa47290351f50b1453378d1abc82fabed60f42723c"
def refine(s):
    s=previous.refine(s)
    s=one(s,'extern uint8_t bb237_res,bb241_target,bb241_changed;','extern uint8_t bb237_res,bb241_target;\nextern void b242_request(uint8_t target,uint16_t *wet,uint8_t *enabled);\nextern int b242_handover(void);')
    s=one(s,'uint32_t i;bb237_res=bb241_target=0;bb241_changed=0;','uint32_t i;bb237_res=bb241_target=0;')
    a=s.index('/* Audio block boundary only.')
    b=s.index('static void bb75_filter_prepare(void)',a)
    s=s[:a]+s[b:]
    s=one(s,'if(bb241_handover())return;','if(b242_handover())return;')
    s=one(s,'if(bb241_target!=(uint8_t)r){bb241_target=(uint8_t)r;bb903_mark(0x0301u);}','if(bb241_target!=(uint8_t)r){b242_request((uint8_t)r,bb75_wet,bb75_enabled);bb903_mark(0x0301u);}')
    s=one(s,'(bb241_target!=bb237_res?"SWITCHING FILTER":"PRESETS = CHARACTER")','"PRESETS = CHARACTER"')
    s=one(s,'    if(bb241_changed){\n        bb241_changed=0u;\n        if(bb430_page==BB430_PAGE_MIXER && bb74_layer==BB74_FILTER)bb903_mark(0x0301u);\n    }\n','')
    need(sha(s.encode())==CANDIDATE,'exact host-tested B242 source')
    return s
preview_codec=previous.preview_codec
def inputs(root):
    files=previous.inputs(root)
    s=one(files['b237_state.c'].decode(),'uint8_t bb241_target,bb241_changed;', '''uint8_t bb241_target;
static uint16_t *b242_legacy_wet;
static uint8_t *b242_legacy_enabled;
void b242_request(uint8_t target,uint16_t *wet,uint8_t *enabled){
    b242_legacy_wet=wet;b242_legacy_enabled=enabled;bb241_target=target;
}
int b242_handover(void){
    unsigned c,wet=0;
    if(bb241_target==bb237_res)return 0;
    if(bb241_target && bb237_res){bb237_res=bb241_target;return 0;}
    if(!b242_legacy_wet || !b242_legacy_enabled)return 0;
    for(c=0;c<6;c++){
        if(bb237_res){wet|=bb237_filter_bank[c].wet;bb237_filter_bank[c].want=0;}
        else wet|=b242_legacy_wet[c];
        b242_legacy_enabled[c]=0;
    }
    if(!wet)bb237_res=bb241_target;
    return 1;
}''')
    files['b237_state.c']=s.encode()
    need(sha(files['b237_state.c'])==STATE_SHA,'exact host-tested B242 state')
    return files
def host(root,files):previous.host(root,files)
def host_controls(root,files,source):
    need(sha(source)==CANDIDATE,'control host source pin')
    s=source.decode()
    extracted=s[s.index('static const uint16_t bb75_lp_coeff[21]'):s.index('/* Beta 7.6:')]
    start=s.index('static void bb53_mixer_controls(void)\n{')
    extracted+=s[start:s.index('/* Beta68 compact display numerals',start)]
    with tempfile.TemporaryDirectory(prefix='b242-controls-') as td:
        d=Path(td)
        for n,v in files.items():(d/n).write_bytes(v)
        (d/'extracted.inc').write_text(extracted)
        (d/'test.c').write_bytes((root/'tests/beta124/b242_controls_host.c').read_bytes())
        subprocess.run([os.environ.get('CC','cc'),'-std=c11','-O2','-Wall','-Wextra','-Wno-misleading-indentation','-fsanitize=undefined','-fno-sanitize-recover=all',str(d/'test.c'),str(d/'b237_state.c'),'-o',str(d/'test')],check=True)
        subprocess.run([str(d/'test')],check=True)
