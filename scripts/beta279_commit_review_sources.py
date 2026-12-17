#!/usr/bin/env python3
"""B279 source-only review archive: stage and push exactly pinned B261-B278 sources.

No firmware or test fixture ZIPs are staged; no force pushes or branch resets.
The operator must explicitly pass --push to write to GitHub.
"""
from __future__ import annotations
import argparse
import hashlib
from pathlib import Path
import subprocess
import sys

REPOSITORY = "friendsmakenoise-prog/fm1-pocket-sampler"
BRANCH = "feature/fm831-gates-stretch-209"
# SHA-256 hashes from reviewed native-patch ZIPs, latest corrected R1/R3.
PINNED = {
    "docs/BETA261_LIVE_CORE_REVIEW.md": "95227ce973f31b0a1d760fa8ad7654fff69951027080ed2cef0a1552f9cf1d97",
    "docs/BETA263_DEFERRED_CORE_REVIEW.md": "436d8495d60ccdfe7fd608dd582597fee2dcc1cc221b730c70a5e440bc4253ed",
    "docs/BETA265_AUTO_CORE_REVIEW.md": "15dd4cf0e84b0ff36bc867121cbcdfed93efe23fcb46075ef3b5c859777dc7c0",
    "docs/BETA267_FX_INSERT_REVIEW.md": "e0c10650a79d7b5619b66cfaa098fa62a7d52ec94b413a3e946700e7bf22622e",
    "docs/BETA269_FILTER_PROFILE_REVIEW.md": "189432535bd8dc009158e05caf72b64a668d1da67eda33e6502d0929256032cb",
    "docs/BETA271_RESONANT_FAST_REVIEW.md": "c9fe82bed8083ead39aaa73eee0f516a65d3a70d4f8143ad7f2b4d30bc3537b9",
    "docs/BETA275_DUAL_CORE_DRUM_NATIVE_REVIEW.md": "b5319b982ae905e71a4a9174a8217725188102597f9ff24c3465764371a35489",
    "docs/BETA276_FM854_DUAL_CORE_DRUM_REBASE_REVIEW.md": "899f04fa8d5da9d03ff1d96dc49a2c73eee24862a9e067b95c6af1080ab0d9fa",
    "docs/BETA278_FM855_CORE_DRUM_EMULATOR_REVIEW.md": "fe5a370bb0568cc0015e00e9a3b85716cb3bc74d26b8aea6d58ba07a7dba2497",
    "scripts/b261_gate_host.c": "9ab04b4ea815a670ac94df6e4cec6364dd2912e9fdebf92bde12d50b438a0e8b",
    "scripts/b261_gate.h": "2faefcbcf9baf3acdc8061d1d0541d5aa8682d38cc9350febfa82d75e28f5a0a",
    "scripts/b261_live.c": "eaeb7172ce5174e13cb6429c0d50bf7ba0c00d436aeef832869d63a94bdac0cb",
    "scripts/b263_gate_host.c": "33006e3c9bc980d862ff614390ff8a543c6e3e9a391664c332598da60e56cb73",
    "scripts/b263_gate.h": "e7ea579608b09968e787df699f9372af8cce4b433d98760f9373741a58d07267",
    "scripts/b263_live.c": "279154b08450a58cfd0e0568bdfdc14bf17d24b9b039f6c4a7d6d5f95b4271e4",
    "scripts/b265_live.c": "56fa9209cd52f8e1d7e7615d6df35e31970b7a5c45f8293e552958cc786ad3bf",
    "scripts/b265_policy_host.c": "c1a73ff91533f0f70f7ecf65544229f1d8b277be763d79e336a98338b545d735",
    "scripts/b265_policy.h": "9f941e44b1869c50759a7cefdd3633eccead73733a372abe1ed50a2ea2d74134",
    "scripts/b267_fx_generate.py": "8129ba081e7f284bddf9df597070ad769e7abcd6a9e3185a15db1676f4a95dd2",
    "scripts/b267_fx_host.c": "41732b5f7829e10661fd473327d7b2b3ff6981e36d9e81b31913b435c009a9d4",
    "scripts/b269_profile_host.c": "af2eb939556072cd38767a614cede96444986fbd5677778f5b4498479ed7ba91",
    "scripts/b269_profile.c": "e1ec35792018e88d7926494b7fd2cc1a6f264cccffd635383cc1b264a1218956",
    "scripts/b269_profile.h": "e815d53bbedbf271e06f6cc6b2bd6f509f20b5b61a1ef0eadd282574ae63a6e9",
    "scripts/b271_fast_host.c": "24b368d9ff72a326f71057956e09b03116ab44aea201098ed1e22ce518066817",
    "scripts/b271_fast.c": "e194e295c391a53d2d21425b3dc37591a4494ba159a0b41cd0ec239640f1de9e",
    "scripts/b271_fast.h": "f0c12fee2522f745e562147ecae5f2f24f0aff209fd588324deb59684fc0f0e1",
    "scripts/b275_host_generate.py": "67e62d51e54d17d41b1d2c7a85e141929e51eb4aaa75fda1ec9a20f06a476d63",
    "scripts/b275_source_edit.py": "276b06316a4f561126e247e37de69bc82da5acf2426c5254b0a981993306b03b",
    "scripts/b275/b274_host.c": "1449365c41cb4126575b179ec7d5af1c58d8f4f5b60b7f268784e29f479d46d1",
    "scripts/b278/b278_stageaz.py": "577ef8994a64b8614344c67b0368cba3758acb9cd09c0432533e1b814e1b2c18",
    "scripts/beta261_live_core_review.py": "e9efc792f2e33280f782b84fd7c09ab432641cf55aa78631122e8e065be4ccb8",
    "scripts/beta263_deferred_core_review.py": "e2fd47c60a4f478d3eb05474f87f2e621c2703d99f0b4e77c4f9849039890855",
    "scripts/beta265_auto_core_review.py": "5c2b56a397713d750565d14a7c4c24677dd3a7159a94c107ed57e5104e287ded",
    "scripts/beta267_fx_insert_review.py": "f5ff20b14df234bdb29268caf552ed14620490dcfa97b099afcef013f7cf0e60",
    "scripts/beta269_filter_profile_review.py": "c4a7128343eb220e974634fa1c08f1c9a0729d2f9e1291aa054e718c7c560b6d",
    "scripts/beta271_resonant_fast_review.py": "ca86942f0d3dc33faab663177775ed6a4a1818b2dd3be728e118613eb71ef55c",
    "scripts/beta275_core_drum_review.py": "1ef529e211457ae0e88f75bcc30e86e4afef28752b7fdca9d8287c02304fa7e9",
    "scripts/beta276_fm854_drum_rebase_review.py": "f9491db647d4857a3291d783f1a4bbff736058b84d8fef584e3d6cfc18f2e626",
    "scripts/beta278_fm855_core_drum_emulator.py": "3bd7eb4ad1dfd8bef13a30b5b92d9b91a48cabd1f83cfac6071e3c60cd565a65",
}

def git(root: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    p = subprocess.run(["git", *args], cwd=root, text=True, capture_output=True)
    if check and p.returncode:
        raise RuntimeError("git " + " ".join(args) + " failed:\n" + p.stdout + p.stderr)
    return p

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--push", action="store_true", help="stage, commit and push pinned sources")
    a = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    if git(root,"rev-parse","--show-toplevel").stdout.strip() != str(root):
        raise RuntimeError("Unexpected Git root")
    if git(root,"branch","--show-current").stdout.strip() != BRANCH:
        raise RuntimeError("STOP: not on the expected feature branch")
    remote = git(root,"remote","get-url","origin").stdout.strip()
    if REPOSITORY not in remote:
        raise RuntimeError("STOP: unexpected GitHub origin: " + remote)
    if git(root,"diff","--quiet",check=False).returncode != 0:
        raise RuntimeError("STOP: tracked files have local edits; review before committing")
    if git(root,"diff","--cached","--quiet",check=False).returncode != 0:
        raise RuntimeError("STOP: index has staged changes; review before committing")
    for path, expected in PINNED.items():
        p = root/path
        if not p.is_file() or p.is_symlink():
            raise RuntimeError("STOP: missing or symlinked review source: " + path)
        actual = hashlib.sha256(p.read_bytes()).hexdigest()
        if actual != expected:
            raise RuntimeError("STOP: differs from reviewed source (not staged): " + path)
        if git(root,"ls-files","--error-unmatch","--",path,check=False).returncode == 0:
            raise RuntimeError("STOP: review source unexpectedly already tracked: " + path)
    print(f"PASS: {len(PINNED)} review source/document files match pinned SHA256")
    print("EXCLUDED: local B275/B276/B278 nested ZIPs, firmware, logs and native review artifacts")
    others = set(git(root,"ls-files","--others","--exclude-standard").stdout.splitlines())
    leftovers = sorted(others-set(PINNED))
    if leftovers:
        print("Additional untracked files left untouched:", *leftovers, sep="\n  ")
    if not a.push:
        print("DRY RUN: pass --push to commit and push these exact files")
        return 0
    git(root,"add","--",*sorted(PINNED))
    staged = set(git(root,"diff","--cached","--name-only").stdout.splitlines())
    if staged != set(PINNED):
        raise RuntimeError("STOP: unexpected Git index contents; review git diff --cached before proceeding")
    git(root,"diff","--cached","--check")
    git(root,"commit","-m","Archive B261-B278 pinned review source and runners (no binaries)")
    print(git(root,"push","origin","HEAD:"+BRANCH).stdout or "Push completed")
    print("PASS: 39 source/document files pushed; binary review fixtures remain local")
    return 0

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError) as e:
        print(str(e),file=sys.stderr)
        raise SystemExit(1)
