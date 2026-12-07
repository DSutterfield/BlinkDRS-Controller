from pathlib import Path
import json,sys,os,time,importlib.util,resource
P=Path(__file__).resolve().parent;sys.path.insert(0,str(P/'source'));os.environ.update(json.loads((P/'route-environment.json').read_text()));os.environ['BLINK_SOURCE_FFMPEG']=str(P/'source/source-renderer/ffmpeg');os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
from pc_helper_wire import decode,canonical,encode_rows,sha
import subject_type_check as st
import pc_helper_route_transfer as candidate
old=(P/'source/pc_helper_route_transfer.py').read_text();a=old.index('    presence_cache={}');b=old.index('    presence.evidence=',a);old=old[:a]+'''    def presence(jpeg):
        item=proof['presence'].get(sha(jpeg))
        if item is None:raise ValueError('Missing source-bound presence feature')
        ranks=rank_types(refs,item['embedding'],item['embedding_model'])
        from route_species import presence_result
        return presence_result(ranks,item['quality_score'])
'''+old[b:];spec=importlib.util.spec_from_loader('typing_fixed_baseline',loader=None);baseline=importlib.util.module_from_spec(spec);exec(compile(old,'typing_fixed_baseline','exec'),baseline.__dict__)
real=st.rank_types;calls=[0]
def rank(*a,**k):calls[0]+=1;return real(*a,**k)
st.rank_types=rank;results=[];expected=None
cid=39336;T=P/'validation'/f'fresh-slot3-0-{cid}-packet';mfile=next((T/'outgoing').glob('*/manifest.json'));manifest=json.loads(mfile.read_text());refs=mfile.parent/'references.sqlite';packet,obs=decode((P/'inbox'/f'fresh-slot3-0-{cid}-packet.json').read_bytes())
for role,module in [('baseline',baseline),('candidate',candidate),('candidate',candidate),('baseline',baseline)]:
 calls[0]=0;t=time.perf_counter();ct=time.process_time();child=resource.getrusage(resource.RUSAGE_CHILDREN);childcpu=child.ru_utime+child.ru_stime;out=module.replay(packet,obs,manifest,P/'archive'/f'{cid}.mp4',refs,identity_db=refs);elapsed=time.perf_counter()-t;cpu=time.process_time()-ct;child=resource.getrusage(resource.RUSAGE_CHILDREN);childcpu=child.ru_utime+child.ru_stime-childcpu;digest=sha(canonical(encode_rows(out,True)));assert expected in(None,digest);expected=digest
 row=dict(role=role,seconds=elapsed,parent_cpu_seconds=cpu,child_cpu_seconds=childcpu,total_cpu_seconds=cpu+childcpu,type_comparisons=calls[0],exact_output_sha256=digest,passed=True);results.append(row);(P/'evidence/presence-benchmark.json').write_text(json.dumps(results,indent=2));print(json.dumps(row),flush=True)

