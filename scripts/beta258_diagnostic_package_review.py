#!/usr/bin/env python3
"""B258 exact B257.2 diagnostic package review, no device access."""
import argparse,json,zipfile,tempfile,os
from pathlib import Path
from beta2541_exact_relocation_review import review,sha,need,PARENT,CANDIDATE,PARENT_SHA,CANDIDATE_SHA
from beta2571_isolated_diagnostic_review import parent_image
from beta253_lifecycle_emulator import sections
import stageaz_fwsc as fw
ROOT=Path(__file__).resolve().parents[1]
BUILD=ROOT/'hardware/ac791n/build'
DIAG='B2572_FM846_ISOLATED_DIAGNOSTIC_REVIEW_ONLY.zip'
DIAG_SHA='28af58432ff05d9ffc122c648daaf070b85c2193adb41b48d854298bc237bfdd'
FM846='FM846_Beta243_FILTER_CHARACTERS_REVIEW_ONLY_DO_NOT_FLASH.fwsc'
FM846_SHA='339d69a4aec6f7289fc2e6b972992126dee4a85f3f63aa9f010e932a48922136'
FM846_ZIP_SHA='00bfec3a170734110ef423012f163de68d1eceadc991185c773a6c23b505ac48'
APP,BANK,END,CFG=0x4120,0x5a000,0x92000,0x920dc
OLD='FM-1_846'
NEW='FM-1_847'
def locate(explicit,name,digest,prefix):
    paths=[explicit] if explicit else list(BUILD.glob(prefix+'/'+name))+list((Path.home()/'Downloads').glob(name.removesuffix('.zip')+'*.zip'))
    for p in paths:
        if p.is_file() and not p.is_symlink() and sha(p.read_bytes())==digest:return p
    raise ValueError('exact input missing: '+name)
def find_package(explicit):
    paths=[explicit] if explicit else list(BUILD.rglob('*243*.zip'))+list(BUILD.rglob(FM846))+list((Path.home()/'Downloads').glob('*846*'))
    for path in paths:
        if not path.is_file() or path.is_symlink() or path.stat().st_size>20000000:continue
        raw=path.read_bytes()
        if sha(raw)==FM846_SHA:return raw
        if sha(raw)==FM846_ZIP_SHA:
            with zipfile.ZipFile(path) as z:
                need(z.testzip() is None,'FM846 ZIP CRC')
                raw=z.read(FM846);need(sha(raw)==FM846_SHA,'FM846 member pin');return raw
    raise ValueError('exact FM846 package missing; use --fm846 with original ZIP or FWSC')
def reconstruct(parent,candidate,diagnostic):
    need(review(parent,candidate)['native_layout_review_pass'],'B254.1 acceptance')
    with zipfile.ZipFile(candidate) as z,zipfile.ZipFile(diagnostic) as d:
        need(d.testzip() is None and sha(diagnostic.read_bytes())==DIAG_SHA,'diagnostic evidence pin')
        r=json.loads(d.read('receipt.json'))
        need(r['guards_pass'] and not r['flash_approved'] and not r['physical_start_reachable'],'diagnostic receipt')
        raw=z.read('B254_FULL_LINK_REVIEW_ONLY.elf')
        # B257.1 parent_image includes obsolete P33 aliases but still validates
        # exact unchanged parent; no use of those aliases in the B257.2 code.
        image,geo,sy=parent_image(raw,z.read('symbols.txt').decode())
        elf=d.read('B2572_ISOLATED_DIAGNOSTIC_REVIEW_ONLY.elf')
        need(sha(elf)=='c807d18078e18250621577d038fc1d18540da81f394bccb10fffea01bd1db548','diagnostic ELF')
        text=sections(elf)['.text']
        need(len(text)==1188 and sha(text)=='3f51a0b4988e968783f5109bf8de00b403802e0158a999fb16ddab813b54ece5','diagnostic text')
    at=0x0201cb64-0x02000120
    need(image[at:at+4]==bytes.fromhex('bfea8bc2'),'hook original')
    linked=image[:at]+bytes.fromhex('80ea64a1')+image[at+4:]+b'\xff'*4+text
    need(len(linked)==201140 and sha(linked)=='47795ae2d830ac6f1ed9815b79f55483dd16b88489cac61993f7ea40948e88eb','exact composite')
    return linked
def layout(plain):
    rows=[fw.jlfs(plain,i) for i in range(0x4000,0x40e0,32)]
    need(rows[1]['name']=='app.bin' and rows[1]['offset']==0x120 and rows[1]['length']==CFG-APP,'app geometry')
    need(rows[2]['name']=='cfg_tool.bin' and rows[2]['offset']==CFG-0x4000 and rows[2]['length']==383,'cfg geometry')
    need(rows[3]['name']=='VM' and rows[3]['offset']==0x93000 and rows[3]['length']==0x56000,'VM geometry')
    need(fw.crc(plain[APP:CFG])==rows[1]['data_crc'] and fw.crc(plain[0x4020:CFG+383])==rows[0]['data_crc'],'JLFS data CRC')
    return rows
def package(previous,linked):
    logical,parts=fw.parse(previous,OLD);plain=fw.decrypt_flash(parts[0]['raw']);before=layout(plain)
    old=plain[APP:APP+179072]
    need(old.count(OLD.encode())==2 and sha(old.replace(OLD.encode(),b'FM-1_994'))=='67ca6fa8a3bbf8270597d29d30db3e81a8d84ed9750c26e83ae104fe99656064','FM846 app ancestry')
    need(plain[APP+179072:BANK]==b'\xff'*(BANK-APP-179072),'parent padding')
    need(linked.count(b'FM-1_994')==2 and NEW.encode() not in linked,'identity sites')
    need(BANK-APP-len(linked)==150828,'gap')
    code=linked.replace(b'FM-1_994',NEW.encode())
    out=bytearray(plain);out[APP:BANK]=code+b'\xff'*(BANK-APP-len(code))
    fw.set_jlfs_crc(out,0x4020,out[APP:CFG]);fw.set_jlfs_crc(out,0x4000,out[0x4020:CFG+383])
    after=layout(out)
    need(all(all(a[k]==b[k] for k in ('name','offset','length','attr')) for a,b in zip(before,after)),'descriptor drift')
    need(all(a==b or APP<=i<BANK or 0x4000<=i<0x4004 or 0x4020<=i<0x4024 for i,(a,b) in enumerate(zip(plain,out))),'unexpected flash delta')
    encoded=fw.encrypt_flash(out)
    need(encoded[:0x4000]==parts[0]['raw'][:0x4000] and encoded[BANK:]==parts[0]['raw'][BANK:],'protected encrypted bytes')
    target=fw.rewrap(previous,logical,encoded,NEW)
    _,items=fw.parse(target,NEW)
    recovered=fw.decrypt_flash(items[0]['raw']);layout(recovered)
    need(recovered==out and len(target)==len(previous) and items[1:]==parts[1:],'UFW roundtrip')
    need(recovered[APP:APP+len(code)].replace(NEW.encode(),b'FM-1_994')==linked,'exact application')
    return target,dict(candidate_sha256=sha(target),rollback_sha256=sha(previous),identity=NEW,linked_sha256=sha(linked),app_bytes=len(linked),app_gap_bytes=150828,embedded_bank_sha256=sha(plain[BANK:END]),encrypted_bank_sha256=sha(encoded[BANK:END]),protected_boot_bank_cfg_tail_and_seven_ufw_members_exact=True,layout_and_crc_pass=True)
def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--package-review-only',action='store_true',required=True)
    for n in ('parent','candidate','diagnostic','fm846'):ap.add_argument('--'+n,type=Path)
    a=ap.parse_args();BUILD.mkdir(parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix='B258_PACKAGE_REVIEW_',dir=BUILD))
    report=dict(guards_pass=False,flash_approved=False,device_access=False,physical_start_reachable=False,physical_power_proven=False,physical_boot_proven=False,live_project_preservation_proven=False)
    payload={}
    try:
        parent=locate(a.parent,PARENT,PARENT_SHA,'B252_FM846_LAYOUT_REVIEW_*')
        candidate=locate(a.candidate,CANDIDATE,CANDIDATE_SHA,'B254_FM846_STORAGE_REVIEW_*')
        diagnostic=locate(a.diagnostic,DIAG,DIAG_SHA,'B2572_ISOLATED_DIAGNOSTIC_*')
        linked=reconstruct(parent,candidate,diagnostic)
        report['exact_composite_reconstructed']=True
        previous=find_package(a.fm846)
        target,details=package(previous,linked)
        report.update(details,guards_pass=True,status='PACKAGED REVIEW ONLY - DO NOT FLASH',diagnostic_zip_sha256=DIAG_SHA)
        payload={'FM847_Beta258_POWER_DIAGNOSTIC_REVIEW_ONLY_DO_NOT_FLASH.fwsc':target,'FM846_EXACT_ROLLBACK.fwsc':previous}
    except (OSError,ValueError,RuntimeError,KeyError,zipfile.BadZipFile) as e:report['status']='STOP: '+str(e)
    payload['receipt.json']=(json.dumps(report,indent=2)+'\n').encode()
    bundle=out/'B258_FM847_DIAGNOSTIC_PACKAGE_REVIEW_ONLY.zip'
    with zipfile.ZipFile(bundle,'x',zipfile.ZIP_DEFLATED) as z:
        for n,v in payload.items():z.writestr(n,v)
    with zipfile.ZipFile(bundle) as z:need(z.testzip() is None and all(z.read(n)==v for n,v in payload.items()),'output ZIP verification')
    print(json.dumps(report,indent=2));print('UPLOAD:',bundle);print('DO NOT FLASH / NO DEVICE ACCESS')
    return int(not report['guards_pass'])
if __name__=='__main__':raise SystemExit(main())
