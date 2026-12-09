"""BlinkDRS one-night read-only observer 1.1.0, updated 2026-12-09."""
from pathlib import Path
from urllib.request import urlopen
from datetime import datetime,timezone
import argparse,json,sqlite3,time,os,hashlib

def atomic(path,value):
 tmp=path.with_suffix(path.suffix+'.partial');tmp.write_text(json.dumps(value,indent=2));tmp.replace(path)
def read_group(path):
 out={}
 for name in ('memory.current','memory.peak','memory.events','memory.max','memory.swap.max','cpu.max','cgroup.procs'):
  try:out[name]=(path/name).read_text().strip()
  except OSError:pass
 return out
def api(endpoint):
 t=time.monotonic()
 try:
  with urlopen('http://127.0.0.1:8000/api/v1/'+endpoint,timeout=3)as r:v=json.load(r)
  return dict(seconds=time.monotonic()-t,ok=True,payload=v)
 except Exception as e:return dict(seconds=time.monotonic()-t,ok=False,error=type(e).__name__)
def database(config,cutoff=False):
 with sqlite3.connect(Path(config['db']).as_uri()+'?mode=ro',uri=True,timeout=1)as c:
  c.row_factory=sqlite3.Row
  low=config['window_start_utc'] if cutoff else max(config['window_start_utc'],time.time()-180)
  rows=[dict(r)for r in c.execute("SELECT token,catalog_id,owner,accepted_at FROM pc_helper_leases WHERE status='accepted'AND accepted_at>=? AND accepted_at<? ORDER BY accepted_at",(low,config['window_end_utc']))]
  result=dict(accepted=rows,active=[dict(r)for r in c.execute("SELECT catalog_id,owner,expires FROM pc_helper_leases WHERE status='leased'AND expires>?",(time.time(),))])
  idx=c.execute("SELECT sql FROM sqlite_master WHERE name='catalog_confirmed_unassigned_lookup'").fetchone();result['index_definition']=idx[0]if idx else None
  if cutoff:
   lo=datetime.fromtimestamp(config['window_start_utc'],timezone.utc).strftime('%Y-%m-%d %H:%M:%S');hi=datetime.fromtimestamp(config['window_end_utc'],timezone.utc).strftime('%Y-%m-%d %H:%M:%S')
   result['failed_jobs']=[dict(r)for r in c.execute("SELECT catalog_id,state,message,updated_at FROM identity_analysis_jobs WHERE state='failed'AND updated_at>=? AND updated_at<=?",(lo,hi))]
  return result

def main():
 p=argparse.ArgumentParser();p.add_argument('--config',required=True);p.add_argument('--once',action='store_true');args=p.parse_args();cp=Path(args.config);cfg=json.loads(cp.read_text());root=cp.parent
 assert cfg['db']=='/home/dan/BlinkDVR/blink_catalog.db' and os.path.ismount('/home/dan/BlinkDVR')
 if time.time()>=cfg['stop_utc']:return
 keys={'BLINK_AI_THREADS','BLINK_AI_CV_THREADS','BLINK_PROPOSAL_THREADS','OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','BLINK_ROUTE_SOURCE_IO_SECONDS','BLINK_PREPARED_IDENTITY_SCORING','BLINK_ROUTE_VALIDATION_CACHE_MB'}
 cutoff_done=(root/'cutoff-snapshot.json').exists();iteration=0
 while time.time()<cfg['stop_utc']:
  now=time.time();row=dict(utc=now,boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),in_window=cfg['window_start_utc']<=now<cfg['window_end_utc'],api={})
  # Measure before /proc scanning, with a fresh CPU budget after each sleep.
  row['api']['health']=api('health')
  for ep in ('liveview/status','liveview/recording'):row['api'][ep]=api(ep)
  if iteration%5==0:
   val=api('clips?limit=20');val.pop('payload',None);row['api']['clips?limit=20']=val
  row['available_bytes']=int(next(l for l in Path('/proc/meminfo').read_text().splitlines()if l.startswith('MemAvailable:')).split()[1])*1024
  row['temperature_c']=int(Path('/sys/class/thermal/thermal_zone0/temp').read_text())/1000
  row['services']={name:read_group(Path('/sys/fs/cgroup/system.slice')/(name+'.service'))for name in ('blink-dvr','blink-identity','blink-pi-standby')}
  hc=json.loads(Path('/home/dan/.local/share/BlinkDRS/pc-helper/config.json').read_text());row['operator_settings']={k:hc.get(k)for k in ('max_slots','prepared_identity_scoring','validation_frame_cache_mb','validation_cache_audit_directory')};row['operator_settings']['claims_paused']=Path('/home/dan/.local/share/BlinkDRS/pc-helper/claims-paused').exists()
  row['user_parent']=read_group(Path('/sys/fs/cgroup/user.slice/user-1000.slice/user@1000.service'));row['processes']=[]
  for d in Path('/proc').iterdir():
   if not d.name.isdigit():continue
   try:
    argv=(d/'cmdline').read_bytes().split(b'\0')
    script=next((x for x in argv[:3]if x.endswith(b'pc_helper_bridge.py')or x.endswith(b'pi_fallback_worker.py')),None)
    if script is None:continue
    env={k:v for s in(d/'environ').read_bytes().split(b'\0')if b'='in s for k,v in[s.decode(errors='replace').split('=',1)]if k in keys}
    group=(d/'cgroup').read_text().split('0::',1)[1].strip();g=Path('/sys/fs/cgroup')/group.lstrip('/');rss=int(next(l for l in(d/'status').read_text().splitlines()if l.startswith('VmRSS:')).split()[1])*1024
    row['processes'].append(dict(pid=int(d.name),script=Path(script.decode()).name,rss_bytes=rss,environment=env,cgroup=group,limits=read_group(g)))
   except(OSError,StopIteration,IndexError):pass
  try:
   row['database']=database(cfg)
   for record in row['database']['accepted']:
    with(root/'accepted-observations.jsonl').open('a')as f:f.write(json.dumps(dict(observed_utc=now,**record))+'\n')
  except Exception as e:row['database_error']=type(e).__name__
  if args.once:atomic(root/'preflight-sample.json',row);return
  with(root/'samples.jsonl').open('a')as f:f.write(json.dumps(row)+'\n')
  atomic(root/'last-sample.json',dict(utc=now,in_window=row['in_window'],health_ok=row['api']['health']['ok']))
  if not cutoff_done and time.time()>=cfg['window_end_utc']:
   try:
    snap=database(cfg,True);snap.update(captured_utc=time.time(),window_start_utc=cfg['window_start_utc'],window_end_utc=cfg['window_end_utc']);atomic(root/'cutoff-snapshot.json',snap);cutoff_done=True
   except Exception as e:atomic(root/'cutoff-error.json',dict(utc=time.time(),error=type(e).__name__))
  iteration+=1;now=time.time();wake=min(now+60,cfg['stop_utc'])
  for boundary in (cfg['window_start_utc'],cfg['window_end_utc']):
   if boundary>now:wake=min(wake,boundary)
  time.sleep(max(.1,wake-now))
 atomic(root/'complete.json',dict(version='1.0.0',finished_utc=time.time(),cutoff_snapshot_written=cutoff_done))
def finish_owned_audit():
 import sys
 cp=Path(sys.argv[sys.argv.index('--config')+1]);cfg=json.loads(cp.read_text());p=cp.parent
 if time.time()<cfg['window_end_utc']:return
 h=Path('/home/dan/.local/share/BlinkDRS/pc-helper/config.json');c=json.loads(h.read_text());owned=c.get('validation_cache_audit_directory')==cfg['audit_directory']
 if owned:
  c['validation_cache_audit_directory']='';t=h.with_name('config.overnight-finish.json');t.write_text(json.dumps(c,indent=2));os.chmod(t,0o600);os.replace(t,h)
 atomic(p/'audit-cleanup.json',dict(utc=time.time(),owned_directory_cleared=owned,current_audit_directory=c.get('validation_cache_audit_directory'),prepared_scoring=c.get('prepared_identity_scoring'),cache_mb=c.get('validation_frame_cache_mb'),never_cancelled_work=True))
if __name__=='__main__':
 main()
 finish_owned_audit()

