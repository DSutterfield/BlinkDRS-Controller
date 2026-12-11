"""Archive only sanitized qualification evidence; no production source changes."""
from pathlib import Path
import json,shutil,hashlib,subprocess,ast
P=Path(__file__).resolve().parent;R=Path('C:/Users/DanSu/source/repos/BlinkDRS-Controller');E=R/'experiments/dell-offload-safety-20261210'
a=json.loads((P/'analysis.json').read_text());assert a['passed']and a['postflight']['passed']
assert subprocess.check_output(['git','-C',str(R),'rev-parse','HEAD'],text=True).strip()=='1b5da37d619f0d8e6ee86a0990e4afc60670b954'
assert not subprocess.check_output(['git','-C',str(R),'status','--porcelain'],text=True).strip()
E.mkdir(exist_ok=False)
names=['handoff_boundary.py','test_handoff_boundary.py','test_shadow_reporting.py','shadow_comparison.py','private_job.py','run_safety.py','comparison_case.py','dell_parent.py','coordinate.py','pi_restore_check.py','check_crosshost.py','final_check.py','collect_analyze.py','write_report.py','record_release.py','health.sh','live-progress.sh','Start-Dell-Capability-Test.cmd','Start-Dell-Capability-Test.ps1','route-flags.json']
inventory={}
for n in names:
 src=P/n;raw=src.read_bytes();ending=b'\r\n'if raw.endswith(b'\r\n')else b'\n';b=raw.rstrip(b'\r\n')+ending;name=n+'.txt'if n.startswith('test_')else n
 if n.endswith('.py'):ast.parse(b.decode('utf-8-sig'),filename=n)
 (E/name).write_bytes(b);inventory[name]=dict(sha256=hashlib.sha256(b).hexdigest(),lf_sha256=hashlib.sha256(b.replace(b'\r\n',b'\n')).hexdigest())
(E/'diagnostic-source-hashes.json').write_text(json.dumps(inventory,indent=2))
deps=['tests/test_pc_helper_queue.py','tests/test_pc_helper_scoring_fences.py','tests/test_reference_snapshot_guard.py','tests/test_pc_route_transfer.py','sql/catalog_schema_v1.sql']
(E/'fixture-dependencies.json').write_text(json.dumps(dict(base_commit='1b5da37d619f0d8e6ee86a0990e4afc60670b954',files={n:hashlib.sha256((R/n).read_bytes()).hexdigest()for n in deps}),indent=2))
for src,dest in [('analysis.json','results.json'),('fixture-revalidation.json','fixture-revalidation.json'),('staging-repair.json','staging-repair.json'),('legacy-output-audit.json','legacy-output-audit.json')]:shutil.copyfile(P/src,E/dest)
shutil.copyfile(P/'REPORT.txt',R/'Notes/Dell-Offload-Handoff-Qualification-2026-12-10.txt')
(E/'README.txt').write_text('''Private Dell verification handoff qualification, December 10, 2026.
Read Notes/Dell-Offload-Handoff-Qualification-2026-12-10.txt and results.json.
Production remains controller 1.2.140, Pi one thread, Dell three workers.
This archive contains diagnostics only; it provides NO deployed verifier role.
Do not import it into production or treat its restored issuers as client proof.
Fresh in-memory HMAC keys test the format, not production role provisioning.

Four genuine native Dell captures preserve source-bound review groups and
identity decisions, including the dense mixed cases, then reproduce native
prepared/publication hashes exactly after the private serialization boundary.
Pi independently reproduces its original prepared/publication hashes exactly.
The 103 synthetic-catalog tests include 24 new boundary cases. Pixel replay
is mocked in acceptance-seam tests; live disconnect/native timeout fallback
and mutable distributed-reference behavior remain separate qualification.

No private clips, packets, manifests, receipts, catalogs, native capability
claims, full ranks/scores, lease tokens or credentials are in this archive.
Operators must freshly stage hash-pinned private inputs and deployed reviewed
assets; do not use the asset-free development checkout as reference authority.
The frozen logical baseline and original Pi hashes are in the preceding
dell-shadow-verifier-20261210 diagnostic's PRIVATE fixture/results. Concrete
source baseline is commit 1b5da37, deployed-pi-1.2.140-20261210 unchanged.
The native runtime/source/renderer pins and local package hashes were checked
before launch. Dell shared launchers need the private runtime layout in code.
Reconstruct test-fixture dependencies from fixture-dependencies.json into a
private tests/ and sql/ directory. Restore archived test .py.txt names only
inside the private operator workspace; they are renamed to avoid discovery.

Never pin a reused working SQLite file as if it were the pristine original.
Diagnostic 1.0.1 uses its own independently hash-pinned working scoring copy.
The failed staging evidence and original working fixture are preserved private.
Header-only reconstruction failed and is not claimed as the physical change.
Raw fixture contexts were checked using the deployed reviewed-example asset.
Publication only occurs inside isolated savepoints which roll back. Existing
live source/configuration, accepted results and human records remain intact.
One logical CPU/1536 MiB Job containment applies to the private Dell family;
Pi private checks use CPU20%,512 MiB,swap0,Nice19,IOWeight1, one OpenCV thread.
The coordinator renews only its private grant and stops only private work.

The experiment still uses a full frozen gallery, not a bounded production
snapshot protocol. Future production must freeze challenge bindings, obtain
current revisions independently, protect separate role credentials, and qualify
distributed priority/freshness/fallback. No throughput improvement is inferred.
''',encoding='utf-8',newline='\n')
f=R/'README.md';b=f.read_bytes();needle=b'Broader private Dell verification shadow: Notes/Dell-Shadow-Verification-2026-12-10.txt.';assert needle in b
f.write_bytes(b.replace(needle,needle+b' Private handoff qualification: Notes/Dell-Offload-Handoff-Qualification-2026-12-10.txt.'))
print('Archived sanitized handoff qualification; production release/source untouched')
