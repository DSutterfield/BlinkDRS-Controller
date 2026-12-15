"""Run final recognition qualification only for a repeatably faster candidate."""
from pathlib import Path
import json,time,subprocess
from json_atomic import atomic_json,read_helper_status
P=Path(__file__).resolve().parent;D=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellBenchmark\free-decoders-20261215-attempt1');REMOTE='C:/Users/DanSu/Documents/Codex/2026-10-16/mo/work/remote/bin/Debug/net10.0-windows/Remote.dll'
deadline=time.time()+3600
while True:
 status,error=read_helper_status(D/'status.json',retry_seconds=2)
 if status and status['state']=='stopped':raise SystemExit('Private inference stopped; do not authorize recognition qualification')
 if status and status['state']=='complete':break
 if time.time()>deadline:raise TimeoutError('Private performance-gate deadline')
 time.sleep(5)
trials={row['mode']:row['results']for row in status['trial_results']};from experiment_plan import ARMS,faster_than_controls;assert set(trials)==set(ARMS)
totals={mode:sum(row['seconds']for row in rows)for mode,rows in trials.items()}
assert all(len(rows)==3 for rows in trials.values())
assert all(row['accepted_packet_exact']and row['torch_threads']==1 and row['proposal_threads']==2 for mode in('baseline-before','baseline-after')for row in trials[mode])
assert all(row['torch_threads']==2 and row['proposal_threads']==2 and row['packet_structure_matches_control']for row in trials['candidate'])
assert all(row['torch_threads']==2 and row['proposal_threads']==2 for row in trials['torch2-control']);assert all(row['affinity']['actual']['process_mask']==row['affinity']['requested_mask']and row['decoder_affinity_checks']>0 for rows in trials.values()for row in rows);
from cpu_pairs import expected
from decoder_affinity import decoder_mask
for mode,rows in trials.items():
 for row in rows:
  affinity=row['affinity'];assert row['torch_threads']==ARMS[mode][0]and row['proposal_threads']==2;assert affinity['actual']['process_mask']==expected(mode,affinity['slot'],affinity['layout']);assert row['decoder_requested_mask']==decoder_mask(mode,affinity['slot'],affinity['layout']);assert all(r['actual']['process_mask']==row['decoder_requested_mask']and r['configured_before_resume']for r in row['decoder_affinity_records'])
run=faster_than_controls(totals)
deadline=time.time()+90
while not(P/'qualification-inputs.json').exists():
 if time.time()>deadline:raise TimeoutError('Bound qualification archive not ready')
 time.sleep(1)
inputs=json.loads((P/'qualification-inputs.json').read_text())
gate=dict(schema=1,run_recognition=run,packets_archive_sha256=inputs['archive_sha256'],sum_compute_seconds=totals,reason='Candidate faster than all four matched controls; proceed with isolated recognition checks'if run else'Candidate did not beat all four matched timing controls; reject on performance without claiming recognition qualification')
atomic_json(P/'performance-gate.json',gate)
transfer=subprocess.run(['dotnet',REMOTE,'upload',str(P/'performance-gate.json'),'/home/dan/BlinkDVR/.deployment-checks/dell-free-decoders-20261215/performance-gate.json'],capture_output=True,text=True,timeout=50)
assert transfer.returncode==0,transfer.stderr
print(json.dumps(gate))
