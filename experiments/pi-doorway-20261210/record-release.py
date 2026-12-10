"""Record deployed wrapper bytes and sanitized qualification; no machine config."""
from pathlib import Path
import json,hashlib,shutil,copy
P=Path(__file__).resolve().parent;R=Path('C:/Users/DanSu/source/repos/BlinkDRS-Controller');TD=R/'tools/dell-analyzer';D=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellAnalyzer')
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(b):return hashlib.sha256(b).hexdigest()
q=read(P/'qualification.json');a=read(P/'live-analysis.json');ready=read(P/'dell-ready-proof.json')
assert q['passed']and a['passed']and ready['passed']and a['actual_claim_commit_overlap']
assert sha((D/'analyzer_wrapper.py').read_bytes())==q['wrapper_sha256']
old=read(TD/'expected-config.json');expected=read(D/'expected-config.json')
assert expected==dict(old,overlap_claim_preparation=True),'Unexpected recognition configuration change'
for n in('analyzer_wrapper.py','expected-config.json','package-hashes.json'):
 b=(D/n).read_bytes()
 if n=='analyzer_wrapper.py':b=b.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')
 (TD/n).write_bytes(b)
test=(P/'test_claim_overlap.py').read_text()
test=test.replace("R=Path('C:/Users/DanSu/source/repos/BlinkDRS-Controller')","R=Path(__file__).resolve().parents[3]")
test=test.replace("shutil.copyfile(P/'analyzer_wrapper.py',root/'analyzer_wrapper.py')","shutil.copyfile(P.parent/'analyzer_wrapper.py',root/'analyzer_wrapper.py')")
(TD/'tests/test_claim_overlap.py').write_text(test,encoding='utf-8',newline='\n')
E=R/'experiments/pi-doorway-20261210';E.mkdir(exist_ok=True)
for n in('test_queue_overlap.py','export_probe.py','observe_export.py','live-observer.py','deploy.py','qualification.json','resource-summary.json','record-release.py','analyze-live.py','collect-live.sh','report.py','scoring-fences-tests.txt'):
 shutil.copyfile(P/n,E/n)
test=(E/'test_queue_overlap.py').read_text().replace("'C:/Users/DanSu/source/repos/BlinkDRS-Controller'","str(Path(__file__).resolve().parents[2])")
(E/'test_queue_overlap.py').write_text(test,encoding='utf-8',newline='\n')
(E/'results.json').write_text(json.dumps(a,indent=2),encoding='utf-8')
files={};m=read(D/'package-hashes.json')
for n in list(m['files'])+['package-hashes.json']:
 b=(D/n).read_bytes();assert b.replace(b'\r\n',b'\n')==(TD/n).read_bytes().replace(b'\r\n',b'\n'),n
 crlf=[i for i,l in enumerate(b.split(b'\n')[:-1])if l.endswith(b'\r')]
 entry=dict(sha256=sha(b),line_endings='lf'if not crlf else'crlf'if len(crlf)==b.count(b'\n')else'mixed')
 if entry['line_endings']=='mixed':entry['crlf_lines']=crlf
 files[n]=entry
DD=R/'deployments/2026-12-10';DD.mkdir(exist_ok=True)
(DD/'dell-package-runtime.json').write_text(json.dumps(dict(schema_version=1,source_directory='tools/dell-analyzer',wrapper_version='1.1.7',monitor_version='1.1.2',transport_version='1.1.6',controller_version='1.2.139',date_updated='2026-12-10',files=files),indent=2),encoding='utf-8')
shutil.copyfile(P/'RESULTS.txt',E/'RESULTS.txt');shutil.copyfile(P/'RESULTS.txt',R/'Notes/Pi-Doorway-2026-12-10.txt')
print('Recorded wrapper, tests, sanitized evidence and13file deployment inventory')
