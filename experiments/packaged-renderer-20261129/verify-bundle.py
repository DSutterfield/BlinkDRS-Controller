from pathlib import Path
import json,hashlib,zipfile
P=Path(__file__).resolve().parent;R=Path('C:/Users/DanSu/source/repos/BlinkDRS-Controller');W=Path('C:/Users/DanSu/source/repos/BlinkDRS/bin/Release/net10.0-windows');sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();m=json.loads((P/'manifest.json').read_text());wm=json.loads((P/'windows-manifest.json').read_text())
for n,h in m.items():assert sha(P/'source'/n)==h==sha(R/n),n
for n,h in wm.items():assert sha(P/'windows'/n)==h==sha(W/n),n
with zipfile.ZipFile(P/'bundle.zip')as z:
 for n,h in m.items():assert hashlib.sha256(z.read('source/'+n)).hexdigest()==h,n
out=dict(passed=True,source_pins=len(m),windows_files=len(wm),source_matches_repository_and_bundle=True,windows_matches_installed_package=True);(P/'evidence/bundle-verification.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
