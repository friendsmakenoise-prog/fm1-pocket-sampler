# B279 GitHub source housekeeping

The nine reviewed source-patch bundles B261, B263, B265, B267, B269, B271, B275 R1, B276 and B278 R3 left untracked sources in the Mac working tree. The previous GitHub commits held status audits but not these patch sources.

Run from the feature branch:

```bash
git pull --ff-only origin feature/fm831-gates-stretch-209
python3 scripts/beta279_commit_review_sources.py
python3 scripts/beta279_commit_review_sources.py --push
git status --short
```

The first invocation is a dry-run. The second stages, commits and pushes exactly 39 SHA-256 pinned UTF-8 source/docs files, if none differ from the reviewed ZIPs; it requires a clean tracked working tree/index and the expected origin and branch, and does not force push. B275/B276/B278 fixture ZIPs are ignored locally and excluded. A STOP is deliberate: inspect unexpected local edits rather than overwriting them. This tool cannot automatically run on your Mac; confirm the push output before claiming source synchronization is complete.

The review artifacts and firmware remain local (not committed). Review-only scripts may require the fixture ZIPs to execute on the Mac. No target firmware code or flash image is changed by B279.
