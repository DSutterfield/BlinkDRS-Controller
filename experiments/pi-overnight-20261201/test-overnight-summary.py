"""Verify aggregation excludes unknown time and separates return interruptions."""
from pathlib import Path
import importlib.util,json,tempfile
p=Path(__file__).resolve().parent
s=importlib.util.spec_from_file_location('monitor',p/'pi_overnight_monitor.py');m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
with tempfile.TemporaryDirectory()as folder:
 m.p=Path(folder);(m.p/'baseline.json').write_text(json.dumps(dict(accepted=17,hours=17,clips_per_hour=1,analysis_failed_attempts=4,database_busy_warnings=3193)))
 samples=[dict(utc=t,pc_present=presence,settings_ok=True)for t,presence in((0,True),(30,False),(60,False),(90,None),(120,False),(150,False),(180,True))]
 http=[dict(utc=40,pc_present=False,endpoint='health',seconds=.01,error=None),dict(utc=50,pc_present=False,endpoint='clips',seconds=3,error='timeout'),dict(utc=5,pc_present=True,endpoint='health',seconds=1,error=None)]
 journal=[dict(at=31,pid='1',message='INFO Pi standby 1.0.1: one slot'),dict(at=61,pid='1',message='INFO Accepted standby clip 7'),dict(at=100,pid='2',message='ERROR Pi standby deferred'),dict(at=101,pid='2',message='IncompleteAnimalAnalysis: route budget reached'),dict(at=170,pid='3',message='ERROR Pi standby deferred'),dict(at=171,pid='3',message='LostLease: PC helper stopping')]
 result=m.summarize(samples,http,journal,[dict(catalog_id=7,accepted_at=61)],{},dict(started_utc=0,pc_return_first_seen=180),'PC returned')
 assert abs(result['offline_hours']-60/3600)<1e-10
 assert result['unobserved_seconds']==60
 assert result['offline_accepted']==1
 assert len(result['analysis_failures'])==1 and result['analysis_failures'][0]['pid']=='2'
 assert result['interrupted_worker_pids']==['3']
 assert result['controller_pc_absent']['requests']==2 and result['controller_pc_absent']['errors']==1
 assert result['matching_worker_window']['accepted']==1 and result['matching_worker_window']['provisional']is False
gate={};meta={}
assert m.advance_gate(gate,meta,0,False)is None
assert m.advance_gate(gate,meta,3600,False)is None
assert m.advance_gate(gate,meta,3630,True)is None
assert m.advance_gate(gate,meta,3660,False)is None and'pc_return_first_seen'not in meta
assert m.advance_gate(gate,meta,7200,True)is None
assert m.advance_gate(gate,meta,7470,None)is None and'pc_return_first_seen'not in meta
assert m.advance_gate(gate,meta,7500,True)is None
assert m.advance_gate(gate,meta,7800,True)is not None and meta['pc_return_first_seen']==7500
out=dict(passed=True,unknown_time_excluded=True,pc_returns_separate_from_analysis_failure=True,offline_only_http_metrics=True,comparison_rate_verified=True,transient_reconnect_and_unknown_sample_do_not_end_run=True)
(p/'summary-regression.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
