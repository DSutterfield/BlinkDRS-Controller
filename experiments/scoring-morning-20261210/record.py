"""Record the completed read-only audit, excluding all private payloads."""
from pathlib import Path
import json,shutil,subprocess,ast,hashlib
P=Path(__file__).resolve().parent;R=Path('C:/Users/DanSu/source/repos/BlinkDRS-Controller');A=json.loads((P/'analysis.json').read_text());assert A['complete']['cutoff_snapshot_written']and A['morning_cleanup']['production_services_unchanged'];assert A['postflight']['source_hashes_exact'];assert not subprocess.check_output(['git','-C',str(R),'status','--porcelain']).strip()
E=R/'experiments/scoring-morning-20261210';E.mkdir(exist_ok=False)
for n in('analyze.py','report.py','record.py','cleanup.sh','morning-cleanup.json','dell-health.json','journal-coverage.json','complete.json','audit-cleanup.json'):shutil.copyfile(P/n,E/n)
# The detailed output contains clip IDs/timings and hashed evidence, no lease tokens or vectors.
b=(P/'analysis.json').read_bytes();assert b'"token"'not in b and b'"embedding"'not in b;shutil.copyfile(P/'analysis.json',E/'results.json')
source=Path('outputs/BlinkDRS-Overnight-Scoring-Audit-20261210.txt');shutil.copyfile(source,E/'RESULTS.txt');shutil.copyfile(source,R/'Notes/Overnight-Scoring-Audit-2026-12-10.txt')
text='''Completed overnight scoring audit - December 10, 2026

RESULTS.txt/results.json contain the full comparison and every10-minute accepted
clip. No compute benchmark or recognition/source change was made by this audit.
The exact11-hour windows and differing work/camera availability are documented.
143authoritative accepted receipts agree with the rolling ledger and current
accepted metadata. All143client durations and replay audits were matched.
Private ZIP213entries were SHA256 verified;26814bounded service journal records
and Dell RPC/slot logs remain outside Git. See evidence hashes in results.json.
Collector script is preserved in experiments/scoring-overnight-20261209/collect.py.

The owned observation unit was disabled/removed only after its exact hash and
cutoff were verified; production PIDs were unchanged. Temporary audit logging
cleared itself at07:05. No clip/packet/receipt/gallery/database was removed.
Pi remains one thread and Dell three workers. Controller1.2.139 runtime bytes
remain pinned by the existing deployed-pi-1.2.139-20261209 tag and inventories.

Raw evidence: local work/scoring-morning-20261210; Pi archive
/home/dan/BlinkDVR/.deployment-checks/scoring-overnight-20261209.
These fixed-date scripts are archived audit tools, not generic deployment tools.
Five deferred-write busy warnings remain documented for a future investigation;
the audit did not alter contention policy. No recognition accuracy claim is made
from different recordings. No further overnight observation is scheduled.
''';(E/'README.txt').write_text(text,encoding='utf-8')
p=R/'README.md';b=p.read_bytes();old=b'Overnight scoring measurement and long-clip baseline: Notes/Scoring-Overnight-2026-12-09.txt.';assert old in b;p.write_bytes(b.replace(old,b'Completed overnight scoring audit: Notes/Overnight-Scoring-Audit-2026-12-10.txt. Setup and baseline: Notes/Scoring-Overnight-2026-12-09.txt.'))
for p in E.glob('*.py'):ast.parse(p.read_text())
print('Recorded sanitized overnight comparison, long-clip details and cleanup proof')
