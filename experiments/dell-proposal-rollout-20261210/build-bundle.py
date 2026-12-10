from pathlib import Path
import json,hashlib,shutil
P=Path(__file__).resolve().parent;D=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellAnalyzer');R=Path('C:/Users/DanSu/source/repos/BlinkDRS-Controller/tools/dell-analyzer');B=P/'bundle';B.mkdir(exist_ok=True)
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
q=read(P/'qualification.json');assert q['passed']and q['performance_winner']==2
for n,h in q['candidate_sha256'].items():assert sha(P/'candidate'/n)==h,n
m=read(D/'package-hashes.json');assert m['version']=='1.1.7'and len(m['files'])==12
for n,h in m['files'].items():assert sha(D/n)==h;shutil.copyfile(D/n,B/n)
for n in q['candidate_sha256']:shutil.copyfile(P/'candidate'/n,B/n)
e=read(B/'expected-config.json');assert e['proposal_ai_threads']==1 and e['pet_feature_cache_mb']==8 and e['overlap_claim_preparation']is True;e['proposal_ai_threads']=2;(B/'expected-config.json').write_text(json.dumps(e,indent=2))
s=(B/'README.txt').read_text(encoding='utf-8');s=s.replace('monitor1.1.2 / analyzer wrapper1.1.7','monitor1.1.3 / analyzer wrapper1.1.8',1).replace('Torch/OpenCV/proposal1/1/1','Torch/OpenCV/proposal1/1/2',1)
s+='\nDecember10 qualified proposal budget: Dell uses two ORT proposal threads per\nworker, with Torch/OpenCV1. Every Pi RPC retains Torch/OpenCV/proposal1/1/1.\nThe8MiB feature cache, graphs, frames, thresholds and native input/review guards\nremain unchanged. Three full private clip packets matched exactly; compute\ntime improved12.9%in the paired test. Live turnaround includes Pi validation.\nMonitor1.1.3 validates the local budget at boot. Installation metadata version\n1.1.2 identifies the existing installed task, not the active monitor version.\n'
(B/'README.txt').write_text(s,encoding='utf-8')
runbook=(R/'RUNBOOK.txt').read_text(encoding='utf-8').replace('monitor1.1.2 / transport1.1.6','monitor1.1.3 / transport1.1.6',1).replace('inference1.0.63 / wrapper1.1.7','inference1.0.63 / wrapper1.1.8',1)
runbook+='\nWrapper1.1.8 / monitor1.1.3 / budget policy1.0.0 (December10): the qualified\nDell proposal budget is2under the existing ORT backend; Torch/OpenCV remain1.\nworker_budgets.py rejects other/untyped local budgets and preserves three\nworkers. The wrapper forces all generated Pi RPC proposal budgets to1,\nincluding non-commit actions. Existing overlap gates and kernel limits remain.\nCache8is retained after paired tests. Models, frames, precision, thresholds,\nreference/clip/lease/review/publication fences are unchanged. Never enable\nDell proposal2with the old startup monitor: its boot guard requires1.\nDrain with an owned recovery pause, disable/stop the idle helper, back up and\nreplace the paired package, and run Restart-Dell-Analyzer.cmd on Dell with\nadministrator consent. Verify monitor1.1.3, LOCAL SERVICE/session0, startup\nqualification and three actual one-Torch/one-CV models before enabling claims.\nTo revert the worker budget after a successful service update, use the same\ndrain/idle-helper restart and set proposal_ai_threads=1in actual and expected\nconfigs, updating paired package hashes. Monitor1.1.3 supports both1and2.\nKeep Pi RPC budgets fixed1and do not change namespaces with active work.\n'
(B/'RUNBOOK.txt').write_text(runbook,encoding='utf-8')
m.update(version='1.1.8',date_updated='2026-12-10');m['components'].update(wrapper='1.1.8',monitor='1.1.3',budgets='1.0.0');names=list(m['files'])+['worker_budgets.py'];m['files']={n:sha(B/n)for n in names};assert len(m['files'])==13
(B/'package-hashes.json').write_text(json.dumps(m,indent=2));(P/'bundle-hashes.json').write_text(json.dumps({n:sha(B/n)for n in names+['package-hashes.json','RUNBOOK.txt']},indent=2))
print('Qualified matched bundle built:13package files, wrapper1.1.8, monitor1.1.3, budgets1.0.0')
