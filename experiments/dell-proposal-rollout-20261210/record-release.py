"""Record the actual qualified package, sanitized evidence and byte inventory."""
from pathlib import Path
import json,hashlib,shutil,subprocess,time,difflib
P=Path(__file__).resolve().parent;R=Path('C:/Users/DanSu/source/repos/BlinkDRS-Controller');T=R/'tools/dell-analyzer';D=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellAnalyzer');SH=Path(r'\\DRS01_SVR\Users\DanSu\Documents\SharedFiles\Dell-Analyzer-Service')
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(b):return hashlib.sha256(b).hexdigest()
def prior_bytes(path):
 r=subprocess.run(['git','-C',str(R),'show','HEAD:'+path.relative_to(R).as_posix()],capture_output=True)
 return r.stdout if r.returncode==0 else b''
def source_endings(data,old):
 if not old:return data
 a=old.replace(b'\r\n',b'\n').split(b'\n');b=data.replace(b'\r\n',b'\n').split(b'\n');old_ends=[b'\r\n'if l.endswith(b'\r')else b'\n'for l in old.split(b'\n')[:-1]]
 endings=[b'\r\n'if old.count(b'\r\n')>old.count(b'\n')/2 else b'\n']*(len(b)-1)
 for i,j,n in difflib.SequenceMatcher(a=a,b=b,autojunk=False).get_matching_blocks():
  for k in range(n):
   if i+k<len(old_ends)and j+k<len(endings):endings[j+k]=old_ends[i+k]
 return b''.join(line+endings[i]for i,line in enumerate(b[:-1]))+b[-1]
a=read(P/'live-analysis.json');proof=read(P/'current-proof.json');q=read(P/'qualification.json');assert a['passed']and proof['passed']and q['passed']and a['local_proposal_threads']==2
old=read(T/'expected-config.json');expected=read(D/'expected-config.json');assert expected==dict(old,proposal_ai_threads=2)
m=read(D/'package-hashes.json');assert m['version']=='1.1.8'and len(m['files'])==13
for n,h in m['files'].items():assert sha((D/n).read_bytes())==h and sha((SH/n).read_bytes())==h,n
for n in list(m['files'])+['package-hashes.json','RUNBOOK.txt']:
 b=source_endings((D/n).read_bytes(),prior_bytes(T/n))
 (T/n).write_bytes(b)
test=(P/'test_claim_overlap.py').read_text(encoding='utf-8').replace("R=Path('C:/Users/DanSu/source/repos/BlinkDRS-Controller')","R=Path(__file__).resolve().parents[3]").replace("str(P/'candidate')","str(P.parent)").replace("P/'candidate/analyzer_wrapper.py'","P.parent/'analyzer_wrapper.py'")
(T/'tests/test_claim_overlap.py').write_text(test,encoding='utf-8',newline='\n');shutil.copyfile(P/'test_thread_budgets.py',T/'tests/test_thread_budgets.py')
files={}
for n in list(m['files'])+['package-hashes.json']:
 b=(D/n).read_bytes();assert b.replace(b'\r\n',b'\n')==(T/n).read_bytes().replace(b'\r\n',b'\n'),n
 crlf=[i for i,l in enumerate(b.split(b'\n')[:-1])if l.endswith(b'\r')];entry=dict(sha256=sha(b),line_endings='lf'if not crlf else'crlf'if len(crlf)==b.count(b'\n')else'mixed')
 if entry['line_endings']=='mixed':entry['crlf_lines']=crlf
 files[n]=entry
DD=R/'deployments/2026-12-10';DD.mkdir(exist_ok=True)
(DD/'dell-proposal-runtime.json').write_text(json.dumps(dict(schema_version=1,captured_utc=time.time(),source_directory='tools/dell-analyzer',wrapper_version='1.1.8',monitor_version='1.1.3',budget_policy_version='1.0.0',controller_version='1.2.139',helper_version='1.0.63',date_updated='2026-12-10',dell_workers=3,local_torch_cv_proposal=[1,1,2],pi_torch_cv_proposal=[1,1,1],pet_cache_mb=8,files=files),indent=2),encoding='utf-8')
E=R/'experiments/dell-proposal-rollout-20261210';E.mkdir(exist_ok=True)
for n in('coordinator.py','stage-service.py','recover-old.py','build-bundle.py','analyze-live.py','build-live-analysis.py','pilot.py','verify-current.py','drain-state.sh','pause.sh','heartbeat.sh','resume.sh','guard.py','guard.service','live-observer.py','collect-live.sh','progress.sh','report.py','record-release.py','record-policy.py','qualify-private.py','freeze-updater.py','qualification.json','policy-qualification.json','tests-final.txt','repository-tests.txt','current-proof.json','live-analysis.json','RESULTS.txt','verify-pi.sh','final-check.sh','cleanup-guards.sh','final-pi-check.json','pi-current-proof.json'):
 shutil.copyfile(P/n,E/n)
(E/'source-hashes.json').write_text(json.dumps({p.name:sha(p.read_bytes())for p in sorted(E.iterdir())if p.is_file()and p.name!='source-hashes.json'},indent=2),encoding='utf-8')
shutil.copyfile(P/'RESULTS.txt',R/'Notes/Dell-Proposal-Rollout-2026-12-10.txt')
line='Current Dell wrapper1.1.8 / monitor1.1.3 and qualified live pilot: Notes/Dell-Proposal-Rollout-2026-12-10.txt. Pi controller1.2.139 unchanged; three Dell workers, Torch/CV1 and proposal2, every Pi RPC1, cache8MiB.'
text=prior_bytes(R/'README.md')
if line.encode()not in text:(R/'README.md').write_bytes(line.encode()+b'\n\n'+text)
print('Recorded actual package, portable tests, sanitized pilot and14file inventory; initial117inventory preserved')
