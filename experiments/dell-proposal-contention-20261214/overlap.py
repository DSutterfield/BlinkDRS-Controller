from pathlib import Path
import json,bisect
D=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellBenchmark\proposal-contention-20261214-attempt1');out={}
for mode in('baseline-before','torch2-control','candidate'):
 samples={slot:json.loads((D/mode/('slot-'+str(slot))/'phase-samples.json').read_text())for slot in (1,2,3)}
 buckets={}
 for slot in (1,2,3):
  for row in json.loads((D/mode/('slot-'+str(slot))/'proposal-calls.json').read_text()):
   stamp=row['utc']+row['seconds']/2;active=0;torch=0;proposal=0
   for other,values in samples.items():
    if other==slot or not values:continue
    if stamp<values[0]['utc']-1 or stamp>values[-1]['utc']+1:continue
    active+=1;index=max(0,bisect.bisect_right([v['utc']for v in values],stamp)-1);phase=values[index]['phase'];torch+=int(phase.startswith(('ssd.','detail.','models.')));proposal+=int(phase=='proposal.native_forward')
   key=str(active)+'_other_active';b=buckets.setdefault(key,{'calls':0,'wall_seconds':0,'cpu_seconds':0,'other_torch_phase_samples':0,'other_proposal_phase_samples':0});b['calls']+=1;b['wall_seconds']+=row['seconds'];b['cpu_seconds']+=row['cpu_seconds'];b['other_torch_phase_samples']+=torch;b['other_proposal_phase_samples']+=proposal
 out[mode]=buckets
print(json.dumps(out));Path('work/dell-proposal-contention-20261214/overlap-analysis.json').write_text(json.dumps({'method':'Exploratory per-call midpoint aligned with other workers one-second samples; not CPU affinity/frequency/causal proof.','buckets':out},indent=2))

phase_cache={}
def active_at(mode,slot,stamp):
 count=0
 for other in (1,2,3):
  if slot==other:continue
  key=(mode,other)
  if key not in phase_cache:phase_cache[key]=json.loads((D/mode/('slot-'+str(other))/'phase-samples.json').read_text())
  values=phase_cache[key]
  count+=bool(values and values[0]['utc']-1<=stamp<=values[-1]['utc']+1)
 return count
matched={}
for slot in (1,2,3):
 modes=('baseline-before','torch2-control');sides=[json.loads((D/m/('slot-'+str(slot))/'proposal-calls.json').read_text())for m in modes];assert len(sides[0])==len(sides[1])
 for left,right in zip(*sides):
  assert left['input_sha256']==right['input_sha256']
  key='/'.join(str(active_at(mode,slot,row['utc']+row['seconds']/2))for mode,row in zip(modes,(left,right)));b=matched.setdefault(key,{'calls':0,'wall_seconds':[0.,0.],'cpu_seconds':[0.,0.]});b['calls']+=1
  for i,row in enumerate((left,right)):b['wall_seconds'][i]+=row['seconds'];b['cpu_seconds'][i]+=row['cpu_seconds']
p=Path('work/dell-proposal-contention-20261214/overlap-analysis.json');saved=json.loads(p.read_text());saved['matched_identical_input_call_pairs_by_other_active_counts']=matched;p.write_text(json.dumps(saved,indent=2));print(json.dumps({'matched':matched}))
