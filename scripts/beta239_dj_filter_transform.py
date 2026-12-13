"""B239 DJ-style preview. Retains original FM843 and legacy recall."""
import os,subprocess,tempfile
from pathlib import Path
import beta237_filter_transform as old
from beta239_dj_coeff import table
sha,need,one=old.sha,old.need,old.one
def refine(s):
    s=old.refine(s)
    # Keep legacy semantics exact; both FM and bass preview LFOs use
    # a unipolar LP at centre and remain engaged at the open end.
    s=one(s,"if(c==5u && bb686_depth[l] && route){","if((c==5u || bb237_res) && bb686_depth[l] && route){")
    s=one(s,"if(c==5u && bb74_filter[c]==0 && bass_range){","if((c==5u || bb237_res) && bb74_filter[c]==0 && bass_range){")
    s=one(s,"(v!=0 || (c==5u && bass_range))","(v!=0 || ((c==5u || bb237_res) && bass_range))")
    s=one(s,"if(bb237_res)return b237_run(&bb237_filter_bank[channel],input);",'''if(bb237_res){
        b237_filter *f=&bb237_filter_bank[channel];
        if(!f->want && !f->wet)return input;
        return b237_run(f,input);
    }''')
    for n in range(1,5):
        s=one(s,'RES '+str(n)+' / LP-HP / PRE','DJ '+str(n)+' / LP-HP / PRE')
    s=one(s,"LEGACY / PRE=RES 1-4","LEGACY / PRE=DJ 1-4")
    return s
preview_codec=old.preview_codec
def inputs(root):
    project=root/"hardware/ac791n/project"
    files={"b237_filter.h":(project/"b239_dj_filter.h").read_bytes(),
           "b237_coeff.h":table().encode(),
           "b237_state.c":(project/"b239_dj_state.c").read_bytes()}
    for n,d in {"b237_filter.h":"d3dadb7cd54b8d30dcfbd176c40f12c2db691abd397f0e5d3727d23014b8ea2c",
                "b237_coeff.h":"fad826ded3f29607ee8ce16ab99b11fb9297f3a6e084871d205ffd0fd9a721a0",
                "b237_state.c":"3baef2d0a1656aa2c1e9bd3b5e37dc7b522aaf3afe0aab5bc11a65407e109477"}.items():
        need(sha(files[n])==d,"DJ filter input pin "+n)
    return files
def host(root,files):
    with tempfile.TemporaryDirectory(prefix="b239-host-") as td:
        d=Path(td)
        for n,v in files.items():(d/n).write_bytes(v)
        (d/"test.c").write_bytes((root/"tests/beta124/b239_dj_filter_host.c").read_bytes())
        subprocess.run([os.environ.get("CC","cc"),"-std=c11","-O2","-Wall","-Wextra","-Werror","-fsanitize=undefined","-fno-sanitize-recover=all",str(d/"test.c"),str(d/"b237_state.c"),"-lm","-o",str(d/"test")],check=True)
        subprocess.run([str(d/"test")],check=True)
