#!/usr/bin/env python3
"""Stage AG — verified ROM audio extraction, Companion local vault and sector audit."""
import argparse,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'companion'))
import bboy_phrase_vault as v

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    sub=ap.add_subparsers(dest='command',required=True)
    au=sub.add_parser('audit',help='Read-only exact flash-sector map')
    au.add_argument('--bundle',type=Path,required=True)
    au.add_argument('--report',type=Path)
    back=sub.add_parser('backup',help='Create verified local audio vault; optionally attach exported project')
    back.add_argument('--bundle',type=Path,required=True)
    back.add_argument('--out',type=Path,required=True)
    back.add_argument('--project',type=Path,help='existing Companion-exported project file, not silently read from hardware')
    ck=sub.add_parser('verify',help='Verify all audio/project backup checksums')
    ck.add_argument('--vault',type=Path,required=True)
    res=sub.add_parser('restore-local',help='Restore files to a new folder on this Mac ONLY')
    res.add_argument('--vault',type=Path,required=True)
    res.add_argument('--directory',type=Path,required=True)
    a=ap.parse_args()
    try:
        if a.command=='audit':
            rec=v.load_review_bundle(a.bundle);s=v.formatted_geometry(rec)
            print(s)
            if a.report:
                require=a.report.expanduser()
                if require.exists():raise ValueError('Audit report already exists, refusing overwrite')
                require.write_text(s)
                print('READ-ONLY REPORT:',require)
        elif a.command=='backup':
            rec=v.load_review_bundle(a.bundle)
            m=v.create_vault(rec,a.out,a.project)
            print('LOCAL AUDIO VAULT CREATED:',a.out.expanduser())
            print('PINNED AUDIO: A/B/C, 3 x 76,800 bytes, SHA256',m['sample_bank_sha256'])
            print('PROJECT EXPORT ATTACHED:',m['project_export_attached'])
            print('WARNING: not verified as a live current-device project; cannot be loaded directly by existing Companion.')
            print('NO MIDI, FLASH OR DEVICE ACTIONS.')
        elif a.command=='verify':
            m=v.verify_vault(a.vault)
            print('PASS: three audio SHA256 digests and entire bank; project:', bool(m['project']))
        else:
            m=v.restore_local(a.vault,a.directory)
            print('LOCAL FILES RESTORED:',a.directory,'; project attached:',bool(m['project']))
    except (ValueError,OSError,KeyError,IndexError) as e:
        print(str(e),file=sys.stderr)
        raise SystemExit(2)

if __name__=='__main__':main()
