"""Ready receipt scheduling1.1.0,2026-12-14. Advisory only; never accepts a result."""
from pathlib import Path
import os,stat,time,json
from verifier_wire import canonical,decode,sha,valid_job,atomic,MAX_FRAME

YIELD_SECONDS=60
PENDING_GRACE_SECONDS=10

def ready_peer(c,provider,current_cid,now,include_pending=False):
 """Find a ready result, or an eligible pending peer for native admission grace."""
 candidates=[]
 for f in list(provider.state.glob('*/job.json'))[:9]:
  try:
   if f.parent.is_symlink()or f.is_symlink()or f.stat().st_size>65536:continue
   j=valid_job(decode(f.read_bytes(),65536),now);b=j['binding']
   if j['kind']!='live-pilot'or b['pilot_id']!=provider.cfg['pilot_id']or b['catalog_id']==current_cid or b['packet_sha256']!=f.parent.name:continue
   mf=f.parent/'manifest.json'
   if mf.is_symlink()or mf.stat().st_size>1024**2:continue
   m=decode(mf.read_bytes(),1024**2)
   if sha(canonical(m))!=b['manifest_sha256']or m['catalog_id']!=b['catalog_id']:continue
   row=c.execute('SELECT status,expires,owner,manifest,catalog_id FROM pc_helper_leases WHERE token=?',(m['token'],)).fetchone()
   if row is None or row[0]!='leased'or row[1]<=now or row[2]not in{'DRS01_SVR-slot-'+str(i)for i in range(1,4)}or row[4]!=b['catalog_id']or canonical(decode(row[3].encode()))!=canonical(m):continue
   # Presence is an admission hint, not verification. The usual reader still
   # validates the entire role receipt, nonce, proofs and current revisions.
   receipt=provider.root/'results'/(j['job_id']+'.json')
   try:s=receipt.lstat()
   except FileNotFoundError:
    if include_pending and now<min(j['issued']+provider.cfg.get('wait_seconds',900),provider.cfg['until']-60):candidates.append((1,j['issued'],b['catalog_id']))
    continue
   if not stat.S_ISREG(s.st_mode)or s.st_uid!=provider.cfg['receipt_uid']or s.st_mode&0o022 or not 0<s.st_size<=MAX_FRAME:continue
   candidates.append((0,s.st_mtime,b['catalog_id']))
  except(OSError,ValueError,TypeError,KeyError):continue
 return(min(candidates)[2],min(candidates)[0]==0)if candidates else None

def defer_to_ready(c,packet,data,manifest,provider,allow_pending=False):
 """Release the caller's gate for up to60s total per packet; keep every byte."""
 from pc_helper_queue import VerificationPending,Paused
 try:
  cfg=provider.cfg;now=time.time()
  if cfg.get('async_wait')is not True or now+60>=cfg['until']or(provider.state/'quality-stop.json').exists()or not provider.supported(c,packet):return
  candidate=ready_peer(c,provider,manifest['catalog_id'],now,include_pending=allow_pending)
  if candidate is None:return
  peer,is_ready=candidate;window=YIELD_SECONDS if is_ready else PENDING_GRACE_SECONDS
  digest=sha(data);folder=provider.state/'ready-priority';folder.mkdir(mode=0o750,exist_ok=True);p=folder/(digest+'.json')
  if p.exists():
   v=decode(p.read_bytes(),4096)
   if v.get('pilot_id')!=cfg['pilot_id']or v.get('packet_sha256')!=digest or not 0<=now-v['started']<window:return
  else:
   if len(list(folder.glob('*.json')))>=32:return
   atomic(p,dict(version='1.1.0',pilot_id=cfg['pilot_id'],packet_sha256=digest,token=packet['token'],catalog_id=manifest['catalog_id'],started=now));p.chmod(0o600)
  if not provider.ready():raise Paused('Controller priority; ready receipt and original packet retained')
  provider.event('ready_peer_yield'if is_ready else'native_peer_grace',catalog_id=manifest['catalog_id'],ready_catalog_id=peer)
  raise VerificationPending('Dell verification gets bounded admission priority; retain exact native packet')
 except(VerificationPending,Paused):raise
 except Exception:return # Scheduling metadata may defer, never invalidate work.
