"""Restricted SSH verifier gateway 1.2.1, 2026-12-13.

Dedicated Unix account; root-owned forced command/code. No shell, SFTP, live
catalog, arbitrary path, executable upload or production acceptance operation.
Protected receipts attest this SSH role, not independent animal ground truth.
"""
from pathlib import Path
import os,sys,json,time,base64,secrets,signal,argparse
if os.name!='nt':import fcntl
from verifier_wire import *

class Gateway:
 def __init__(self,root,role):self.root=Path(root);self.role=role
 def path(self,kind,name):
  root=(self.root/kind).resolve();p=root/name
  if p.is_symlink()or p.resolve().parent!=root:raise Rejected('Unsafe spool path')
  return p
 def load_job(self,jid,fresh=True):
  if not isinstance(jid,str)or not JOB.fullmatch(jid):raise Rejected('Invalid job id')
  return valid_job(decode(self.path('inputs/jobs',jid+'.json').read_bytes()),time.time() if fresh else None)
 def state(self,jid):
  p=self.path('state',jid+'.json');return decode(p.read_bytes())if p.exists()else dict(state='issued')
 def lease(self,r):
  j=self.load_job(r.get('job_id'));s=self.state(j['job_id'])
  if s.get('state')!='leased'or s.get('lease')!=r.get('lease')or s.get('role')!=self.role or s['expires']<=time.time():raise Rejected('Lease no longer owned')
  return j,s
 def dispatch(self,r):
  config=self.root/'gateway.json'
  if config.exists()and decode(config.read_bytes()).get('mount_required')and not all(os.path.ismount(self.root/n)for n in ('inputs/blobs','results')):raise Rejected('Archive object store unavailable')
  if not isinstance(r,dict):raise Rejected('Request object required')
  op=r.get('op')
  if op=='health':
   if set(r)!={'op','seq'}:raise Rejected('Health shape')
   return dict(version=VERSION,role=self.role,mode='pilot-capable',component_version='1.2.1',uid=os.geteuid()if hasattr(os,'geteuid')else None)
  if op=='claim':
   if set(r)!={'op','seq'}:raise Rejected('Claim shape')
   jobs=[]
   for p in (self.root/'inputs/jobs').glob('*.json'):
    try:jobs.append(self.load_job(p.stem))
    except Rejected:continue
   for j in sorted(jobs,key=lambda j:(j['issued'],j['job_id'])):
    if j['kind']=='live-pilot':
     grant=decode(config.read_bytes())if config.exists()else{}
     if grant.get('pilot_id')!=j['binding']['pilot_id']or grant.get('pilot_until',0)<=time.time():continue
    s=self.state(j['job_id'])
    if s.get('state')=='result':continue
    if s.get('state')=='leased'and s['expires']>time.time():continue
    # Retry at most three times; never remove the original request/result.
    attempts=s.get('attempts',0)+1
    if attempts>3:continue
    s=dict(state='leased',lease=secrets.token_hex(32),role=self.role,expires=min(j['expires'],time.time()+900),attempts=attempts,downloaded_bytes=s.get('downloaded_bytes',0),blob_requests=s.get('blob_requests',0),downloaded_by_sha=s.get('downloaded_by_sha',{}))
    atomic(self.path('state',j['job_id']+'.json'),s);return dict(job=j,lease=s['lease'])
   return dict(job=None)
  if op=='submit':
   oldjob=self.load_job(r.get('job_id'),fresh=False);oldstate=self.state(oldjob['job_id'])
   if oldstate.get('state')=='result':
    if set(r)!={'op','seq','job_id','lease','result'}or oldstate.get('lease')!=r.get('lease')or oldstate.get('role')!=self.role:raise Rejected('Retained receipt ownership')
    result=bound_result(r['result'],oldjob);digest=sha(canonical(result))
    if digest!=oldstate['result_sha256']:raise Rejected('Conflicting retained result')
    return dict(state='retained',sha256=digest,duplicate=True)
  j,s=self.lease(r)
  if op=='heartbeat':
   if set(r)!={'op','seq','job_id','lease'}:raise Rejected('Heartbeat shape')
   s['expires']=min(j['expires'],time.time()+900);atomic(self.path('state',j['job_id']+'.json'),s);return dict(state='leased')
  if op=='blob':
   if set(r)!={'op','seq','job_id','lease','sha256','offset','length'}:raise Rejected('Download shape')
   h=r['sha256'];meta=next((v for v in j['files'].values()if v['sha256']==h),None)
   if meta is None:raise Rejected('Blob not in leased input set')
   offset=integer(r['offset'],0,meta['bytes']);length=integer(r['length'],1,CHUNK)
   p=self.path('inputs/blobs',h)
   if p.stat().st_size!=meta['bytes']:raise Rejected('Blob size changed')
   with p.open('rb')as f:f.seek(offset);data=f.read(min(length,meta['bytes']-offset))
   s['downloaded_bytes']=s.get('downloaded_bytes',0)+len(data);s['blob_requests']=s.get('blob_requests',0)+1;s.setdefault('downloaded_by_sha',{});s['downloaded_by_sha'][h]=s['downloaded_by_sha'].get(h,0)+len(data);atomic(self.path('state',j['job_id']+'.json'),s)
   return dict(offset=offset,data=base64.b64encode(data).decode(),total=meta['bytes'])
  if op=='submit':
   if set(r)!={'op','seq','job_id','lease','result'}:raise Rejected('Submit shape')
   result=bound_result(r['result'],j);raw=canonical(result);digest=sha(raw);dest=self.path('results',j['job_id']+'.json')
   if dest.exists():
    old=decode(dest.read_bytes())
    if old['result_sha256']!=digest:raise Rejected('Conflicting retained result')
   else:atomic(dest,dict(schema=1,role=self.role,job_id=j['job_id'],nonce=j['nonce'],binding=j['binding'],result_sha256=digest,result=result,received_utc=time.time(),gateway_version=VERSION,transfer=dict(bytes=s.get('downloaded_bytes',0),requests=s.get('blob_requests',0),by_sha=s.get('downloaded_by_sha',{}))))
   s['state']='result';s['result_sha256']=digest;atomic(self.path('state',j['job_id']+'.json'),s)
   return dict(state='retained',sha256=digest)
  raise Rejected('Unknown operation')

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--root',required=True);parser.add_argument('--role',required=True);a=parser.parse_args()
 if os.environ.get('SSH_ORIGINAL_COMMAND')!='blink-verifier-v1':raise SystemExit('Restricted verifier command required')
 cfg=decode((Path(a.root)/'gateway.json').read_bytes())
 if os.geteuid()!=cfg['uid']or a.role!=cfg['role']:raise SystemExit('Verifier role mismatch')
 os.umask(0o027)
 lock=(Path(a.root)/'state/connection.lock').open('a')
 try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 except BlockingIOError:raise SystemExit('Verifier connection already active')
 gateway=Gateway(a.root,a.role);last=0
 for _ in range(1024):
  signal.alarm(300);line=sys.stdin.buffer.readline(MAX_FRAME+1);signal.alarm(0)
  if not line:break
  seq=None
  try:
   r=decode(line);seq=integer(r.get('seq'),last+1,last+1);last=seq
   answer=dict(seq=seq,ok=True,value=gateway.dispatch(r))
  except Exception as e:answer=dict(seq=seq,ok=False,error=type(e).__name__)
  sys.stdout.buffer.write(canonical(answer)+b'\n');sys.stdout.buffer.flush()
if __name__=='__main__':main()
