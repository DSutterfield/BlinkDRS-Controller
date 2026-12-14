"""Diagnostic-only exact-input reuse counter1.0.0,2026-12-14; never caches outputs."""
from collections import OrderedDict

class ForwardProbe:
 def __init__(self,budgets=(16*1024**2,32*1024**2,64*1024**2)):
  self.seen={};self.calls=0;self.repeats=0;self.different_outputs=0;self.repeat_seconds=0.;self.cross_phase={};self.caches={b:dict(entries=OrderedDict(),bytes=0,hits=0,avoidable_native_seconds=0.)for b in budgets}
 def record(self,key,digest,nbytes,seconds,phase):
  self.calls+=1
  if key in self.seen:
   old,first=self.seen[key];self.repeats+=1;self.different_outputs+=digest!=old;self.repeat_seconds+=seconds;pair=first+' -> '+phase;self.cross_phase[pair]=self.cross_phase.get(pair,0)+1
  else:
   if len(self.seen)>=8192:raise RuntimeError('Private diagnostic input-key budget reached')
   self.seen[key]=(digest,phase)
  cost=nbytes+256 # Include a conservative per-entry bookkeeping allowance.
  for budget,c in self.caches.items():
   entries=c['entries']
   if key in entries:c['hits']+=1;c['avoidable_native_seconds']+=seconds;entries.move_to_end(key)
   elif cost<=budget:
    while c['bytes']+cost>budget:_,n=entries.popitem(last=False);c['bytes']-=n
    entries[key]=cost;c['bytes']+=cost
 def report(self):
  return dict(calls=self.calls,unique_inputs=len(self.seen),repeats=self.repeats,repeated_input_output_mismatches=self.different_outputs,repeat_native_seconds=self.repeat_seconds,cross_phase=self.cross_phase,simulated_caches={str(b):{k:v for k,v in c.items()if k!='entries'}for b,c in self.caches.items()},outputs_reused=False)
