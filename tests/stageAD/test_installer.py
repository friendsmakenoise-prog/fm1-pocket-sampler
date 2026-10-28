"""No real user app touched: exercise installer cloning with reconstructed pinned 0.14.36."""
import tempfile,subprocess,sys,plistlib,zlib,hashlib
from pathlib import Path
src = Path(__file__).resolve().parent / 'fixtures'
script=Path(__file__).resolve().parents[2]/'scripts/install-companion-crate-receipt-v1437.py'
with tempfile.TemporaryDirectory(prefix='fm791-installed-clone-') as tmp:
 root=Path(tmp)
 old=root/'Source.app';rt=old/'Contents/Resources/CompanionRuntime';rt.mkdir(parents=True)
 main=zlib.decompress((src/'v1435_main.py.zlib').read_bytes()).decode()
 main=main.replace("root.title('B-BOY // THE CRATE · Companion 0.14.35 · FM-1_790')",
                   "root.title('B-BOY // THE CRATE · Companion 0.14.36 · FM-1_790')")
 (rt/'bboy_companion.py').write_text(main)
 for f in ['bboy_crate.py','bboy_devicelink.py','bboy_assetproto.py','bboy_transferlab.py']:
  (rt/f).write_bytes((src/f).read_bytes())
 (rt/'bboy_usb.py').write_bytes((src/'bboy_usb.py').read_bytes())
 with (old/'Contents/Info.plist').open('wb') as f:plistlib.dump({'CFBundleIdentifier':'org.example.testfixture','CFBundleName':'Crate'},f)
 dest=root/'New.app'
 for mode in ('--check','--install'):
  result=subprocess.run([sys.executable,str(script),mode,'--source-app',str(old),'--destination-app',str(dest)],capture_output=True,text=True)
  if result.returncode:print(result.stdout,result.stderr);raise SystemExit('Installer fixture failed: '+mode)
 assert old.is_dir() and dest.is_dir()
 assert (dest/'Contents/Resources/CompanionRuntime/bboy_live_rehearsal.py').is_file()
 assert '0.14.36' in (rt/'bboy_companion.py').read_text()
 assert '0.14.37' in (dest/'Contents/Resources/CompanionRuntime/bboy_companion.py').read_text()
 with (dest/'Contents/Info.plist').open('rb') as f:info=plistlib.load(f)
 assert info['CFBundleIdentifier']=='org.example.testfixture.receipt1437'
 print('PASS: pinned 0.14.36 installer clone, original untouched, unique 0.14.37 app')
