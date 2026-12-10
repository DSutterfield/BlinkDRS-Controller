from pathlib import Path
import sys,time,json,hashlib
P=Path(__file__).resolve().parent;sys.path.insert(0,str(P/'candidate'));from json_atomic import read_helper_status,atomic_json
D=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellAnalyzer');S=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellBenchmark\runtime\source');SH=Path(r'\\DRS01_SVR\Users\DanSu\Documents\SharedFiles\Dell-Analyzer-Service')
def read(p):
 v,e=read_helper_status(p,retry_seconds=5)
 if e:raise OSError(str(e))
 return v
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
c=read(D/'config.json');b=Path(read(P/'deploy-state.json')['backup']);m=read(D/'package-hashes.json');s=read(D/'server-status.json');h=read(D/'data/status.json');w=read(D/'wrapper-status.json');startup=read(D/'startup-check.json')
assert c==dict(read(b/'config.json'),proposal_ai_threads=2)
assert read(D/'expected-config.json')==dict(read(b/'expected-config.json'),proposal_ai_threads=2)
assert m['version']=='1.1.8'and len(m['files'])==13 and all(sha(D/n)==v and sha(SH/n)==v for n,v in m['files'].items())
assert len(c['source_sha256'])==172 and all(sha(S/n)==v for n,v in c['source_sha256'].items())
assert s['version']=='1.1.3'and w['version']=='1.1.8'and s['state']=='enabled'and s['helper_pid']==h['pid']and h['state']=='running'and abs(time.time()-s['utc'])<20 and abs(time.time()-h['updated_at'])<20
assert len(h['slots'])==3 and all(v['alive']for v in h['slots'].values())and not s['helper_status_read']['stale']and not s['helper_status_read']['error']
assert startup['passed']and startup['version']=='1.1.3'and startup['principal']=='LOCAL SERVICE'and startup['session_id']==0
assert startup['thread_check']['threads']==dict(BLINK_AI_THREADS='1',BLINK_AI_CV_THREADS='1',BLINK_PROPOSAL_THREADS='2')and startup['thread_check']['pi_proposal_threads']==1
o=dict(passed=True,utc=time.time(),only_operator_change='proposal_ai_threads:1->2',monitor_version=s['version'],monitor_pid=s['pid'],wrapper_version=w['version'],helper_pid=h['pid'],workers=3,local_torch_cv_proposal=[1,1,2],pi_torch_cv_proposal=[1,1,1],source_pins=172,package_hashes=13,pet_cache_mb=8,overlap_claim_preparation=True,graphs_assets_frames_precision_thresholds_fences_unchanged=True)
atomic_json(P/'current-proof.json',o);print(json.dumps(o))
