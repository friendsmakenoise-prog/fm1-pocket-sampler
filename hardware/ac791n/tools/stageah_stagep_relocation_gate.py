"""Stage AH: narrowly scoped Stage-P/871 carry exception for FM-1_793.

The historical FM-1_786 wrapper allows a +/-64KiB shift from the FM-1_774
sample location. FM-1_793's independently checked pre-bank Beta699 moves the
original ROM sample bank to a known, authenticated offset outside that window.

Do not alter beta898_stagep_carry or beta871_sample_carry. Re-run the original
Stage-P wrapper first, preserve all its checks, and on *only* its known
relocation error re-run the original historical carry routine with one changed
bytecode integer (4096 -> exact 202513 displacement). The fully original carry
code still checks reference FWSC hash, boot, JLFS, full source+destination
sample digests and a strict postlink permitted-change mask.

This class is never an on-device sample write capability or a new flash range.
"""
from __future__ import annotations
import hashlib
import inspect
from pathlib import Path
from types import FunctionType
import stageah_exact_relocation_gate as exact

SOURCE_SHA = 'e2e4bff942fd271dfd9726159c74a8420baa502d9b2d578c5a599a57b8ff34c6'
EXPECTED_A = exact.POSITIONS['A']     # 0x17176
PREBANK_REF_OFF = 0x48887
DISTANCE = PREBANK_REF_OFF - EXPECTED_A  # 202513 bytes, exact not a generic limit
OLD_STOP = 'STOP: FM786 sample relocation: sample layout outside separately reviewed bounded relocation'
LEGACY_CARRY_GUARD = "need(abs(offset-REF_OFF)<=4096,'ROM bank moved unexpectedly far relative to 773')"


def sha(raw): return hashlib.sha256(raw).hexdigest()

def need(cond, why):
    if not cond:
        raise RuntimeError('STOP: Stage AH FM786 relocation: '+why)


def checked_factory(original_factory, stagep, final, compiled_parent: Path,
                    generated_source: Path, proof_records: list):
    """Return a ONE-BUILD replacement for stagep.allow_verified_stagep.

    stagep remains entirely unmodified. Caller must restore the module-level
    factory in finally, including on validation, linker and packager errors.
    """
    need(callable(original_factory) and callable(stagep.allow_verified_stagep),
         'historical factory missing')
    need(stagep.allow_verified_stagep is original_factory,
         'historical factory was already altered')
    need((stagep.LIMIT, stagep.HISTORIC, stagep.REFERENCE, stagep.LEGACY_SHA) ==
         (65536, 4096, PREBANK_REF_OFF, 'd8ed3e70d3013e7c5b132129dbb260930f0fee1da9fc8f535105a8b4e841abb4'),
         'original Stage-P safety contract changed')
    need(DISTANCE == 202513, 'unexpected delta constant')
    compiled_parent = Path(compiled_parent)
    generated_source = Path(generated_source)

    def derive_historical_scoped(move_bank):
        historic_carry = inspect.getmodule(move_bank)
        need(historic_carry is not None, 'unrecognised historical carry module')
        source = inspect.getsource(move_bank)
        need(source.count(LEGACY_CARRY_GUARD) == 1 and
             historic_carry.SIZE == 230400 and historic_carry.REF_OFF == PREBANK_REF_OFF and
             historic_carry.OLD_BANK_SHA == stagep.LEGACY_SHA and
             historic_carry.SOURCE_ID == 'FM-1_775',
             'historical carry identity, geometry or old 4KiB guard changed')
        old = move_bank.__code__
        need(sum(type(x) is int and x == stagep.HISTORIC for x in old.co_consts) == 1,
             'ambiguous 4096 bytecode guard')
        new = old.replace(co_consts=tuple(DISTANCE if type(x) is int and x == stagep.HISTORIC
                                         else x for x in old.co_consts))
        need(new.co_code == old.co_code and new.co_names == old.co_names and
             new.co_varnames == old.co_varnames and new.co_freevars == old.co_freevars,
             'non-distance historical carry bytecode changed')
        scoped = FunctionType(new, move_bank.__globals__,move_bank.__name__,
                              move_bank.__defaults__,move_bank.__closure__)
        scoped.__kwdefaults__ = move_bank.__kwdefaults__
        return historic_carry, scoped

    def factory(move_bank):
        # Original inherited verification still runs first, including its
        # original +/-65536-byte carry guard and pre-existing source gates.
        historic = original_factory(move_bank)
        need(callable(historic), 'inherited carry factory did not yield verifier')
        carry, scoped = derive_historical_scoped(move_bank)
        def checked(compiled, reference, signature):
            try:
                return historic(compiled,reference,signature)
            except RuntimeError as exc:
                if str(exc) != OLD_STOP:
                    raise
            # Unknown relocation is NOT automatically accepted. This is the
            # exact FM793 parent compiler image already independently audited.
            need(compiled_parent.is_file() and sha(compiled_parent.read_bytes()) == exact.FWSC_SHA,
                 'independently audited Stage-AH Beta699 parent missing or different')
            _,_,_,_,parent_app = final.inspect(compiled_parent.read_bytes(), final.SOURCE_ID)
            exact.prove_exact(parent_app,final,compiled_parent)
            need(generated_source.is_file() and sha(generated_source.read_bytes()) == SOURCE_SHA,
                 'real compiled FM793 source changed from audited router')
            need(len(signature) == 64, 'unexpected ROM sample signature')
            need(sha(reference) == carry.REF_SHA, 'custom sample reference firmware changed')
            # carry.parse runs full FWSC header, JLFS CRC, app CRC and geometry.
            _,_,_,app = carry.parse(compiled, carry.SOURCE_ID)
            offset = app.find(signature)
            need(offset == EXPECTED_A and app.find(signature,offset+1) < 0 and
                 offset + carry.SIZE <= len(app),
                 'FM775 prebank linked audio offset not exactly 0x17176')
            need(sha(app[offset:offset+carry.SIZE]) == stagep.LEGACY_SHA,
                 'full linked 230400B source audio changed')
            # This invokes the ORIGINAL move_bank with one integer threshold
            # changed, including all boot/CRC/reference/allowlist checks.
            output,info = scoped(compiled,reference,signature)
            need(info['bank_offset'] == EXPECTED_A and
                 info['bank_sha'] == carry.REF_BANK_SHA and
                 sha(output) == info['final_fw_sha'],
                 'original carry did not authenticate output')
            record={'input_fm775_prebank_sha256':sha(compiled),
                    'output_fm775_sha256':sha(output),
                    'linked_sample_a_offset':hex(EXPECTED_A),
                    'source_sample_sha256':stagep.LEGACY_SHA,
                    'reference_sample_sha256':carry.REF_BANK_SHA,
                    'audited_beta699_sha256':exact.FWSC_SHA,
                    'generated_source_sha256':SOURCE_SHA}
            proof_records.append(record)
            print('PASS: Stage AH exact FM786 sample relocation; original carry/boot/sample CRC guards passed')
            print('Stage AH FM775 prebank SHA256: '+record['input_fm775_prebank_sha256'])
            return output,info
        checked.stageah_original_historic = historic
        return checked
    factory.stageah_original_factory = original_factory
    return factory
