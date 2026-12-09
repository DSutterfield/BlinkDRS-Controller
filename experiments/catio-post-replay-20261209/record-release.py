"""Record qualified sources and sanitized evidence; never deploy or alter live work."""
from pathlib import Path
import json,hashlib,shutil,time,copy,subprocess
P=Path(__file__).resolve().parent;R=Path('C:/Users/DanSu/source/repos/BlinkDRS-Controller');D=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellAnalyzer');A=json.loads((P/'analysis.json').read_text());F=json.loads((P/'final-verification.json').read_text())
assert not A['guard']['scoring_disabled']and not A['guard']['monitor_error']and F['prepared_scoring']and F['pilot_only_audit_disabled']
assert A['postflight']['original_catio_receipt']['status']=='accepted'and A['postflight']['original_catio_job']['state']=='done'
assert A['dell']['original_completed_packet_present']and A['dell']['original_receipt_present']
names=list(json.loads((P/'candidate-hashes.json').read_text()));assert subprocess.run(['git','-C',str(R),'diff','--quiet','HEAD','--',*names]).returncode==0
manifest=json.loads((P/'pi-runtime.json').read_text());assert manifest['controller_version']=='1.2.139'and len(manifest['files'])==175
for n in names:
 b=(P/'candidate'/n).read_bytes();assert hashlib.sha256(b).hexdigest()==manifest['files'][n]['sha256'];(R/n).write_bytes(b)
shutil.copyfile(P/'tests/test_prepared_identity_scoring.py',R/'tests/test_prepared_identity_scoring.py')
DD=R/'deployments/2026-12-09';shutil.copyfile(P/'pi-runtime.json',DD/'pi-runtime.json');TD=R/'tools/dell-analyzer'
actual=json.loads((D/'expected-config.json').read_text());tracked=json.loads((TD/'expected-config.json').read_text());assert {k:v for k,v in actual.items()if k!='source_sha256'}=={k:v for k,v in tracked.items()if k!='source_sha256'}
for n in ['expected-config.json','package-hashes.json']:shutil.copyfile(D/n,TD/n)
package=json.loads((D/'package-hashes.json').read_text());files={}
for n in list(package['files'])+['package-hashes.json']:
 b=(D/n).read_bytes();assert b.replace(b'\r\n',b'\n')==(TD/n).read_bytes().replace(b'\r\n',b'\n'),n
 crlf=[i for i,l in enumerate(b.split(b'\n')[:-1])if l.endswith(b'\r')];e=dict(sha256=hashlib.sha256(b).hexdigest(),line_endings='lf'if not crlf else'crlf'if len(crlf)==b.count(b'\n')else'mixed')
 if e['line_endings']=='mixed':e['crlf_lines']=crlf
 files[n]=e;assert n=='package-hashes.json'or e['sha256']==package['files'][n]
(DD/'dell-runtime.json').write_text(json.dumps(dict(captured_utc=time.time(),source_directory='tools/dell-analyzer',components=package['components'],files=files),indent=2))
def replace_bytes(path,old,new):
 b=path.read_bytes();assert old in b,(path,old);path.write_bytes(b.replace(old,new))
replace_bytes(R/'tools/export_pinned_runtime.py',b'deployed-pi-1.2.138-20261209',b'deployed-pi-1.2.139-20261209')
E=R/'experiments/catio-post-replay-20261209';E.mkdir(exist_ok=True)
for n in ['README.txt','qualify.py','qualify.sh','setup.sh','fence-profile.py','snapshot.py','finish-fixture.py','start-baseline2.sh','start-candidate2.sh','collect-after-window.py','run-postflight.sh','run-capture.sh','windows-tests-core.txt','pi-final-focused-tests.txt','qualification.json','candidate-hashes.json','case.py','case-candidate.py','observer.py','build-candidate.py','scoring-internals.py','pi-tests.py','pi-baseline-tests.py','run-tests.py','test-baseline-comparison.json','live-observer.py','live-guard.py','lan-observer.py','analyze.py','report.py','deploy-pi.py','deploy-pair.py','dell-ready.py','start-live.sh','finish-live.sh','live-progress.sh','workflow.py','pause-claims.sh','drain-state.sh','cancel-drain.sh','postflight.py','dell-postflight.py','capture-runtime.py','record-release.py']:
 shutil.copyfile(P/n,E/n)
shutil.copyfile(Path('outputs/BlinkDRS-Catio-Post-Replay-20261209.txt'),E/'RESULTS.txt');B=copy.deepcopy(A)
# Lease tokens are receipt/claim identifiers. Keep only aggregate and clip-keyed evidence in Git.
B['postflight']['accepted']=[{k:v for k,v in j.items()if k!='token'}for j in B['postflight']['accepted']]
B['evidence_sha256']={('private-audit-'+str(i)if '/cache-audit/'in n else n):h for i,(n,h)in enumerate(B['evidence_sha256'].items())}
(E/'results.json').write_text(json.dumps(B,indent=2))
shutil.copyfile(Path('outputs/BlinkDRS-Catio-Post-Replay-20261209.txt'),R/'Notes/Catio-Post-Replay-2026-12-09.txt')
replace_bytes(R/'README.md',b'Current controller deployment and controlled cache pilot: Notes/Frame-Cache-Pilot-2026-12-09.txt.',b'Current controller deployment and scoring investigation: Notes/Catio-Post-Replay-2026-12-09.txt. Earlier frame-cache pilot: Notes/Frame-Cache-Pilot-2026-12-09.txt.')
replace_bytes(TD/'RUNBOOK.txt',b'Current deployment/pilot: Notes/Frame-Cache-Pilot-2026-12-09.txt.',b'Current deployment/scoring results: Notes/Catio-Post-Replay-2026-12-09.txt. Earlier frame-cache pilot: Notes/Frame-Cache-Pilot-2026-12-09.txt.')
replace_bytes(TD/'RUNBOOK.txt',b'Reproduce controller and Dell source bytes with deployments/2026-12-09 inventories\nand tools/export_pinned_runtime.py at deployed-pi-1.2.138-20261209.',b'Historical controller1.2.138 and Dell source bytes remain reproducible from\nthe inventories at deployed-pi-1.2.138-20261209 with export_pinned_runtime.py.')
with(TD/'RUNBOOK.txt').open('a',encoding='utf-8',newline='')as f:f.write('\nController1.2.139 adds exact per-attempt identity-gallery preparation.\nPi helper prepared_identity_scoring is a trusted boolean, defaultFalse;\nthe qualified deployment usesTrue. The normalized sample pool is capped at\n128MiB estimated owned storage and cleared before publication; this is separate\nfrom the existing128MiB frame cache. Existing gallery-head arithmetic is unchanged.\nSet prepared_identity_scoring=False atomically to disable reuse on subsequent\nRPCs without cancelling current work. Preserve validation_frame_cache_mb, source\npins, worker limits and pending completed packets. Never enable from a packet.\nThe live-only validation_cache_audit_directory is cleared after verification.\nReproduce current bytes with the December9 inventories at\ndeployed-pi-1.2.139-20261209 using tools/export_pinned_runtime.py.\nThe earlier1.2.138 tag preserves its historical frame-cache deployment.\n')
print('Recorded qualified source, tests, inventories and sanitized investigation')
