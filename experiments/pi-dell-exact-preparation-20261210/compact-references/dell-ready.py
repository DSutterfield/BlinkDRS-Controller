from pathlib import Path
import json,time,hashlib,subprocess
P=Path(__file__).resolve().parent;R=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellAnalyzer');S=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellBenchmark\runtime\source');SH=Path(r'\\DRS01_SVR\Users\DanSu\Documents\SharedFiles\Dell-Analyzer-Service')
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
c=read(R/'config.json');s=read(R/'server-status.json');h=read(R/'data/status.json');m=read(R/'package-hashes.json')
assert c['enabled']and c['max_slots']==3 and c['route_ai_threads']==1 and c['proposal_ai_threads']==2
assert s['state']=='enabled'and s['helper_pid']==h['pid']and h['state']=='running'and time.time()-s['utc']<20 and time.time()-h['updated_at']<20
assert not s['helper_status_read']['stale']and s['helper_status_read']['error']is None
assert len(h['slots'])==3 and all(v['alive']for v in h['slots'].values())
assert len(c['source_sha256'])==172 and all(sha(S/n)==v for n,v in c['source_sha256'].items())
assert m['components']['controller']=='1.2.140'and all(sha(R/n)==v and sha(SH/n)==v for n,v in m['files'].items())
ready=[]
for n in range(1,4):
 lines=(R/'data/logs'/('slot-'+str(n)+'.log')).read_text(encoding='utf-8-sig').splitlines();assert sum('Ready: slot 'in l for l in lines)>read(P/'ready-log-before.json')[str(n)],'Worker model startup not ready yet';last=next(l for l in reversed(lines)if 'Ready: slot 'in l);assert 'Torch 1 / OpenCV 1 threads'in last;ready.append(last)
proof=dict(ready_log_lines=ready,passed=True,utc=time.time(),helper_pid=h['pid'],slots=h['slots'],workers=3,torch_threads=1,proposal_threads=2,source_pins=172,package_hashes=len(m['files']),components=m['components'],monitor_pid=s['pid'])
(P/'dell-ready-proof.json').write_text(json.dumps(proof,indent=2));subprocess.run(['dotnet','C:/Users/DanSu/Documents/Codex/2026-10-16/mo/work/remote/bin/Debug/net10.0-windows/Remote.dll','upload',str(P/'dell-ready-proof.json'),'/home/dan/BlinkDVR/.deployment-checks/pi-compact-references-20261210/dell-ready-proof.json'],check=True);print(json.dumps(proof))
