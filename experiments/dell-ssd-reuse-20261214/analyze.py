from pathlib import Path
from collections import Counter
import json
P=Path(__file__).resolve().parent;D=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellBenchmark\ssd-reuse-20261214-attempt1')
status=json.loads((D/'status.json').read_text());assert status['state']=='complete'
assert len(status['trial_results'])==1 and status['trial_results'][0]['mode']=='profile'
results=status['trial_results'][0]['results'];assert len(results)==3
previous=json.loads((P.parent/'dell-detail-core-20261214/dell-final-status.json').read_text())
expected={r['catalog_id']:r['tensor_input_stats']for r in previous['trial_results'][0]['results']}
cases=[]
for result in results:
 cid=result['catalog_id'];assert result['accepted_packet_exact']and result['compiled_ssd_stats']['fallback']==0
 assert result['tensor_input_stats']==expected[cid],'Prepared inputs differ from prior accepted baseline'
 probe=result['ssd_reuse_probe'];assert not probe['reuse_enabled']and probe['images']==result['tensor_input_stats']['images']
 folder=next(p for p in(D/'profile').glob('slot-*')if json.loads((p/'result.json').read_text())['catalog_id']==cid)
 rows=[json.loads(line)for line in(folder/'ssd-work.jsonl').read_text().splitlines()]
 assert len(rows)==probe['calls']and sum(len(row['input_keys'])for row in rows)==probe['images']
 assert len(rows)==sum(result['tensor_input_stats']['batches'].values())
 contexts=Counter();seen_images={};seen_batches={};image_repeats=batch_repeats=image_conflicts=batch_conflicts=cross=0
 positional={};positional_repeats=positional_conflicts=0;repeated_batches=[]
 for row in rows:
  context=row['context'];contexts[context]+=1;keys=tuple(row['input_keys']);outputs=tuple(row['output_keys'])
  for pos,(key,output)in enumerate(zip(keys,outputs)):
   if key in seen_images:
    old=seen_images[key];image_repeats+=1;image_conflicts+=output!=old[0];cross+=context!=old[1]
   else:seen_images[key]=(output,context)
   bound=(key,len(keys),pos)
   if bound in positional:positional_repeats+=1;positional_conflicts+=output!=positional[bound]
   else:positional[bound]=output
  if keys in seen_batches:
   batch_repeats+=1;batch_conflicts+=outputs!=seen_batches[keys]
   repeated_batches.append(dict(sequence=row['sequence'],context=context,seconds=row['forward_seconds']))
  else:seen_batches[keys]=outputs
 assert (image_repeats,batch_repeats,image_conflicts,batch_conflicts,cross)==(probe['image_repeats'],probe['ordered_batch_repeats'],probe['image_output_conflicts'],probe['ordered_batch_output_conflicts'],probe['cross_context_image_repeats'])
 cases.append(dict(catalog_id=cid,original_packet_exact=True,prior_prepared_inputs_exact=True,seconds=result['seconds'],probe=probe,repeat_image_fraction=image_repeats/probe['images'],repeat_batch_fraction=batch_repeats/probe['calls'],same_size_and_position_image_repeats=positional_repeats,same_size_and_position_output_conflicts=positional_conflicts,contexts=dict(contexts),repeated_batches=repeated_batches))
resources=[json.loads(line)for line in(D/'resources.jsonl').read_text().splitlines()]
api=[json.loads(line)for line in(D/'controller.jsonl').read_text().splitlines()]
out=dict(passed=True,version='1.0.0',workers=3,torch_cv_threads=1,proposal_threads=2,production_changed=False,reuse_enabled=False,original_packets_exact=True,cases=cases,total_images=sum(r['probe']['images']for r in cases),total_calls=sum(r['probe']['calls']for r in cases),total_image_repeats=sum(r['probe']['image_repeats']for r in cases),total_ordered_batch_repeats=sum(r['probe']['ordered_batch_repeats']for r in cases),total_image_output_conflicts=sum(r['probe']['image_output_conflicts']for r in cases),total_ordered_batch_output_conflicts=sum(r['probe']['ordered_batch_output_conflicts']for r in cases),repeated_batch_measured_seconds=sum(r['probe']['repeated_batch_measured_forward_seconds']for r in cases),total_hash_seconds=sum(r['probe']['hash_seconds']for r in cases),dell_minimum_available_gib=min(r['available_physical']for r in resources)/1024**3,api_samples=len(api),api_errors=sum(not r['ok']for r in api),api_max_seconds={ep:max(r['seconds']for r in api if r['endpoint']==ep)for ep in sorted({r['endpoint']for r in api})},limitations=['One passive diagnostic round on three frozen clips; no cache implemented and no measured cache speedup.','Ordered-batch repeat time is diagnostic measured work, not guaranteed recoverable latency.','Single-image repetition does not alone establish batch-independent reuse safety.','Input/output hashing and JSON logging add diagnostic overhead; do not compare this total time with uninstrumented inference.'])
(P/'analysis.json').write_text(json.dumps(out,indent=2));(P/'dell-final-status.json').write_text(json.dumps(status,indent=2))
print(json.dumps(out))
