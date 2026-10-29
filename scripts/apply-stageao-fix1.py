#!/usr/bin/env python3
"""Stage AO FIX1: correct compiled (994) versus packaged (794) identity.

Only modifies three pinned Stage AO host-build scripts. Does not access the
FM-1, change binary firmware, grant NOR writes, or approve flashing.
"""
from __future__ import annotations
import argparse
import hashlib
import os
from pathlib import Path
import tempfile

ORIGINAL = {
    "stageao_build.py": "efeeebe9582794ed434012c70d901dd3faf6f3e9775f3abc0d473fe4c51fd657",
    "stageao_package.py": "101d37ec71f126321f5ca78c760410e91f12931bf327afe9c3f0476d36d1bfce",
    "stageao_selftest.py": "5882d66ed407231babab8c971ea46e849b50f65f0a7dec592c95c5923385959d",
}

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def replace_exact(s, before, after, name):
    n = s.count(before)
    if n != 1:
        raise ValueError(f"STOP: {name}: expected one exact patch anchor, found {n}")
    return s.replace(before, after, 1)

def build_fix(s):
    s = replace_exact(s,
        " # Identity handling in package step: build produces 793, wrapper promotes to 794.",
        " # Historical source-link identity is FM-1_994; packaging promotes to FM-1_794.\n"
        " # Do not pre-relabel to 793: that change was made only by the prior wrapper.",
        "stageao_build.py")
    s = replace_exact(s,
        "  stop(image.count(b'FM-1_793')==2,'unexpected identity count')",
        "  stop(image.count(b'FM-1_994')==2 and b'FM-1_793' not in image,\n"
        "       'linked compiler identity must be exactly two FM-1_994 captions (legacy packager promotes post-link)')",
        "stageao_build.py")
    return s

def package_fix(s):
    s = replace_exact(s,
        "PRODUCT='FM-1_794';OLD_PRODUCT='FM-1_793'",
        "PRODUCT='FM-1_794';OLD_PRODUCT='FM-1_994'",
        "stageao_package.py")
    s = replace_exact(s,
        " # The compiler sees FM-1_793; the review package receives a new eight-char identity.\n"
        " # This must be limited to exactly two identity occurrences; linked marker remains BBAH793.",
        " # The original compiled linker produces FM-1_994 in exactly two captions.\n"
        " # The Beta905 historical packager changed those captions to FM-1_793 post-link.\n"
        " # This review package instead promotes those two compiled captions to FM-1_794.\n"
        " # Keep the linked routing marker and every unrelated byte unchanged.",
        "stageao_package.py")
    s = replace_exact(s,
        " else:fail(linked_app.count(OLD_PRODUCT.encode())==2,'expected exactly two compiled identity captions')",
        " else:fail(linked_app.count(OLD_PRODUCT.encode())==2 and b'FM-1_793' not in linked_app,\n"
        "           'expected exactly two compiled FM-1_994 identity captions, no FM-1_793')",
        "stageao_package.py")
    return s

def test_fix(s):
    s = replace_exact(s,
        "# Fixture preserves the linked-stage size and exactly two product IDs.",
        "# Fixture preserves the linked-stage size and exactly two FM-1_994 compiled captions.",
        "stageao_selftest.py")
    s = replace_exact(s,
        "fw,report=p.package(base,bytes(app),sample,allow_fixture=True)",
        "# The pinned Beta905 compiler output contains exactly two FM-1_994 captions.\n"
        "# This is the source linker identity, NOT the final packaged FM-1_793 identity.\n"
        "compiled=z.read('bboy_beta43.bin')\n"
        "assert compiled.count(b'FM-1_994')==2 and compiled.count(b'FM-1_793')==0\n"
        "assert app.count(b'FM-1_994')==2 and app.count(b'FM-1_793')==0\n"
        "fw,report=p.package(base,bytes(app),sample,allow_fixture=True)",
        "stageao_selftest.py")
    s = replace_exact(s,
        "print('STAGE AO HOST PACKAGING: PASS (JLFS/UFW, sample XIP, CRC isolation, negative controls)')",
        "print('STAGE AO HOST PACKAGING: PASS (compiler identity 994 -> package 794, JLFS/UFW, sample XIP, CRC isolation, negative controls)')",
        "stageao_selftest.py")
    return s

PATCHES = {"stageao_build.py": build_fix,
           "stageao_package.py": package_fix,
           "stageao_selftest.py": test_fix}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', default='.', type=Path)
    args = ap.parse_args()
    root = args.repo.resolve()
    paths = {n:root/'scripts'/n for n in PATCHES}
    expected = {}
    for name,path in paths.items():
        if not path.is_file():
            raise SystemExit('STOP: Missing original Stage AO script: '+str(path))
        raw=path.read_bytes()
        if sha(raw)!=ORIGINAL[name]:
            raise SystemExit('STOP: Original Stage AO script does not match pinned version: '+name+'; no files changed')
        patched=PATCHES[name](raw.decode('utf-8'))
        compile(patched,str(path),'exec')
        expected[name]=patched.encode('utf-8')
    # All source and syntax checks must pass BEFORE changing any file.
    # Keep recoverable originals under the existing build directory.
    backup=root/'hardware'/'ac791n'/'build'/'stageao_link'/'fix1_originals'
    backup.mkdir(parents=True, exist_ok=True)
    for name,path in paths.items():
        original=path.read_bytes()
        (backup/name).write_bytes(original)
        fd,tmp=tempfile.mkstemp(dir=str(path.parent),prefix='.'+name+'.fix1.')
        try:
            with os.fdopen(fd,'wb') as stream:stream.write(expected[name])
            os.replace(tmp,path)
        finally:
            if os.path.exists(tmp):os.unlink(tmp)
        print('FIXED:',name,'sha256',sha(path.read_bytes()))
    print('STAGE AO FIX1: SCRIPT PATCH PASS; no NOR/USB I/O and no firmware flash')
    print('NEXT: bash scripts/run-stageao-macos.sh')

if __name__=='__main__':
    main()
