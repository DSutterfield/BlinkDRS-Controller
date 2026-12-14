"""Restricted SSH verifier gateway 1.3.2, 2026-12-14.

Dedicated Unix account; root-owned forced command/code. No shell, SFTP, live
catalog, arbitrary path, executable upload or production acceptance operation.
Protected receipts attest this SSH role, not independent animal ground truth.
"""
from pathlib import Path
import os,sys,json,time,base64,secrets,signal,argparse,sqlite3,stat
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
 def continuous(self,grant,job):
  if not grant.get('continuous_enabled')or grant.get('pilot_id')!=job['binding']['pilot_id']:return False
  p=self.root/'continuous-health.json'
  try:
   m=p.lstat();v=decode(p.read_bytes())
   return stat.S_ISREG(m.st_mode)and m.st_uid==0 and not m.st_mode&0o022 and v['generation']==grant['pilot_id']and v['ready']is True and 0<=time.time()-v['utc']<90 and time.time()<v['valid_until']
  except(OSError,ValueError,KeyError,TypeError):return False
 def accepted(self,jid):
  if not isinstance(jid,str)or not JOB.fullmatch(jid):raise Rejected('Retention job id')
  cfg=decode((self.root/'gateway.json').read_bytes());path=cfg.get('archive_index')
  if not path:return None
  path=Path(path);m=path.lstat()
  if not stat.S_ISREG(m.st_mode)or m.st_uid!=cfg.get('archive_uid',0)or m.st_mode&0o022:raise Rejected('Archive ledger authority')
  c=sqlite3.connect('file:'+str(path)+'?mode=ro',uri=True,timeout=2)
  try:
   row=c.execute('SELECT packet_sha,nonce,job,accepted_at,archived,result_sha,record_sha FROM jobs WHERE jid=?',(jid,)).fetchone()
   if row is None:return None
   if row[4]:
    record_path=path.parent/'jobs'/(jid+'.json');meta=record_path.lstat()
    if not stat.S_ISREG(meta.st_mode)or meta.st_uid!=cfg.get('archive_uid',0)or meta.st_mode&0o022 or meta.st_size>1024**2:raise Rejected('Archive record authority')
    data=record_path.read_bytes()
    if sha(data)!=row[6]:raise Rejected('Archive record changed')
    record=decode(data)
    if record['packet_sha']!=row[0]:raise Rejected('Archive packet changed')
    for h in set(record['objects'].values()):
     obj=c.execute('SELECT path,bytes FROM objects WHERE sha=?',(h,)).fetchone()
     if obj is None:raise Rejected('Archive object missing')
     target=path.parent/obj[0]
     if target.resolve().parent!=(path.parent/'objects').resolve()or target.is_symlink():raise Rejected('Archive object path')
     m=target.lstat()
     if not stat.S_ISREG(m.st_mode)or m.st_uid!=cfg.get('archive_uid',0)or m.st_mode&0o022 or m.st_size!=obj[1]:raise Rejected('Archive object authority or size')
   return dict(packet_sha256=row[0],nonce=row[1],job=decode(row[2].encode()),accepted_at=row[3],archived=bool(row[4]),result_sha256=row[5],archive_sha256=row[6])
  finally:c.close()
 def pulse(self,op):
  pulse=self.path('state','role-pulse.json');old=decode(pulse.read_bytes())if pulse.exists()else{};atomic(pulse,dict(utc=time.time(),op=op,last_claim_utc=time.time()if op=='claim'else old.get('last_claim_utc',0)))
 def dispatch(self,r):
  config=self.root/'gateway.json'
  if config.exists()and decode(config.read_bytes()).get('mount_required')and not all(os.path.ismount(self.root/n)for n in ('inputs/blobs','results')):raise Rejected('Archive object store unavailable')
  if not isinstance(r,dict):raise Rejected('Request object required')
  op=r.get('op')
  if op in('health','claim','heartbeat','blob','submit','retention','retain_completed'):
   self.pulse(op)
  if op=='retention':
   if set(r)!={'op','seq','job_ids'}or not isinstance(r['job_ids'],list)or len(r['job_ids'])>64:raise Rejected('Retention request bound')
   answer=[]
   for jid in r['job_ids']:
    a=self.accepted(jid)
    answer.append(dict(job_id=jid,accepted=a is not None,**({k:v for k,v in a.items()if k!='job'}if a else{}),**(dict(input_files=a['job']['files'])if a and a['archived']else{})))
   return dict(jobs=answer)
  if op=='retain_completed':
   if set(r)!={'op','seq','job_id','result'}:raise Rejected('Retained output shape')
   a=self.accepted(r['job_id'])
   if a is None:raise Rejected('Pi has not accepted this packet')
   j=a['job']
   if r['result']is None:
    dest=self.path('results',j['job_id']+'.json')
    if dest.exists():return dict(state='retained',sha256=decode(dest.read_bytes())['result_sha256'],no_result=False)
    if not a['archived']:
     state=self.state(j['job_id']);state.update(state='no_completed_output',role=self.role,last_activity=time.time());atomic(self.path('state',j['job_id']+'.json'),state)
    return dict(state='retained',sha256=a['result_sha256'],no_result=True)
   result=bound_result(r['result'],j);digest=sha(canonical(result))
   if a['archived']:
    if digest!=a['result_sha256']:raise Rejected('Different retained output')
    return dict(state='retained',sha256=digest,duplicate=True)
   dest=self.path('results',j['job_id']+'.json')
   if dest.exists():
    old=decode(dest.read_bytes())
    if old['result_sha256']!=digest:raise Rejected('Conflicting retained output')
   else:atomic(dest,dict(schema=1,role=self.role,job_id=j['job_id'],nonce=j['nonce'],binding=j['binding'],result_sha256=digest,result=result,received_utc=time.time(),gateway_version=VERSION,late_retention_only=True))
   state=self.state(j['job_id']);state.update(state='result',role=self.role,result_sha256=digest);atomic(self.path('state',j['job_id']+'.json'),state);return dict(state='retained',sha256=digest)
  if op=='health':
   if set(r)!={'op','seq'}:raise Rejected('Health shape')
   return dict(version=VERSION,role=self.role,mode='pilot-capable',component_version='1.3.2',uid=os.geteuid()if hasattr(os,'geteuid')else None)
  if op=='claim':
   if set(r)!={'op','seq'}:raise Rejected('Claim shape')
   jobs=[]
   for p in (self.root/'inputs/jobs').glob('*.json'):
    try:jobs.append(self.load_job(p.stem))
    except(Rejected,FileNotFoundError):continue
   for j in sorted(jobs,key=lambda j:(j['issued'],j['job_id'])):
    if j['kind']=='live-pilot':
     grant=decode(config.read_bytes())if config.exists()else{}
     if not self.continuous(grant,j)and(grant.get('pilot_id')!=j['binding']['pilot_id']or grant.get('pilot_until',0)<=time.time()):continue
    s=self.state(j['job_id'])
    if s.get('state')in('result','no_completed_output'):continue
    if s.get('state')=='leased'and s['expires']>time.time():continue
    # Retry at most three times; never remove the original request/result.
    attempts=s.get('attempts',0)+1
    if attempts>3:continue
    s=dict(state='leased',lease=secrets.token_hex(32),role=self.role,expires=min(j['expires'],time.time()+900),attempts=attempts,last_activity=time.time(),downloaded_bytes=s.get('downloaded_bytes',0),blob_requests=s.get('blob_requests',0),downloaded_by_sha=s.get('downloaded_by_sha',{}))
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
  s['last_activity']=time.time()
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
 serve(Gateway(a.root,a.role),sys.stdin.buffer,sys.stdout.buffer)


def serve(gateway,reader,writer,soft_limit=1024,hard_limit=1536):
 # A valid job is at most256MiB of chunks plus bounded heartbeats/submission.
 # The512-frame headroom lets it finish. Rotate on the next between-job claim,
 # never intentionally sever a normal leased transfer/native replay/submission.
 last=0
 for index in range(hard_limit):
  signal.alarm(300);line=reader.readline(MAX_FRAME+1);signal.alarm(0)
  if not line:break
  seq=None;rotate=False
  try:
   r=decode(line);seq=integer(r.get('seq'),last+1,last+1);last=seq
   if index>=soft_limit and r.get('op')=='claim'and set(r)=={'op','seq'}:
    gateway.pulse('claim');value=dict(job=None,rotate_connection=True);rotate=True
   else:value=gateway.dispatch(r)
   answer=dict(seq=seq,ok=True,value=value)
  except Exception as e:answer=dict(seq=seq,ok=False,error=type(e).__name__)
  writer.write(canonical(answer)+b'\n');writer.flush()
  if rotate:break
if __name__=='__main__':main()
