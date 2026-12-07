"""Regression for lost-lease attribution and comparable overnight exposure."""
from pathlib import Path
import importlib.util,json,tempfile,math
p=Path(__file__).resolve().parent;spec=importlib.util.spec_from_file_location('recorder',p/'pi_overnight_monitor_20261202.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
def entries(message='LostLease: PC helper stopping'):
 return[dict(at=10,pid='1',message='INFO Pi standby 1.0.2: one slot',unit=m.UNITS[0]),dict(at=20,pid='1',message=message,unit=m.UNITS[0])]
attempt={'a':dict(rowid=1,catalog_id=1,first_seen_utc=12,terminal_seen_utc=21,status='retired')}
guards=[dict(utc=19,worker_pid=1,state='analyzing')]
kind=lambda es,gs,ss:m.classify(attempt,es,gs,ss)[0][0]['classification']
assert kind(entries(),guards,[dict(utc=21,pc_present=False)])=='unattributed_abort'
assert kind(entries(),guards,[dict(utc=21,pc_present=True)])=='supported_pc_return_interruption'
assert kind(entries(),guards+[dict(utc=19.5,worker_pid=1,reason='memory pressure')],[dict(utc=21,pc_present=True)])=='memory_guard_abort'
assert kind(entries('RuntimeError: Pi standby yielded to PC'),guards,[dict(utc=21,pc_present=False)])=='supported_pc_return_interruption'
assert kind(entries(),[],[dict(utc=21,pc_present=True)])=='unattributed_abort'
error=entries()+[dict(at=20.5,pid='1',unit=m.UNITS[0],message='ERROR Pi standby deferred')]
assert kind(error,guards,[dict(utc=21,pc_present=False)])=='analysis_error'
with tempfile.TemporaryDirectory(dir=p)as folder:
 assert Path(folder).resolve().is_relative_to(p.resolve())
 m.p=Path(folder);m.atomic('baselines.json',[dict(night='first',accepted=17,hours=17,clips_per_hour=1,analysis_failures=4,database_busy_warnings=3193,failure_measure='explicit only'),dict(night='second',accepted=6,hours=16.3926,clips_per_hour=.366,analysis_failures=30,database_busy_warnings=0,failure_measure='unfinished')])
 samples=[dict(utc=t,pc_present=pc,settings_ok=True)for t,pc in((0,True),(30,False),(60,False),(90,None),(120,False),(150,False),(180,True))]
 http=[dict(utc=40,pc_present=False,seconds=.01,error=None,endpoint='health'),dict(utc=50,pc_present=False,seconds=3,error='timeout',endpoint='clips'),dict(utc=5,pc_present=True,seconds=1,error=None,endpoint='health')]
 journal=[dict(at=31,pid='9',unit=m.UNITS[0],message='INFO Pi standby 1.0.2: one slot'),dict(at=32,pid='9',unit=m.UNITS[0],message='warning database busy'),dict(at=33,pid='8',unit=m.UNITS[1],message='sqlite_busy')]
 out=m.summarize(samples,http,journal,[dict(catalog_id=1,accepted_at=50),dict(catalog_id=2,accepted_at=75)],{},[],dict(started_utc=0,pc_return_first_seen=180),'return')
 assert math.isclose(out['offline_hours'],60/3600)and out['unobserved_seconds']==60
 assert out['offline_completed']==1 and out['matching_worker_window']['accepted']==2
 assert out['controller_pc_absent']['requests']==2 and out['controller_pc_absent']['errors']==1
 assert out['database_busy_warnings']==1 and out['database_busy_warnings_all_units']==2
 assert len(out['baseline_comparisons'])==2
 expected=100*((2/(149/3600))-1);assert math.isclose(out['baseline_comparisons'][0]['worker_window_rate_change_percent'],expected)
gate={};meta={}
for t,v in((0,False),(3600,False),(3630,True),(3660,False),(7200,True),(7470,None),(7500,True)):
 assert m.advance_gate(gate,meta,t,v)is None
assert m.advance_gate(gate,meta,7800,True)is not None and meta['pc_return_first_seen']==7500
out=dict(passed=True,generic_lostlease_not_normal_return=True,memory_precedes_coincident_return=True,return_requires_independent_evidence=True,all_terminal_aborts_counted=True,unknown_exposure_excluded=True,completions_in_monitoring_gaps_excluded=True,two_prior_nights_compared=True,warning_scopes_separate=True,offline_http_only=True,stable_return_gate=True)
(p/'overnight-20261202-regression.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
