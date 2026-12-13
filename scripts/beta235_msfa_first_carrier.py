"""B235 first-carrier overwrite, exact MSFA source only."""
import hashlib,re,subprocess,os,tempfile
from pathlib import Path
PARENT_SHA="b9ca3e7cf90f34d06c5e859f50e6fe3732a815512befc3a1a2fb4eb0120078c7"
PIN={
 "bboy_msfa_core.c":"5cdcd52868e6091de1d552f09d856e01241be7e2299661ecdd5d1d21e889e81e",
 "bboy_msfa_core.h":"a2c493b523d71fc35afa32af114677cc32a983f5b427a2df9e6de1dd999f0a97",
 "bboy_msfa_tables.h":"e19700923aac24b02b354a3efea14f357df017b97474da31a499e27566bcd954",
 "bboy_msfa_pitch_tables.h":"1b4fff39f90a3fcb30d6ecd2c4318b98d91c22317f286f21062b0a8f957f060f"}
CANDIDATE_SHA="a8c542b43bbeb751ba6afacb6e741fa5eed264404a4b9034f6f137899fc00fb3"
NAMES=("voice_init","voice_keyup","voice_active","voice_compute","algorithm_is_carrier","gain_step","osc_logfreq")
def sha(b):return hashlib.sha256(b).hexdigest()
def need(ok,msg):
    if not ok:raise RuntimeError("STOP B235 "+msg)
def refine(s):
    need(sha(s.encode())==PIN["bboy_msfa_core.c"],"original core SHA")
    # Bus zero is output only, never a modulation input. Every carrier
    # targeting it is additive, so overwriting the first is exactly add(0,y).
    table=s.split("static const uint8_t BB_ALGORITHMS[32][6] = {",1)[1].split("};",1)[0]
    flags=[int(x,16) for x in re.findall(r"0x[0-9a-fA-F]+",table)]
    need(len(flags)==192 and all(f&4 for f in flags if f&3==0),"carrier routing")
    edits=[
      ("uint8_t has[3] = {1,0,0};","uint8_t has[3] = {0,0,0};"),
      ("    }\n}\n\n__attribute__((noinline)) uint8_t bb_msfa_algorithm_is_carrier","    }\n    if (!has[0]) for (op = 0; op < BB_MSFA_N; op++) output[op] = 0;\n}\n\n__attribute__((noinline)) uint8_t bb_msfa_algorithm_is_carrier"),
      ("    uint32_t op, i;\n    int fb_shift","    uint32_t op;\n    int fb_shift"),
      ("    for (i = 0; i < BB_MSFA_N; i++) out[i] = 0;\n","")]
    for old,new in edits:
        need(s.count(old)==1,"source anchor "+old[:80]);s=s.replace(old,new,1)
    need(sha(s.encode())==CANDIDATE_SHA,"candidate SHA")
    return s
def inputs(gen):
    result={n:(gen/n).read_bytes() for n in PIN}
    for n,v in result.items():need(sha(v)==PIN[n],"generated input drift "+n)
    return result
def host(root,files,candidate):
    with tempfile.TemporaryDirectory(prefix="b235-host-") as td:
        d=Path(td)
        for n,v in files.items():(d/n).write_bytes(v)
        (d/"ref_test.c").write_bytes(files["bboy_msfa_core.c"]+b"\nvoid ref_test_render(int32_t *out,bb_msfa_op_t *p,uint8_t alg,int32_t *fb,int shift){for(unsigned i=0;i<64;i++)out[i]=0;bb_core_render(out,p,alg,fb,shift);}\n")
        (d/"cand_test.c").write_bytes(candidate+b"\nvoid test_render(int32_t *out,bb_msfa_op_t *p,uint8_t alg,int32_t *fb,int shift){bb_core_render(out,p,alg,fb,shift);}\n")
        (d/"test.c").write_bytes((root/"tests/beta124/b235_first_carrier_host.c").read_bytes())
        cc=[os.environ.get("CC","cc"),"-std=c11","-O2","-fwrapv"]
        subprocess.run(cc+["-Dbb_msfa_"+n+"=ref_bb_msfa_"+n for n in NAMES]+["-c",str(d/"ref_test.c"),"-o",str(d/"ref.o")],check=True)
        subprocess.run(cc+["-c",str(d/"cand_test.c"),"-o",str(d/"cand.o")],check=True)
        subprocess.run(cc+[str(d/"test.c"),str(d/"ref.o"),str(d/"cand.o"),"-o",str(d/"test")],check=True)
        subprocess.run([str(d/"test")],check=True)
