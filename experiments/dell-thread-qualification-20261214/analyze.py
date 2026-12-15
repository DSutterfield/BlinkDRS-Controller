from pathlib import Path
import json
P=Path(__file__).resolve().parent;D=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellBenchmark\thread-qualification-20261214-attempt1')
s=json.loads((D/'status.json').read_text());assert s['state']=='complete'
trials={t['mode']:{r['catalog_id']:r for r in t['results']}for t in s['trial_results']};assert set(trials)=={'baseline-before','candidate','baseline-after'}
cases=[]
for cid in(44055,44053,44058):
 rows=[trials[mode][cid]for mode in('baseline-before','candidate','baseline-after')];a,b,c=rows
 assert a['accepted_packet_exact']and c['accepted_packet_exact']and a['packet_sha256']==c['packet_sha256']
 assert all(r['packet_structure_matches_control']and not r['recognition_qualified']and r['proposal_threads']==2 and r['tensor_input_stats']['batch_size']==2 for r in rows)
 assert [r['torch_threads']for r in rows]==[1,2,1]
 values=[r['seconds']for r in rows];improvement=100*((values[0]+values[2])/2-values[1])/((values[0]+values[2])/2)
 cases.append(dict(catalog_id=cid,seconds=values,improvement_vs_bracket_mean_percent=improvement,candidate_beats_both=values[1]<min(values[0],values[2]),candidate_packet_exact=b['accepted_packet_exact'],candidate_raw_packet_comparison=b['raw_packet_comparison'],prepared_inputs_exact=a['tensor_input_stats']==b['tensor_input_stats']==c['tensor_input_stats'],compiled_fallbacks=[r['compiled_ssd_stats']['fallback']for r in rows],stage_wall_seconds={label:[r['timings'].get(label,{}).get('exclusive_wall_seconds',0.)for r in rows]for label in('ssd.neural_core','detail.forward','models._pet_features','proposal.native_forward','renderer._read_source')}))
resources=[json.loads(line)for line in(D/'resources.jsonl').read_text().splitlines()];api=[json.loads(line)for line in(D/'controller.jsonl').read_text().splitlines()]
totals=[sum(r['seconds'][i]for r in cases)for i in range(3)]
out=dict(version='1.0.0',raw_inference_complete=True,production_changed=False,workers=3,torch_threads_by_arm=[1,2,1],opencv_threads=1,proposal_threads=2,cases=cases,sum_compute_seconds=totals,improvement_vs_bracket_mean_percent=100*((totals[0]+totals[2])/2-totals[1])/((totals[0]+totals[2])/2),candidate_beats_both_baselines_all_cases=all(r['candidate_beats_both']for r in cases),dell_minimum_available_gib=min(r['available_physical']for r in resources)/1024**3,api_samples=len(api),api_errors=sum(not r['ok']for r in api),api_max_seconds={ep:max(r['seconds']for r in api if r['endpoint']==ep)for ep in sorted({r['endpoint']for r in api})},limitations=['Three Cat clips only; one candidate between two controls, no sustained live accepted-throughput trial.','Compute excludes initial LocalModels startup but includes lazy detail initialization and identical diagnostic wrappers.','Raw numerical similarity is not recognition qualification; inspect separate Pi replay/scoring/publication results.'])
if(P/'qualification-status.json').exists():
 q=json.loads((P/'qualification-status.json').read_text());out['qualification']=q
 out['qualified_for_tested_fixtures']=q.get('state')=='complete'and q.get('qualified_for_tested_fixtures')is True
(P/'analysis.json').write_text(json.dumps(out,indent=2));(P/'dell-final-status.json').write_text(json.dumps(s,indent=2))
print(json.dumps(out))
