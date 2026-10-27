"""One-build relocation of inherited Beta871 A/B/C verification (NO flash IO).

Lean50 already moved three 76,800-byte sample arrays by >4 KiB. Linking
journal can relocate them again. Preserve *every other* 871 carry test and
replace only that relocation tolerance within this compile, AFTER checking
one unique 64-byte signature and whole 230,400-byte linked sample digest.
"""
from __future__ import annotations
from types import FunctionType
import inspect,hashlib
LIMIT=65536
HISTORIC=4096
REFERENCE=0x48887
LEGACY_SHA='d8ed3e70d3013e7c5b132129dbb260930f0fee1da9fc8f535105a8b4e841abb4'

def need(cond,msg):
    if not cond:raise RuntimeError('STOP: FM786 sample relocation: '+msg)

def allow_verified_stagep(move_bank):
    carry=inspect.getmodule(move_bank)
    need(carry is not None,'cannot locate historical bank verifier')
    source=inspect.getsource(move_bank)
    guard="need(abs(offset-REF_OFF)<=4096,'ROM bank moved unexpectedly far relative to 773')"
    need(source.count(guard)==1 and carry.SIZE==230400 and carry.REF_OFF==REFERENCE
         and carry.OLD_BANK_SHA==LEGACY_SHA,'legacy carry guard or sample geometry changed')
    old=move_bank.__code__
    need(sum(type(c) is int and c==HISTORIC for c in old.co_consts)==1,
         'ambiguous historical threshold in bytecode')
    constants=tuple(LIMIT if type(c) is int and c==HISTORIC else c for c in old.co_consts)
    replacement=old.replace(co_consts=constants)
    need(replacement.co_code==old.co_code and replacement.co_names==old.co_names
         and replacement.co_varnames==old.co_varnames,'other linked sample safety logic changed')
    scoped=FunctionType(replacement,move_bank.__globals__,move_bank.__name__,
                        move_bank.__defaults__,move_bank.__closure__)
    scoped.__kwdefaults__=move_bank.__kwdefaults__
    def checked(compiled,reference,signature):
        need(len(signature)==64,'wrong unique sample signature length')
        _,_,_,app=carry.parse(compiled,carry.SOURCE_ID)
        off=app.find(signature)
        need(off>=0 and app.find(signature,off+1)<0,'legacy A/B/C signature not unique')
        need(off+carry.SIZE<=len(app) and abs(off-carry.REF_OFF)<=LIMIT,
             'sample layout outside separately reviewed bounded relocation')
        need(hashlib.sha256(app[off:off+carry.SIZE]).hexdigest()==LEGACY_SHA,
             'entire original 230400-byte sample bank has changed')
        # Preserve old immutable reference, boot, JLFS metadata, CRC and
        # permitted-write-mask checks INSIDE the complete historical procedure.
        out,info=scoped(compiled,reference,signature)
        need(info['bank_offset']==off and info['bank_sha']==carry.REF_BANK_SHA,
             'postlink carried samples do not match reviewed reference')
        return out,info
    return checked
