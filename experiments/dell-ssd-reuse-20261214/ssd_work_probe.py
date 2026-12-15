"""Measure exact SSD work repetition1.0.0; never skip or reuse inference."""
import hashlib,json,time
from collections import OrderedDict

def tensor_key(value):
 if value.device.type!='cpu':raise ValueError('Probe accepts CPU tensors only')
 header=dict(shape=list(value.shape),dtype=str(value.dtype),strides=list(value.stride()))
 raw=value.detach().numpy().tobytes(order='C')
 digest=hashlib.sha256(json.dumps(header,sort_keys=True,separators=(',',':')).encode()+b'\0'+raw).hexdigest()
 return digest,len(raw)

def result_key(result):
 if set(result)!={'boxes','labels','scores'}:raise ValueError('Unexpected SSD output fields')
 entries=[(name,*tensor_key(result[name]))for name in sorted(result)]
 return hashlib.sha256(json.dumps(entries,separators=(',',':')).encode()).hexdigest(),sum(v[2]for v in entries)

class Probe:
 def __init__(self,path=None,max_calls=20000):
  self.path=path;self.max_calls=max_calls;self.calls=0;self.images=0;self.input_bytes=0;self.hash_seconds=0.;self.forward_seconds=0.
  self.image_history={};self.batch_history={};self.image_repeats=0;self.image_conflicts=0;self.batch_repeats=0;self.batch_conflicts=0;self.cross_context_repeats=0
  self.repeat_batch_forward_seconds=0.;self.caches={n:dict(order=OrderedDict(),bytes=0,hits=0,seconds=0.)for n in(8,32,128)}
 def record(self,inputs,outputs,context,seconds,hash_seconds):
  if self.calls>=self.max_calls:raise RuntimeError('Private probe metadata limit reached')
  if not inputs or len(inputs)!=len(outputs):raise ValueError('Probe batch/output count mismatch')
  self.calls+=1;self.images+=len(inputs);self.forward_seconds+=seconds;self.hash_seconds+=hash_seconds;self.input_bytes+=sum(n for _,n in inputs)
  keys=tuple(k for k,_ in inputs);values=tuple(k for k,_ in outputs)
  batch_key=hashlib.sha256(json.dumps(keys,separators=(',',':')).encode()).hexdigest();output_key=hashlib.sha256(json.dumps(values,separators=(',',':')).encode()).hexdigest()
  for (key,_),(output,_)in zip(inputs,outputs):
   if key in self.image_history:
    prev=self.image_history[key];self.image_repeats+=1
    if output!=prev['output']:self.image_conflicts+=1
    if context!=prev['context']:self.cross_context_repeats+=1
   else:self.image_history[key]=dict(output=output,context=context)
  if batch_key in self.batch_history:
   self.batch_repeats+=1;self.repeat_batch_forward_seconds+=seconds
   if output_key!=self.batch_history[batch_key]:self.batch_conflicts+=1
  else:self.batch_history[batch_key]=output_key
  output_bytes=sum(n for _,n in outputs)
  # Estimate storage with an explicit conservative metadata allowance; no output
  # tensors are stored and simulated hits never suppress actual work.
  cost=output_bytes+1024+256*len(inputs)
  for mib,cache in self.caches.items():
   order=cache['order'];limit=mib*1024**2
   if batch_key in order:
    old=order.pop(batch_key);cache['bytes']-=old;cache['hits']+=1;cache['seconds']+=seconds
   if cost<=limit:
    while order and cache['bytes']+cost>limit:cache['bytes']-=order.popitem(last=False)[1]
    order[batch_key]=cost;cache['bytes']+=cost
  if self.path:
   with self.path.open('a',encoding='utf-8')as f:f.write(json.dumps(dict(sequence=self.calls,context=context,input_keys=keys,output_keys=values,batch_key=batch_key,forward_seconds=seconds,input_bytes=sum(n for _,n in inputs),output_bytes=output_bytes))+'\n')
 def run(self,images,call,context):
  started=time.perf_counter();inputs=[tensor_key(x)for x in images];hash_seconds=time.perf_counter()-started
  started=time.perf_counter();results=call();seconds=time.perf_counter()-started
  started=time.perf_counter();outputs=[result_key(x)for x in results];hash_seconds+=time.perf_counter()-started
  self.record(inputs,outputs,context,seconds,hash_seconds)
  return results
 def summary(self):
  return dict(version='1.0.0',calls=self.calls,images=self.images,unique_images=len(self.image_history),image_repeats=self.image_repeats,image_output_conflicts=self.image_conflicts,cross_context_image_repeats=self.cross_context_repeats,unique_ordered_batches=len(self.batch_history),ordered_batch_repeats=self.batch_repeats,ordered_batch_output_conflicts=self.batch_conflicts,forward_seconds=self.forward_seconds,hash_seconds=self.hash_seconds,input_bytes_hashed=self.input_bytes,repeated_batch_measured_forward_seconds=self.repeat_batch_forward_seconds,simulations={str(n):dict(hits=c['hits'],measured_forward_seconds=c['seconds'],ending_bytes=c['bytes'])for n,c in self.caches.items()},reuse_enabled=False,limitations='Repeated-batch time is measured diagnostic call time, not a benchmarked cache saving. Individual image repeats do not establish batch-independent output equality or safe reuse.')
