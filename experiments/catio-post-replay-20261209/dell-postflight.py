from pathlib import Path
import json,time,hashlib,collections,datetime
P=Path(__file__).resolve().parent;D=P/'live';R=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellAnalyzer');SH=Path(r'\\DRS01_SVR\Users\DanSu\Documents\SharedFiles\Dell-Analyzer-Service')
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
cfg=read(D/'config.json');lo=cfg['window_start_utc'];hi=cfg['window_end_utc'];rows=[];partial=0
for line in(R/'data/rpc-events.jsonl').read_text(encoding='utf-8-sig').splitlines():
 try:rows.append(json.loads(line))
 except ValueError:partial+=1
bounded=[r for r in rows if lo<=r['utc']<hi];tokens={r['token']for r in read(P/'postflight.json')['accepted']};claims=[r for r in rows if r.get('action')=='claim'and r.get('token')in tokens];(D/'dell-rpc-events.jsonl').write_text(''.join(json.dumps(r)+'\n'for r in bounded));(D/'dell-claim-context.json').write_text(json.dumps(claims,indent=2))
proof=read(P/'dell-ready-proof.json');ready=datetime.datetime.strptime(proof['ready_log_lines'][-1][:23],'%Y-%m-%d %H:%M:%S,%f').replace(tzinfo=datetime.timezone.utc).timestamp();offset=round((proof['utc']-ready)/3600)*3600;assert abs(proof['utc']-ready-offset)<120;logs=[]
for n in range(1,4):
 for f in(R/'data/logs').glob('slot-'+str(n)+'.log*'):
  for l in f.read_text(encoding='utf-8-sig',errors='replace').splitlines():
   try:t=datetime.datetime.strptime(l[:23],'%Y-%m-%d %H:%M:%S,%f').replace(tzinfo=datetime.timezone.utc).timestamp()+offset
   except ValueError:continue
   if lo<=t<hi:logs.append(dict(utc=t,slot=n,line=l))
(D/'dell-slot-logs.json').write_text(json.dumps(logs,indent=2));c=read(R/'config.json');s=read(R/'server-status.json');h=read(R/'data/status.json');m=read(R/'package-hashes.json');assert all(hashlib.sha256((R/n).read_bytes()).hexdigest()==v and hashlib.sha256((SH/n).read_bytes()).hexdigest()==v for n,v in m['files'].items());assert c['enabled']and c['max_slots']==3 and c['route_ai_threads']==1 and c['proposal_ai_threads']==1 and len(h['slots'])==3 and all(v['alive']for v in h['slots'].values());assert m['components']['controller']=='1.2.139';assert time.time()-h['updated_at']<60
lease=read(P/'lease.json');original=R/'data'/('slot-'+lease['owner'].rsplit('-',1)[1])/lease['token'];out=dict(utc=time.time(),workers=3,torch_threads=1,proposal_threads=1,helper_pid=h['pid'],slots=h['slots'],monitor_pid=s['pid'],status_age_seconds=time.time()-h['updated_at'],components=m['components'],package_hashes_verified=len(m['files']),original_completed_packet_present=(original/'pending-result.json').is_file(),original_receipt_present=(original/'receipt.json').is_file(),partial_rpc_lines=partial);(P/'dell-postflight.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))

out['original_completed_packet_sha_exact']=hashlib.sha256((original/'pending-result.json').read_bytes()).hexdigest()==read(P/'packet-sha.json')['sha256'];assert out['original_completed_packet_sha_exact'];(P/'dell-postflight.json').write_text(json.dumps(out,indent=2))
