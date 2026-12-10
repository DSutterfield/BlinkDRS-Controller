from pathlib import Path
import json,shutil,hashlib
P=Path(__file__).resolve().parent;R=Path('C:/Users/DanSu/source/repos/BlinkDRS-Controller');a=json.loads((P/'analysis.json').read_text());assert a['completed']and a['quality_exact_all_cases']and a['recommended_proposal_threads']==2
E=R/'experiments/dell-proposals-20261210';E.mkdir(exist_ok=True)
names=('dell_proposal_profiler.py','benchmark_base.py','safe_lease.py','test_safe_lease.py','json_atomic.py','coordinator.py','sequence.py','guard.py','guard.service','pause.sh','heartbeat.sh','resume.sh','verify-resume.sh','Start-Dell-Proposal-Profile.cmd','Start-Dell-Proposal-Profile.ps1','analyze.py','client-observer.py','report.py','record.py','build.py','package-hashes.json','analysis.json','RESULTS.txt','README.txt','import-test.txt')
for n in names:shutil.copyfile(P/n,E/n)
(E/'source-hashes.json').write_text(json.dumps({p.name:hashlib.sha256(p.read_bytes()).hexdigest()for p in sorted(E.iterdir())if p.is_file()and p.name!='source-hashes.json'},indent=2),encoding='utf-8')
shutil.copyfile(P/'RESULTS.txt',R/'Notes/Dell-Proposal-Profile-2026-12-10.txt')
line='Focused Dell proposal1/2 qualification: Notes/Dell-Proposal-Profile-2026-12-10.txt. All three full packets identical; paired compute12.9%faster at two proposal threads. Production handover/pilot is separate.'
if line not in(R/'README.md').read_text(encoding='utf-8'):
 with(R/'README.md').open('a',encoding='utf-8',newline='')as f:f.write('\n'+line+'\n')
print('Recorded focused profile source and sanitized exact-output qualification')
