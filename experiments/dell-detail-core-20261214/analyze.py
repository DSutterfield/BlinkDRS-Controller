from pathlib import Path
import json
P=Path(__file__).resolve().parent;D=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellBenchmark\detail-core-20261214-attempt1')
s=json.loads((D/'status.json').read_text());assert s['state']=='complete'
trials={r['mode']:{v['catalog_id']:v for v in r['results']}for r in s['trial_results']}
assert set(trials)=={'baseline-before','candidate','baseline-after'}
cases=[]
for cid in(44055,44053,44058):
 a,b,c=[trials[k][cid]for k in('baseline-before','candidate','baseline-after')]
 assert all(v['accepted_packet_exact']and v['tensor_input_stats']['batch_size']==2 and v['compiled_ssd_stats']['fallback']==0 for v in(a,b,c))
 assert a['packet_sha256']==b['packet_sha256']==c['packet_sha256']
 assert a['tensor_input_stats']==b['tensor_input_stats']==c['tensor_input_stats'],'Prepared SSD pixels/count/order changed'
 assert not a['detail_backbone_stats']and not c['detail_backbone_stats']and b['detail_backbone_stats']
 assert all(v['compiled']>0 and v['fallback']==0 and v['optimize_numerics']is False and all(t['exact']for t in v['startup_checks'])for v in b['detail_backbone_stats'])
 raw=[v['seconds']for v in(a,b,c)]
 load=[v['timings']['detail.model_load']['wall_seconds']for v in(a,b,c)]
 warm=[t-l for t,l in zip(raw,load)]
 detail=[v['timings']['detail.forward']['wall_seconds']for v in(a,b,c)]
 improvement=lambda values:100*((values[0]+values[2])/2-values[1])/((values[0]+values[2])/2)
 cases.append(dict(catalog_id=cid,original_packet_exact=True,prepared_inputs_exact=True,compute_seconds=raw,detail_initialization_seconds=load,compute_excluding_detail_initialization_seconds=warm,detail_forward_seconds=detail,gross_improvement_vs_bracket_mean_percent=improvement(raw),warm_improvement_vs_bracket_mean_percent=improvement(warm),detail_forward_improvement_vs_bracket_mean_percent=improvement(detail),candidate_beats_both_gross=raw[1]<min(raw[0],raw[2]),candidate_beats_both_warm=warm[1]<min(warm[0],warm[2]),candidate_backbone_stats=b['detail_backbone_stats']))
resources=[json.loads(l)for l in(D/'resources.jsonl').read_text().splitlines()]
api=[json.loads(l)for l in(D/'controller.jsonl').read_text().splitlines()]
summed=lambda key:[sum(r[key][i]for r in cases)for i in range(3)]
raw=summed('compute_seconds');warm=summed('compute_excluding_detail_initialization_seconds')
out=dict(passed=True,workers=3,torch_cv_threads=1,proposal_threads=2,production_changed=False,original_packets_exact=True,cases=cases,sum_compute_seconds=raw,sum_warm_compute_seconds=warm,gross_improvement_vs_bracket_mean_percent=improvement(raw),warm_improvement_vs_bracket_mean_percent=improvement(warm),candidate_beats_both_baselines_all_cases=all(r['candidate_beats_both_gross']for r in cases),candidate_beats_both_warm_baselines_all_cases=all(r['candidate_beats_both_warm']for r in cases),dell_minimum_available_gib=min(r['available_physical']for r in resources)/1024**3,api_samples=len(api),api_errors=sum(not r['ok']for r in api),api_max_seconds={ep:max(r['seconds']for r in api if r['endpoint']==ep)for ep in sorted({r['endpoint']for r in api})})
(P/'analysis.json').write_text(json.dumps(out,indent=2));(P/'dell-final-status.json').write_text(json.dumps(s,indent=2))
print(json.dumps(out))
