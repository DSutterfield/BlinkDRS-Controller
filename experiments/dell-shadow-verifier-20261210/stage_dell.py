from pathlib import Path
import json,hashlib,shutil,ast,time
P=Path(__file__).resolve().parent;D=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellAnalyzer');R=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellBenchmark\runtime');T=R.parent/'shadow-verifier-20261210';SH=Path(r'\\DRS01_SVR\Users\DanSu\Documents\SharedFiles\Dell-Shadow-Verifier-20261210')
def sha(path):
 h=hashlib.sha256()
 with path.open('rb')as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
assert json.loads((P/'collected-ready.json').read_text())['passed'];assert not T.exists()and not SH.exists();T.mkdir();SH.mkdir()
cfg=json.loads((D/'config.json').read_text());expected=dict(source=cfg['source_sha256'],renderer_sha256=sha(R/'ffmpeg/ffmpeg.exe'));assert len(expected['source'])==172 and all(sha(R/'source'/n)==h for n,h in expected['source'].items());(P/'expected-runtime.json').write_text(json.dumps(expected,indent=2))
names=['dell_parent.py','comparison_case.py','private_job.py','shadow_comparison.py','test_shadow_reporting.py','route-flags.json','cases.json','expected-runtime.json']
for n in names:
 if n.endswith('.py'):ast.parse((P/n).read_text())
 shutil.copyfile(P/n,T/n)
shutil.copytree(P/'fixture',T/'fixture')
pins={n:sha(P/n)for n in names};pins.update({'fixture/'+n:h for n,h in json.loads((P/'fixture-hashes.json').read_text()).items()});(P/'package-hashes.json').write_text(json.dumps(pins,indent=2));shutil.copyfile(P/'package-hashes.json',T/'package-hashes.json');assert all(sha(T/n)==h for n,h in pins.items())
launcher={n:sha(T/n)for n in('dell_parent.py','private_job.py','package-hashes.json')};(P/'launcher-hashes.json').write_text(json.dumps(launcher,indent=2))
for n in('Start-Dell-Shadow-Verifier.cmd','Start-Dell-Shadow-Verifier.ps1','launcher-hashes.json'):shutil.copyfile(P/n,SH/n)
(P/'dell-staged.json').write_text(json.dumps(dict(passed=True,files=len(pins),root=str(T),launcher=str(SH/'Start-Dell-Shadow-Verifier.cmd'),utc=time.time()),indent=2));print('Sealed Dell shadow package staged and verified; no production source/config changed',flush=True)
