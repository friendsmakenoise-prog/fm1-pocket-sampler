"""Stage AH: one-image-only manual relocation attestation, REVIEW-ONLY.

The historical Stage D packager rejects a compiled A/B/C bank that has moved
more than 64 KiB. The read-only AH router caused a deterministic -188049-byte
shift of all three arrays. We ONLY accept the exact intermediate FWSC from
our independent Oct 28 relocation audit, with matching full app, offsets,
asset digests, unique signatures, and CRC-validated JLFS geometry. This gate
never modifies input app, OTA, flash gates, or firmware. The original locator
runs first and remains the authority for every other compiled layout.
"""
from __future__ import annotations
import hashlib
import inspect
from pathlib import Path

FWSC_SHA = '305543bcb87031b246449a90bcd464653fb35fcb0ec56c02b9f1e188eafc6132'
APP_SHA = 'b3846ee8657ef41f3b2be0566cbc76b91a7a4b769a9f8011ae500d42876fd582'
POSITIONS = {'A': 0x17176, 'B': 0x29D76, 'C': 0x3C976}
DELTA = -188049
SAMPLE_BYTES = 76800
HISTORICAL_STOP = 'STOP: ROM A relocated more than 64 KiB; manual audit needed'
BANK_SHA = '56f27a50497163f78d599dc46afe6688e5664bc9fb89db2aa6e697ab8e1cb99f'


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def need(ok, why):
    if not ok:
        raise ValueError('STOP: Stage AH manual relocation: '+why)


def prove_exact(app: bytes, final, compiled: Path) -> dict[str, int]:
    """Authenticate *actual* intermediate firmware and all 230400 audio bytes.

    This check alone never releases a sample writer or updates an audio bank.
    """
    need(isinstance(app, bytes), 'app is not immutable bytes')
    need(len(app) == final.fw.APP_SLOT and sha(app) == APP_SHA,
         'linked app not exact independently measured FM793 intermediate')
    need(final.SOURCE_ID == 'FM-1_994' and final.ORIGINAL_SAMPLES_SHA == BANK_SHA,
         'historical source/sample contract changed')
    need(tuple(final.fw.NAMES) == ('A','B','C') and final.fw.SAMPLE_SIZE == SAMPLE_BYTES,
         'firmware asset geometry changed')
    need(compiled.is_file(), 'original compiled intermediate no longer present')
    raw = compiled.read_bytes()
    need(sha(raw) == FWSC_SHA, 'compiled intermediate FWSC SHA differs')
    _, outer, region, jlfs, parsed = final.inspect(raw, final.SOURCE_ID)
    need(parsed == app and len(jlfs) == 7 and 'flash.bin' in outer,
         'FWSC CRCs/geometry or linked app readback changed')
    need(len(region) == final.fw.FLASH_END-final.fw.FLASH_START,
         'unexpected decrypted flash geometry')
    actual = {}
    for ch in ('A','B','C'):
        inside, signature, pinned = final.LEGACY_SAMPLE_SIGNATURES[ch]
        need(inside == 1024 and len(signature) == 64, 'fingerprint spec changed: '+ch)
        at = app.find(signature)
        need(at >= 0 and app.find(signature,at+1) < 0,
             'fingerprint missing/duplicated: '+ch)
        off = at-inside
        need(off == POSITIONS[ch] and off+SAMPLE_BYTES <= len(app),
             'unrecognised audio offset: '+ch)
        need(off-final.OFFSETS[ch] == DELTA, 'unexpected relocation delta: '+ch)
        need(sha(app[off:off+SAMPLE_BYTES]) == pinned,
             'original full 76800-byte audio differs: '+ch)
        actual[ch] = off
    need(actual['B'] == actual['A'] + SAMPLE_BYTES and
         actual['C'] == actual['B'] + SAMPLE_BYTES,
         'A/B/C bank no longer contiguous')
    bank = b''.join(app[actual[ch]:actual[ch]+SAMPLE_BYTES] for ch in 'ABC')
    need(sha(bank) == BANK_SHA, 'original signed 230400-byte bank SHA differs')
    return actual


def checked_locator(original_locator, final, compiled: Path):
    """Wrap only final.locate_legacy_bank and retain its original behaviour.

    The original locator is called first, and all errors except this exact
    single historical distance error are re-raised unchanged.
    """
    need(callable(original_locator), 'original locator absent')
    code = inspect.getsource(original_locator)
    need(code.count('abs(start-OFFSETS[channel])<=0x10000') == 1 and
         code.count('relocated more than 64 KiB; manual audit needed') == 1,
         'historical distance guard not recognised')
    compiled = Path(compiled)
    def locate(app: bytes) -> dict[str, int]:
        try:
            return original_locator(app)
        except ValueError as exc:
            if str(exc) != HISTORICAL_STOP:
                raise
            return prove_exact(app, final, compiled)
    locate.stageah_original_locator = original_locator
    return locate
