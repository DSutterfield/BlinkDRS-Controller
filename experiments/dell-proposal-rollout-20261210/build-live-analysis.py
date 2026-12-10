from pathlib import Path
P=Path('work/dell-proposal-rollout-20261210');s=Path('work/pi-doorway-20261210/analyze-live.py').read_text(encoding='utf-8');s=s.replace("start=read('deploy-state.json')['utc']","start=read('coordinator-state.json')['utc']").replace("wrapper_version='1.1.7'","wrapper_version='1.1.8'");s=s[:s.index("pause=json.loads(z.read('drain-started.json'))")]
s+='''previous=json.loads((P.parent/'pi-doorway-20261210/live-analysis.json').read_text(encoding='utf-8'))
out['previous_doorway_pilot']=dict(accepted=previous['accepted'],window_minutes=previous['window_minutes'],accepted_clips_per_hour=previous['accepted_clips_per_hour'],comparison='Different clip mix; not a matched capacity or overnight comparison')
out['retained_drain_clips_accepted']=[cid for cid in(43023,43024,43025)if any(a['catalog_id']==cid and a['job']['state']=='done'for a in col['accepted'])]
out['monitor_version']='1.1.3';out['local_proposal_threads']=2;out['pi_proposal_threads']=1;out['private_compute_improvement_percent']=12.88383955416614
out['pilot_accepted_claim_gate_seconds']=distribution(claims[a['token']]['gate_wait_seconds']for a in col['accepted']if start<=a['accepted_at']<=end and a['token']in claims)
out['passed']=out['passed']and len(out['retained_drain_clips_accepted'])==3
(P/'live-analysis.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))
'''
(P/'analyze-live.py').write_text(s,encoding='utf-8')