"""Standalone FM830 headroom arithmetic experiment, source only.
Not part of B209 native build. No device/flash access.
"""
from pathlib import Path
import hashlib
import argparse
import zipfile
PARENT_SHA="f6cf70b7a442b5c2457006c0976464c5cbe3ae05a24316066bf80027e26d55dd"
CANDIDATE_SHA="01d31bd43c729ed6e80546ee54b1c50851fd155f7a42a5648b426ea1fff51e0c"
HELPER="/* B210: exact signed division in the proven six-lane sum bound.\n * int32 source >> 6, uint16 envelope level <=65535, convex retrigger\n * blend: |lane| <= 67108864, |sum| <= 402653184, |3*sum| <= INT32_MAX.\n * Keep C signed division/truncation (not a right shift for negatives). */\nstatic inline int32_t bb210_headroom(int32_t sum,uint32_t active){\n    if(active==2u)return (sum*3)/4;\n    if(active==3u)return (sum*3)/5;\n    if(active==4u)return sum/2;\n    if(active==5u)return (sum*2)/5;\n    if(active>=6u)return sum/3;\n    return sum;\n}\n"
OLD="            if(active==2u)sum=(sum*3)/4;\n            else if(active==3u)sum=(sum*3)/5;\n            else if(active==4u)sum=sum/2;\n            else if(active==5u)sum=(sum*2)/5;\n            else if(active>=6u)sum=sum/3;"
ANCHOR="static inline int32_t bb689_bass_soft_attack(int32_t raw);"
def refine(s):
    for a in (ANCHOR,OLD,"#define BB_MSFA_OUTPUT_SHIFT 6","#define BB55_VOICE_RAMP 64u","uint16_t level,goal,delta,remain;"):
        if s.count(a)!=1:raise RuntimeError("missing/ambiguous FM headroom anchor: "+a)
    return s.replace(ANCHOR,HELPER+ANCHOR).replace(OLD,"            sum=bb210_headroom((int32_t)sum,active);")
def sha(b):return hashlib.sha256(b).hexdigest()
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("native",type=Path);a=p.parse_args()
    with zipfile.ZipFile(a.native) as z:
        s=z.read("B207_FM830_SAMPLER_MODES_REVIEW_ONLY_DO_NOT_FLASH.c")
    if sha(s)!=PARENT_SHA:raise RuntimeError("not exact FM830 source")
    n=refine(s.decode()).encode()
    if sha(n)!=CANDIDATE_SHA:raise RuntimeError("unexpected candidate hash")
    print("PASS exact FM830 arithmetic transformation",sha(n))
    print("SOURCE EXPERIMENT ONLY; NO NATIVE LINK OR PERFORMANCE CLAIM")
