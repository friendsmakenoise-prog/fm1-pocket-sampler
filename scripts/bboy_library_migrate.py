#!/usr/bin/env python3
"""Non-destructive B-Boy library migration. Dry run unless --copy is supplied.
Preserves each old tree intact; indexes exact duplicates by SHA-256, never deletes.
"""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import tempfile
import zipfile

DEFAULT_ROOTS = (Path.home()/"Documents/B-Boy Backups",
                 Path.home()/"Documents/FM1 B-Boy")
DEFAULT_DEST = Path.home()/"Documents/B-Boy Library"
CATEGORIES = ("Projects", "Samples", "Drum Kits", "Synth Banks", "Backups",
              "Firmware", "Legacy Imports")
def hash_file(path):
    before=path.stat(follow_symlinks=False)
    if not stat.S_ISREG(before.st_mode):raise ValueError(f"Not an ordinary file: {path}")
    with path.open("rb") as f:
        digest=hashlib.file_digest(f,"sha256").hexdigest() if hasattr(hashlib,"file_digest") else stream_hash(f)
    after=path.stat(follow_symlinks=False)
    if (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns):
        raise ValueError(f"File changed during scan: {path}")
    return digest,before.st_size
def stream_hash(f):
    h=hashlib.sha256()
    for block in iter(lambda:f.read(1024*1024),b""):h.update(block)
    return h.hexdigest()
def project_type(path):
    # Classification only, not musical-state or firmware validation.
    try:
        with zipfile.ZipFile(path) as z:
            names=z.namelist()
            if names.count("manifest.json")!=1:return "Unrecognised"
            info=z.getinfo("manifest.json")
            if info.file_size>100000:return "Unrecognised"
            data=json.loads(z.read(info))
            return {"BBOY_PROJECT_V1":"Song","BBOY_PROJECT_V2":"Complete"}.get(data.get("format"),"Unrecognised")
    except (OSError,ValueError,TypeError,AttributeError,RuntimeError,zipfile.BadZipFile):return "Unrecognised"
def safe_name(s):
    return "".join(c if c.isalnum() or c in " -_." else "_" for c in s).strip(" .")[:80] or "Untitled"
def scan(roots,dest):
    dest=Path(dest).expanduser()
    roots=[Path(p).expanduser() for p in roots]
    if not roots:raise ValueError("No source folders")
    for p in roots:
        if p.is_symlink() or not p.is_dir():raise ValueError(f"Missing/unsafe root: {p}")
    roots=[p.resolve() for p in roots];d=dest.resolve()
    for i,p in enumerate(roots):
        if p==d or p in d.parents or d in p.parents:raise ValueError("Library must be outside all source trees")
        if any(p==q or p in q.parents or q in p.parents for q in roots[:i]):raise ValueError("Source folders overlap")
    rows=[];skipped=[];dirs=[]
    def walk_error(exc):raise exc
    for i,root in enumerate(roots,1):
        label=f"{i:02d} - {safe_name(root.name)}"
        for folder,sub,fn in os.walk(root,followlinks=False,onerror=walk_error):
            folder=Path(folder)
            dirs.append(str(Path(label)/folder.relative_to(root)))
            for name in sorted(sub):
                p=folder/name
                if p.is_symlink():
                    skipped.append({"path":str(p),"reason":"symlink directory"});sub.remove(name)
            sub.sort()
            for name in sorted(fn):
                p=folder/name
                if p.is_symlink() or not p.is_file():
                    skipped.append({"path":str(p),"reason":"symlink or non-regular file"});continue
                sha,size=hash_file(p)
                row={"source":str(p),"relative":str(Path(label)/p.relative_to(root)),"sha256":sha,"bytes":size}
                if p.suffix.lower()==".bboyproj":row["project_type"]=project_type(p)
                rows.append(row)
    groups=defaultdict(list)
    for row in rows:groups[row["sha256"]].append(row["relative"])
    return {"schema":"BBOY_LIBRARY_MIGRATION_V1","sources":list(map(str,roots)),
            "destination":str(d),"files":rows,"directories":dirs,"skipped":skipped,
            "duplicates":[{"sha256":sha,"paths":paths} for sha,paths in sorted(groups.items()) if len(paths)>1],
            "total_bytes":sum(r["bytes"] for r in rows),
            "unique_bytes":sum(next(r["bytes"] for r in rows if r["sha256"]==sha) for sha in groups),
            "deletion_authorized":False}
def copy_verified(source,target,row):
    if source.is_symlink():raise ValueError(f"Source became symlink: {source}")
    with source.open("rb") as inp,target.open("xb") as out:
        shutil.copyfileobj(inp,out,1024*1024);out.flush();os.fsync(out.fileno())
    if hash_file(target)!=(row["sha256"],row["bytes"]) or hash_file(source)!=(row["sha256"],row["bytes"]):
        raise ValueError(f"Copy verification failed: {source}")
def migrate(plan):
    dest=Path(plan["destination"])
    if dest.exists() or dest.is_symlink():raise FileExistsError("Choose a new, empty-by-creation library path")
    if not dest.parent.is_dir():raise ValueError("Library parent folder missing")
    # Stage in destination filesystem; preserve originals on any error.
    with tempfile.TemporaryDirectory(prefix=".bboy-library-",dir=dest.parent) as tmp:
        stage=Path(tmp)/"library";stage.mkdir()
        for name in CATEGORIES:(stage/name).mkdir()
        for name in plan["directories"]:(stage/"Legacy Imports"/name).mkdir(parents=True,exist_ok=True)
        seen=set();catalog=[]
        for row in plan["files"]:
            original=Path(row["source"]);target=stage/"Legacy Imports"/row["relative"]
            copy_verified(original,target,row)
            # Only self-contained known archive types get a top-level convenience copy.
            # Raw bank components remain in their intact historical directories.
            typ=row.get("project_type")
            category=("Projects" if typ in ("Complete","Song") else
                      "Drum Kits" if original.suffix.lower()==".bbdk" else
                      "Firmware" if original.suffix.lower()==".fwsc" else None)
            key=(category,row["sha256"])
            if category and key not in seen:
                seen.add(key)
                stem=safe_name(original.stem)
                name=f"{stem} - {typ+' - ' if category=='Projects' else ''}{row['sha256'][:16]}{original.suffix.lower()}"
                view=stage/category/name
                copy_verified(target,view,row)
                catalog.append({"path":str(view.relative_to(stage)),"sha256":row["sha256"],"source":row["relative"]})
        report={**plan,"created_utc":datetime.now(timezone.utc).isoformat(),
                "catalog":catalog,"copy_hashes_verified":True,"archive_semantics_verified":False,
                "originals_retained":True}
        (stage/"library-index.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
        # Ensure no existing destination is modified (mkdir is atomic no-replace).
        dest.mkdir()
        try:
            for child in stage.iterdir():os.rename(child,dest/child.name)
        except Exception:
            raise RuntimeError(f"Publication interrupted; originals untouched. Inspect partial library: {dest}")
    return dest
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",action="append",type=Path,help="Repeat for each old backup root")
    p.add_argument("--library",type=Path,default=DEFAULT_DEST)
    p.add_argument("--copy",action="store_true",help="Create a new library; never remove originals")
    args=p.parse_args(argv)
    roots=args.source or [p for p in DEFAULT_ROOTS if p.is_dir()]
    try:
        plan=scan(roots,args.library)
        print("Sources:",*plan["sources"],sep="\n  ")
        print(f'{len(plan["files"])} files; {plan["total_bytes"]:,} bytes; {len(plan["duplicates"])} exact duplicate groups')
        print(f'{len(plan["skipped"])} symlinks/non-regular entries excluded.')
        for item in plan["skipped"]:print("SKIPPED:",item["path"],item["reason"])
        if args.copy:
            print("Library:",migrate(plan))
            print("PASS copy hashes checked; original folders unchanged. See library-index.json.")
        else:
            print("DRY RUN ONLY. Add --copy to create the library. No files changed.")
        return 0
    except (OSError,ValueError,RuntimeError) as e:
        print("STOP:",e);return 1
if __name__=="__main__":raise SystemExit(main())
