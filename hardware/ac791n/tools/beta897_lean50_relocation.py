"""FM-1_785 Lean50's ONE pinned post-link A/B/C carry exception.

FM-1_775's old 4096-byte address tolerance is kept unchanged in its source.
Exactly one reviewed 785 prebank firmware has a -10208-byte relocation after
removing 78 factory presets. Every original bank SHA and vendor/boot CRC test
still runs in the untouched inherited carry function.

NO firmware writes; constructs a review-only FWSC image, never contacts hardware.
"""
from __future__ import annotations
import hashlib
import inspect
from types import FunctionType

KNOWN_PREBANK_SHA = '384f3bd56378d48e522e8bf549f25b8aeaad5d8527be9504172f6c78ef0b67d2'
KNOWN_OFFSET = 0x460A7
ORIGINAL_OFFSET = 0x48887
ORIGINAL_TOLERANCE = 4096
PINNED_RELOCATION = ORIGINAL_OFFSET-KNOWN_OFFSET  # exactly 10208 bytes
EXPECTED_LEGACY_BANK_SHA = 'd8ed3e70d3013e7c5b132129dbb260930f0fee1da9fc8f535105a8b4e841abb4'
ORIGINAL_GUARD = "need(abs(offset-REF_OFF)<=4096,'ROM bank moved unexpectedly far relative to 773')"


def _need(condition: bool, reason: str) -> None:
    if not condition:
        raise RuntimeError('STOP: Lean50 relocation '+reason)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def validate_compiled(compiled: bytes, signature: bytes, carry) -> None:
    # Fail closed even if someone supplies a valid-looking but different build.
    _need(sha(compiled)==KNOWN_PREBANK_SHA, 'unreviewed compiled prebank digest')
    _need(carry.REF_OFF==ORIGINAL_OFFSET and carry.SIZE==230400,
          'historic sample-bank geometry changed')
    _need(carry.OLD_BANK_SHA==EXPECTED_LEGACY_BANK_SHA,
          'historic linked sample-bank SHA changed')
    _need(PINNED_RELOCATION==10208 and PINNED_RELOCATION>ORIGINAL_TOLERANCE,
          'unexpected shift')
    _need(len(signature)==64, 'unknown legacy sample fingerprint')
    _,_,_,app = carry.parse(compiled,carry.SOURCE_ID)
    offset=app.find(signature)
    _need(offset==KNOWN_OFFSET and app.find(signature,offset+1)<0,
          'sample signature not uniquely at pinned Lean50 address')
    _need(offset+carry.SIZE<=len(app), 'sample bank outside reserved app image')
    _need(sha(app[offset:offset+carry.SIZE])==EXPECTED_LEGACY_BANK_SHA,
          'linked A/B/C sample bank differs')


def relocated_carry_function(move_bank):
    # Produce an in-memory copy of the exact historical function with only
    # its relocation limit changed to the known shift. It is NOT patched in
    # the repository and is never applied to a different firmware revision.
    source=inspect.getsource(move_bank)
    _need(source.count(ORIGINAL_GUARD)==1, 'historical guard has changed')
    code=move_bank.__code__
    _need(sum(type(c) is int and c==ORIGINAL_TOLERANCE for c in code.co_consts)==1,
          'historical relocation-limit bytecode not unique')
    new_consts=tuple(PINNED_RELOCATION if type(c) is int and c==ORIGINAL_TOLERANCE
                     else c for c in code.co_consts)
    revised=code.replace(co_consts=new_consts)
    _need(revised.co_code==code.co_code and revised.co_names==code.co_names and
          revised.co_varnames==code.co_varnames,
          'unexpected changes to historic carry procedure')
    fn=FunctionType(revised, move_bank.__globals__,move_bank.__name__,
                    move_bank.__defaults__,move_bank.__closure__)
    fn.__kwdefaults__=move_bank.__kwdefaults__
    return fn


def bound_move_bank(move_bank):
    carry=inspect.getmodule(move_bank)
    _need(carry is not None, 'could not locate historical sample-carry module')
    revised=relocated_carry_function(move_bank)
    def scoped(compiled:bytes, reference:bytes, signature:bytes):
        validate_compiled(compiled,signature,carry)
        result,info=revised(compiled,reference,signature)
        _need(info.get('bank_offset')==KNOWN_OFFSET,'sample carry used wrong bank offset')
        _need(info.get('bank_sha')==carry.REF_BANK_SHA,
              'carried custom A/B/C sample digest differs from pinned bank')
        return result,info
    return scoped
