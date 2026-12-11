from pathlib import Path
import json,shutil,hashlib,subprocess,copy
P=Path(__file__).resolve().parent;R=Path('C:/Users/DanSu/source/repos/BlinkDRS-Controller');E=R/'experiments/dell-shadow-verifier-20261210';a=json.loads((P/'analysis.json').read_text());assert a['test_completed']and a['production_checks_passed'];assert subprocess.check_output(['git','-C',str(R),'rev-parse','HEAD'],text=True).strip()=='8fa33bc636a8121a8591abb850298df114128576';assert not subprocess.check_output(['git','-C',str(R),'status','--porcelain'],text=True).strip();E.mkdir(exist_ok=False)
names=['snapshot.py','setup.sh','prepare_fixtures.py','stage_seeds.py','discover.py','video_metadata.py','build_harness.py','comparison_case.py','private_job.py','shadow_comparison.py','test_shadow_reporting.py','pi_coordinator.py','pi_cleanup.py','pi_observer.py','pi_guard.py','build_observers.py','stage_pi_harness.py','stage_dell.py','dell_parent.py','Start-Dell-Shadow-Verifier.cmd','Start-Dell-Shadow-Verifier.ps1','coordinate.py','control-state.sh','collect_fixtures.py','build_live_observer.py','loaded_observer.py','observe_loaded.py','start-loaded-observer.sh','loaded-state.sh','finish-observer.sh','final_check.py','collect_final.py','analyze.py','write_report.py','record_release.py','route-flags.json']
names+=['test_classify_rpc.py','classify_rpc.py','pair_results.py','recover_publication.py','capture_all_pi.py','capture_windows_publications.py']
inventory={}
for n in names:
 source=P/n;dest=E/(n+'.txt'if n.startswith('test_')else n);raw=source.read_bytes();ending=b'\r\n'if raw.endswith(b'\r\n')else b'\n';b=raw.rstrip(b'\r\n')+ending;dest.write_bytes(b);normalized=b.replace(b'\r\n',b'\n');crlf=[i for i,line in enumerate(b.split(b'\n')[:-1])if line.endswith(b'\r')];entry=dict(sha256=hashlib.sha256(b).hexdigest(),normalized_sha256=hashlib.sha256(normalized).hexdigest(),line_endings='lf'if not crlf else'crlf'if len(crlf)==b.count(b'\n')else'mixed')
 if entry['line_endings']=='mixed':entry['crlf_lines']=crlf
 inventory[dest.name]=entry
(E/'harness-byte-inventory.json').write_text(json.dumps(inventory,indent=2));public=copy.deepcopy(a)
for case in public['cases']:
 case['comparisons']={label:dict(all_nonfloating_values_and_order_exact=v['all_nonfloating_values_and_order_exact'],categorical_difference_count=len(v['categorical_differences']),numeric_difference_count=len(v['numeric_differences']),maximum_absolute_difference=v['maximum_absolute_difference'])for label,v in case['comparisons'].items()}
(E/'results.json').write_text(json.dumps(public,indent=2));shutil.copyfile(P/'video-metadata.json',E/'video-metadata.json');shutil.copyfile(P/'heartbeat-acceptance-proof.json',E/'heartbeat-acceptance-proof.json');shutil.copyfile(P/'REPORT.txt',R/'Notes/Dell-Shadow-Verification-2026-12-10.txt')
(E/'README.txt').write_text('''Broader private Dell verification shadow1.1.0, December10,2026.
Read Notes/Dell-Shadow-Verification-2026-12-10.txt and results.json.
Production remains controller1.2.140, Pi1thread and Dell3workers. No live
authority, algorithm, threshold, model, configuration or source is changed.
These are archived operator diagnostics, not production entry points or
unattended schedules. Never run them without freshly staged and verified
private inputs, source pins, resource controls and explicit owned cleanup.
The concrete baseline is deployed-pi-1.2.140-20261210 / commit8fa33bc.
The reference snapshot, packet, video and gallery provenance is documented
in the report. Raw inputs, full semantic outputs, leases and credentials
remain private and are intentionally absent from Git. Numeric differences
are reported, not silently accepted or used to change a Pi threshold.
The test reporting module is archived as.py.txt to avoid automatic discovery;
restore its original name only in a private operator workspace. Archived
launchers require the fixture paths/source/runtime layout described in code.
Redundant trailing blank EOF lines are normalized in this archive. Byte and
LF-normalized code fingerprints/line endings are recorded; Git may normalize
line endings. Diagnostic capture time is distinct from replay+preparation.
The short two-frame source and one-frame route prefix are distinct metadata.
All private publications roll back; no test output is resubmitted or used
to revive a live lease. Pi final acceptance remains independent and original.
The exporter omitted full publication rows but retained native hashes. These
rows are captured afterward from trusted saved outputs and must match the
ENTIRE original native publication hash. No scoring/pixels are rerun, and
capture recovery never contributes to Dell timing figures. Windows recovery
runs on the laptop, not Dell. This procedure is diagnostic only, not a new
certificate or live authority. All24publication hashes must be reproduced.
Do not infer production readiness from12frozen cases or tiny float differences.
''',encoding='utf-8',newline='\n')
path=R/'README.md';b=path.read_bytes();needle=b'Current controller1.2.140 deployment and Pi/Dell preparation comparison: Notes/Pi-Dell-Exact-Preparation-2026-12-10.txt.';assert needle in b;path.write_bytes(b.replace(needle,needle+b' Broader private Dell verification shadow: Notes/Dell-Shadow-Verification-2026-12-10.txt.'))
print('Recorded sanitized diagnostic source/results; production version and inventories unchanged')
