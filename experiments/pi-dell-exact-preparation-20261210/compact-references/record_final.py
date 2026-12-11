"""Finalize sanitized evidence and reproducible deployment inventories after live verification."""
from pathlib import Path
import json,shutil,hashlib,time,subprocess
P=Path(__file__).resolve().parent;R=Path('C:/Users/DanSu/source/repos/BlinkDRS-Controller');D=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellAnalyzer');SH=Path(r'\\DRS01_SVR\Users\DanSu\Documents\SharedFiles\Dell-Analyzer-Service');E=R/'experiments/pi-dell-exact-preparation-20261210';TD=R/'tools/dell-analyzer';DD=R/'deployments/2026-12-10'
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
a=read(P/'live-analysis.json');f=read(P/'final-check.json');assert a['passed']and f['passed'];m=read(P/'pi-runtime.json');assert m['controller_version']=='1.2.140'and len(m['files'])==175
DD.mkdir(exist_ok=True);shutil.copyfile(P/'pi-runtime.json',DD/'pi-runtime.json')
package=read(D/'package-hashes.json');files={}
for n in list(package['files'])+['package-hashes.json']:
 b=(D/n).read_bytes();assert b.replace(b'\r\n',b'\n')==(TD/n).read_bytes().replace(b'\r\n',b'\n'),n
 crlf=[i for i,l in enumerate(b.split(b'\n')[:-1])if l.endswith(b'\r')];entry=dict(sha256=hashlib.sha256(b).hexdigest(),line_endings='lf'if not crlf else'crlf'if len(crlf)==b.count(b'\n')else'mixed')
 if entry['line_endings']=='mixed':entry['crlf_lines']=crlf
 files[n]=entry;assert n=='package-hashes.json'or entry['sha256']==package['files'][n]
(DD/'dell-runtime.json').write_text(json.dumps(dict(captured_utc=time.time(),source_directory='tools/dell-analyzer',components=package['components'],files=files),indent=2))
shutil.copyfile(P/'live-analysis.json',E/'live-results.json');shutil.copyfile(P/'final-check.json',E/'postflight.json')
for n in('final_check.py','live_observer.py','start_live.py','analyze_live.py','analyze_experiments.py','lan_observer.py','record_final.py','write_report.py','cleanup-diagnostics.sh'):
 shutil.copyfile(P/n,E/'compact-references'/n)
# Archived diagnostic tests are opt-in operator artifacts, not extra modules
# for the repository's ordinary automatic test discovery.
for file in E.rglob('test_*.py'):file.rename(file.with_suffix('.py.txt'))
(E/'harness-hashes.json').write_text(json.dumps({f.relative_to(E).as_posix():hashlib.sha256(f.read_bytes()).hexdigest()for f in E.rglob('*')if f.is_file()and(f.suffix in('.py','.sh')or f.name.endswith('.py.txt'))},indent=2))
note=(P/'REPORT.txt').read_bytes();(R/'Notes/Pi-Dell-Exact-Preparation-2026-12-10.txt').write_bytes(note)
def replace(path,old,new):
 b=path.read_bytes();assert old in b,(path,old);path.write_bytes(b.replace(old,new))
replace(R/'README.md',b'Current controller deployment and scoring investigation: Notes/Catio-Post-Replay-2026-12-09.txt.',b'Current controller1.2.140 deployment and Pi/Dell preparation comparison: Notes/Pi-Dell-Exact-Preparation-2026-12-10.txt. Earlier scoring investigation: Notes/Catio-Post-Replay-2026-12-09.txt.')
replace(R/'tools/export_pinned_runtime.py',b'deployed-pi-1.2.139-20261209',b'deployed-pi-1.2.140-20261210')
replace(R/'tools/export_pinned_runtime.py',b"default='deployments/2026-12-09/pi-runtime.json'",b"default='deployments/2026-12-10/pi-runtime.json'")
addition=b'''\nController1.2.140, December10: exact bounded Type reference export.\nCurrent deployment/results: Notes/Pi-Dell-Exact-Preparation-2026-12-10.txt.\nPi remains controller/archive/catalog and final scoring/acceptance authority.\nDell remains three inference workers, Torch/CV1, proposal2, cache8MiB.\nPi runtime and every Pi RPC remain one thread; kernel limits unchanged.\nOnly Pi's trusted helper config bounded_reference_export=True enables the\nsmaller per-job transfer copy. DefaultFalse retains the original export.\nThe switch cannot be selected by a packet or a sandbox client. AtomicFalse\ndisables compaction for subsequent exports without cancelling current work.\nCopy all original eligible IDs selected by each model's exact SQL Type caps\n(Cat2048, Dog128, Person128), static reviewed assets, and existing own-clip\nmanual teaching rows. Intersect with the old permitted export set. Preserve\nall camera/time/exclusion metadata, original reference/clip guards and epochs.\nNever delete/prune original catalog samples, clips or human decisions.\nNo new compressed frame cache or pure Type-vector cache is enabled.\nThe Dell verifier is private diagnostic evidence only, not a live role.\nSource-only updates use an owned new-claim pause and full safe drain, backups\nof paired source/config/pins/package metadata and Pi standby policy/drop-in,\nthen cfg.enabled=False to stop the idle helper. Update only core source and\ndata pins; the unchanged monitor automatically starts a new helper after\ncfg.enabled=True. Verify three fresh actual model Ready lines, all172source\npins, all13package hashes, standby policy checksum and controller About140\nbefore releasing claims. This update does not need an administrator restart\nof the unchanged monitor1.1.3. Preserve install.version1.1.2 and installation\nidentity. Restore backed-up sources/config/pins together on failed checks.\nReproduce the current175Pi files and14Dell package files with December10\ninventories at deployed-pi-1.2.140-20261210. Old tags/inventories are retained.\n'''
with(TD/'RUNBOOK.txt').open('ab')as out:out.write(addition)
for target in(D,SH):
 backup=target/'RUNBOOK.before-reference-export-140.txt'
 if not backup.exists():shutil.copyfile(target/'RUNBOOK.txt',backup)
 shutil.copyfile(TD/'RUNBOOK.txt',target/'RUNBOOK.txt')
(E/'README.txt').write_text('''Exact preparation investigation and controller1.2.140, December10,2026.
Read Notes/Pi-Dell-Exact-Preparation-2026-12-10.txt and live-results.json.
This is archived operator diagnostic source, not a production entry point or
an unattended scheduled test. Staged private source/fixtures and explicit
owned pauses/resource caps/readiness checks are prerequisites for reuse.
Do not run historical launchers against live paths without fresh qualification.
Historical baseline controller139 is commit4128eec6f24d45f4d3d7c1e54404f13b3b114373.
Archived diagnostic test modules use.py.txt to avoid automatic discovery. Restore
their original.py names only in an explicitly staged private operator workspace.
Raw packets, manifests, media, full gallery, leases and credentials stay private.
The eight Dell trials use frozen full-gallery replay and rollback-only private
publication with the same model/renderer/assets. Resource budget is an aggregate
one logical CPU,1536MiB and BelowNormal Windows Job, including all FFmpeg children.
Idle and loaded (three production workers active) runs are separate evidence.
Windows score reproduction runs on the laptop and is NEVER a Dell timing result.
It reproduces the actual Dell hash to isolate cross-platform1e-15 float deltas.
Ordinary zlib and exact delta/RLE candidates preserve outputs but are NOT deployed.
The independent observers and expiring owned pauses preserve live work; the
startup heartbeat race was fixed before the successful fast-cache comparison.
Only the compact-reference three-file production change is deployed. It retains
original SQL-capped rows BEFORE invalid-vector parsing/diversity fitting, every
model version, reviewed assets and own manual teachers, intersected with the old
export's permitted set. Source catalog and all review/exclusion policies remain.
The native input probe uses an image-hashing model spy: actual JPEG decoding and
all196neural-input images/augmentations match, not a new neural accuracy claim.
Both read-only and actual default read/write client loaders match. Live clips
then use the original real production models and unchanged Pi validation.
Private reference-copy probing briefly pauses only new claims and shares the
existing light-preparer budget; it never interrupts existing inference/commits.
Compaction is a trusted server-only boolean, defaultFalse. Only exact input-copy
preparation changes; Pi final scoring/acceptance and the wire contract stay intact.
Final live observation is20minutes, including model-restart ramp-up. Rates are
descriptive, not a capacity estimate or a guarantee every clip is under10minutes.
Historical ordinary/delta harnesses are retained for audit, with their rejected
candidate modules. Do not deploy those modules or enable their experimental flags.
The compact deployment workflow preserves pending packets and uses backups and
idle-only paired source replacement. Its drain watchdog releases only its own
pause before source replacement; interrupted replacement stays paused for a
verified rollback. No automatic source rollback is inferred from a missing file.
''',encoding='utf-8',newline='\n')
print('Final report, operational runbook and reproducible inventories recorded')
