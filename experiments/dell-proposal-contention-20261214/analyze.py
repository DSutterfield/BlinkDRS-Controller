from pathlib import Path
import json
from experiment_plan import ARMS,faster_than_controls
P=Path(__file__).resolve().parent;D=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellBenchmark\proposal-contention-20261214-attempt1')
s=json.loads((D/'status.json').read_text());assert s['state']=='complete'
trials={r['mode']:{v['catalog_id']:v for v in r['results']}for r in s['trial_results']};assert set(trials)==set(ARMS);cases=[]
for slot,cid in enumerate((44055,44053,44058),1):
 rows=[trials[mode][cid]for mode in ARMS]
 assert all((r['torch_threads'],r['proposal_threads'])==ARMS[mode]and r['effective_wait']=={'OMP_WAIT_POLICY':'PASSIVE','KMP_BLOCKTIME':'0'}for mode,r in zip(ARMS,rows))
 assert rows[0]['accepted_packet_exact']and rows[-1]['accepted_packet_exact']
 calls={mode:json.loads((D/mode/('slot-'+str(slot))/'proposal-calls.json').read_text())for mode in ARMS}
 control,candidate=calls['torch2-control'],calls['candidate'];inputs_exact=[r['input_sha256']for r in control]==[r['input_sha256']for r in candidate];outputs_exact=inputs_exact and [r['output_sha256']for r in control]==[r['output_sha256']for r in candidate]
 seconds={mode:r['seconds']for mode,r in zip(ARMS,rows)}
 cases.append(dict(catalog_id=cid,seconds=seconds,proposal_input_sequences_exact_between_torch2_arms=inputs_exact,proposal_output_sequences_exact_between_torch2_arms=outputs_exact,proposal_calls={mode:len(v)for mode,v in calls.items()},proposal_native={mode:r['timings']['proposal.native_forward']for mode,r in zip(ARMS,rows)},torch2_control_packet_comparison=rows[1]['raw_packet_comparison'],proposal_input_sequences_exact_between_production_and_torch2=[r['input_sha256']for r in calls['baseline-before']]==[r['input_sha256']for r in control],proposal_output_sequences_exact_between_production_and_torch2=[r['output_sha256']for r in calls['baseline-before']]==[r['output_sha256']for r in control],candidate_packet_comparison=rows[2]['raw_packet_comparison'],candidate_packet_exact=rows[2]['accepted_packet_exact'],prepared_ssd_inputs_exact=all(r['tensor_input_stats']==rows[0]['tensor_input_stats']for r in rows),compiled_fallbacks=[r['compiled_ssd_stats']['fallback']for r in rows],stage_seconds={stage:{mode:r['timings'].get(stage,{}).get('exclusive_wall_seconds',0.)for mode,r in zip(ARMS,rows)}for stage in ('ssd.neural_core','detail.forward','models._pet_features','proposal.native_forward','renderer._read_source')}))
totals={mode:sum(row['seconds'][mode]for row in cases)for mode in ARMS};resources=[json.loads(l)for l in(D/'resources.jsonl').read_text().splitlines()];api=[json.loads(l)for l in(D/'controller.jsonl').read_text().splitlines()]
out=dict(complete=True,production_changed=False,cases=cases,sum_compute_seconds=totals,candidate_beats_all_controls=faster_than_controls(totals),dell_minimum_available_gib=min(r['available_physical']for r in resources)/1024**3,api_samples=len(api),api_errors=sum(not r['ok']for r in api),api_max_seconds={ep:max(r['seconds']for r in api if r['endpoint']==ep)for ep in sorted({r['endpoint']for r in api})},limitations=['Three Cat-camera fixtures; no general Person/Dog qualification.','Fixed round order, one candidate round; no sustained live accepted-throughput claim.','Hashes/timings are not final recognition qualification; inspect separate isolated Pi results.','One-second process phase and CPU samples are observational; stage CPU values are process-wide.'])
if(P/'overlap-analysis.json').exists():out['observational_overlap']=json.loads((P/'overlap-analysis.json').read_text())
if(P/'qualification-status.json').exists():out['qualification']=json.loads((P/'qualification-status.json').read_text())
(P/'analysis.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
