"""Continuous verifier evidence store1.1.1,2026-12-14.

Root custodian only. Accepted packet/receipt/input bytes are archived durably
before any disposable working copies become eligible for reclamation.
"""
from pathlib import Path
import sqlite3,json,time,hashlib,gzip,os,stat,shutil,contextlib
if os.name!='nt':import fcntl
from verifier_wire import canonical,decode,sha,atomic,HEX,JOB,MAX_FRAME,Rejected,valid_job

def digest(path):
 h=hashlib.sha256()
 fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
 with os.fdopen(fd,'rb')as f:
  if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):raise Rejected('Nonregular input')
  for b in iter(lambda:f.read(1024**2),b''):h.update(b)
 return h.hexdigest()

def syncdir(path):
 fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
 try:os.fsync(fd)
 finally:os.close(fd)

def protected(path,uid=0):
 s=Path(path).lstat()
 if not stat.S_ISREG(s.st_mode)or s.st_uid!=uid or s.st_mode&0o022:raise Rejected('Unprotected custodian metadata')
 return s

class Store:
 def __init__(self,root,state,archive,db,generation,uid=0,gid=1000,budget=128*1024**3,progress=None):
  self.progress=progress or(lambda:None)
  self.root=Path(root).resolve();self.state=Path(state).resolve();self.archive=Path(archive).resolve();self.db=Path(db);self.generation=generation;self.uid=uid;self.gid=gid;self.budget=budget
  for p in(self.archive,self.archive/'objects',self.archive/'jobs'):
   p.mkdir(mode=0o750,exist_ok=True)
   if p.is_symlink():raise Rejected('Archive symlink')
   if os.geteuid()==0:os.chown(p,uid,gid)
   p.chmod(0o2750)
  self.index=self.archive/'index.sqlite'
  with self.connect()as c:
   c.executescript('CREATE TABLE IF NOT EXISTS objects(sha TEXT PRIMARY KEY,path TEXT NOT NULL,bytes INTEGER NOT NULL,raw_bytes INTEGER NOT NULL,stored_sha TEXT NOT NULL);CREATE TABLE IF NOT EXISTS jobs(jid TEXT PRIMARY KEY,packet_sha TEXT NOT NULL,nonce TEXT NOT NULL,job TEXT NOT NULL,accepted_at REAL NOT NULL,archived INTEGER NOT NULL DEFAULT 0,result_sha TEXT,record_sha TEXT);')
  with self.connect()as c:
   if 'reclaimed'not in{r[1]for r in c.execute('PRAGMA table_info(jobs)')}:c.execute('ALTER TABLE jobs ADD COLUMN reclaimed INTEGER NOT NULL DEFAULT 0')
  lock=self.root/'inputs/producer.lock';lock.touch(exist_ok=True);lock.chmod(0o660)
  if os.geteuid()==0:os.chown(lock,0,1000)
  self.index.chmod(0o640)
  if os.geteuid()==0:os.chown(self.index,uid,gid)
 @contextlib.contextmanager
 def connect(self):
  c=sqlite3.connect(self.index,timeout=3);c.execute('PRAGMA synchronous=FULL')
  try:
   with c:yield c
  finally:c.close()
 def used(self):
  with self.connect()as c:return c.execute('SELECT coalesce(sum(bytes),0)FROM objects').fetchone()[0]+self.index.stat().st_size+sum(p.stat().st_size for p in(self.archive/'jobs').glob('*.json'))+sum(p.stat().st_size for p in(self.archive/'objects').glob('*.partial'))
 def object(self,source,expected=None):
  self.progress();source=Path(source);meta=source.lstat()
  if not stat.S_ISREG(meta.st_mode):raise Rejected('Unsafe archival source')
  h=digest(source)
  if expected is not None and h!=expected:raise Rejected('Accepted input changed before archival')
  with self.connect()as c:old=c.execute('SELECT path,bytes,stored_sha FROM objects WHERE sha=?',(h,)).fetchone()
  if old:
   p=self.archive/old[0];protected(p,self.uid)
   if p.stat().st_size!=old[1]or digest(p)!=old[2]:raise Rejected('Archived object changed')
   return h
  p=self.archive/'objects'/(h+'.gz')
  if p.exists():
   protected(p,self.uid);check=hashlib.sha256();size=0
   with gzip.open(p,'rb')as f:
    for b in iter(lambda:f.read(1024**2),b''):check.update(b);size+=len(b)
   if check.hexdigest()!=h or size!=meta.st_size:raise Rejected('Orphaned archive object integrity')
   with self.connect()as c:c.execute('INSERT OR IGNORE INTO objects VALUES(?,?,?,?,?)',(h,str(p.relative_to(self.archive)),p.stat().st_size,size,digest(p)))
   return h
  if self.used()+meta.st_size+1024**2>self.budget:raise Rejected('Completed evidence archive budget reached')
  tmp=p.with_suffix('.partial');tmp.unlink(missing_ok=True)
  hashed=hashlib.sha256()
  fd=os.open(source,os.O_RDONLY|os.O_NOFOLLOW)
  with os.fdopen(fd,'rb')as src,tmp.open('xb')as out:
   if not stat.S_ISREG(os.fstat(src.fileno()).st_mode):raise Rejected('Nonregular input')
   with gzip.GzipFile(fileobj=out,mode='wb',compresslevel=1,mtime=0)as gz:
    for b in iter(lambda:src.read(1024**2),b''):self.progress();hashed.update(b);gz.write(b)
   out.flush();os.fsync(out.fileno())
  if hashed.hexdigest()!=h:raise Rejected('Input changed during archival')
  tmp.chmod(0o640)
  if os.geteuid()==0:os.chown(tmp,self.uid,self.gid)
  os.replace(tmp,p);syncdir(p.parent)
  with self.connect()as c:c.execute('INSERT OR IGNORE INTO objects VALUES(?,?,?,?,?)',(h,str(p.relative_to(self.archive)),p.stat().st_size,meta.st_size,digest(p)))
  return h
 def lease(self,manifest,packet_sha):
  with sqlite3.connect('file:'+str(self.db)+'?mode=ro',uri=True,timeout=3)as c:
   r=c.execute('SELECT status,result_sha256,accepted_at,catalog_id,manifest FROM pc_helper_leases WHERE token=?',(manifest['token'],)).fetchone()
  if r is None or r[0]!='accepted'or r[1]!=packet_sha or r[3]!=manifest['catalog_id']or canonical(decode(r[4].encode()))!=canonical(manifest):return None
  return r[2]
 def register(self,job,accepted):
  with self.connect()as c:
   old=c.execute('SELECT packet_sha,nonce,job FROM jobs WHERE jid=?',(job['job_id'],)).fetchone();values=(job['binding']['packet_sha256'],job['nonce'],canonical(job).decode())
   if old and old!=values:raise Rejected('Conflicting accepted job')
   c.execute('INSERT OR IGNORE INTO jobs(jid,packet_sha,nonce,job,accepted_at)VALUES(?,?,?,?,?)',(job['job_id'],*values,accepted))
 def archive_folder(self,folder,now=None):
  now=time.time()if now is None else now;folder=Path(folder)
  if folder.is_symlink()or folder.parent.resolve()!=self.state or not HEX.fullmatch(folder.name):raise Rejected('Unsafe working folder')
  m=decode((folder/'manifest.json').read_bytes());raw=folder/'original-packet.json';packet_sha=digest(raw)
  if packet_sha!=folder.name:raise Rejected('Packet folder binding')
  accepted=self.lease(m,packet_sha)
  if accepted is None:return None
  jf=folder/'job.json';j=valid_job(decode(jf.read_bytes()),None)if jf.exists()else None
  if j:
   if j['binding']['pilot_id']!=self.generation or j['binding']['packet_sha256']!=packet_sha or j['binding']['manifest_sha256']!=sha(canonical(m)):raise Rejected('Different archival job binding')
   self.register(j,accepted)
  if now-accepted<60:return None
  if j:
   receipt=self.root/'results'/(j['job_id']+'.json')
   sp=self.root/'state'/(j['job_id']+'.json')
   if not sp.exists():return None
   protected(sp,self._role_uid());s=decode(sp.read_bytes());r=None
   if receipt.exists():
    protected(receipt,self._role_uid());r=decode(receipt.read_bytes())
    if r['binding']!=j['binding']or r['nonce']!=j['nonce']or r['role']!='dell-verifier-v1'or sha(canonical(r['result']))!=r['result_sha256']or s.get('state')!='result':raise Rejected('Retained receipt integrity')
   elif s.get('state')!='no_completed_output'or s.get('role')!='dell-verifier-v1':return None # Never discard an unsubmitted result.
  record=dict(schema=1,generation=self.generation,catalog_id=m['catalog_id'],packet_sha=packet_sha,accepted_at=accepted,objects={})
  for name in('original-packet.json','manifest.json','gallery-private.json','quality-comparison.json','quality-policy.json','job.json'):
   p=folder/name
   if p.exists():record['objects'][name]=self.object(p,packet_sha if name=='original-packet.json'else None)
  if j:
   for name,meta in j['files'].items():record['objects']['input:'+name]=self.object(self.root/'inputs/blobs'/meta['sha256'],meta['sha256'])
   if r:
    record['objects']['protected-receipt']=self.object(receipt);record['result_sha']=r['result_sha256']
   else:record.update(role_output_absent=True,result_sha=None)
  else:
   if(folder/'gallery.sqlite').exists():record['objects']['gallery.sqlite']=self.object(folder/'gallery.sqlite')
  ident=j['job_id']if j else packet_sha;target=self.archive/'jobs'/(ident+'.json');data=canonical(record)
  if target.exists():
   protected(target,self.uid)
   if target.read_bytes()!=data:raise Rejected('Archived acceptance record changed')
  else:
   atomic(target,record);target.chmod(0o640)
   if os.geteuid()==0:os.chown(target,self.uid,self.gid)
   syncdir(target.parent)
  if j:
   with self.connect()as c:c.execute('UPDATE jobs SET archived=1,result_sha=?,record_sha=? WHERE jid=?',(record['result_sha'],sha(data),j['job_id']))
  return dict(folder=folder,job=j,record=record)
 def _role_uid(self):return json.loads((self.root/'gateway.json').read_text())['uid']
 def reclaim(self,done):
  """Fast critical section; no compression or model work under producer lock."""
  lock=self.root/'inputs/producer.lock';lock.touch(exist_ok=True);lock.chmod(0o660)
  with lock.open('r+')as f:
   try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
   except BlockingIOError:return False
   eligible=set()
   for item in done:
    self.progress();folder=item['folder'];j=item['job']
    if j:
     # Removing admission first prevents an acknowledged job being re-claimed.
     for category in('inputs/jobs','results'):(self.root/category/(j['job_id']+'.json')).unlink(missing_ok=True)
     eligible.update(v['sha256']for v in j['files'].values())
    quarantine=folder.with_name('.accepted-'+folder.name)
    if folder.exists():
     if folder.is_symlink()or folder.resolve().parent!=self.state:raise Rejected('Working folder moved')
     if quarantine.exists():raise Rejected('Conflicting accepted cleanup folder')
     os.rename(folder,quarantine)
     fd=os.open(quarantine,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
     try:
      if os.geteuid()==0:os.fchown(fd,self.uid,self.gid)
      os.fchmod(fd,0o750)
     finally:os.close(fd)
     shutil.rmtree(quarantine)
    elif quarantine.exists():
     if quarantine.is_symlink()or quarantine.resolve().parent!=self.state or quarantine.stat().st_uid!=self.uid:raise Rejected('Unsafe accepted recovery folder')
     shutil.rmtree(quarantine)
    (self.state/'ready-priority'/(item['record']['packet_sha']+'.json')).unlink(missing_ok=True)
   referenced=set()
   for jf in(self.root/'inputs/jobs').glob('*.json'):
    try:referenced.update(m['sha256']for m in decode(jf.read_bytes())['files'].values())
    except Exception:raise Rejected('Cannot prove cache object unreferenced')
   for h in eligible-referenced:
    if HEX.fullmatch(h):
     p=self.root/'inputs/blobs'/h
     if p.exists()and not p.is_symlink():p.unlink()
   with self.connect()as c:
    for item in done:
     if item['job']:c.execute('UPDATE jobs SET reclaimed=1 WHERE jid=?',(item['job']['job_id'],))
   return True
 def recover_archived(self):
  from verifier_gateway import Gateway
  with self.connect()as c:rows=c.execute('SELECT jid,job FROM jobs WHERE archived=1 AND reclaimed=0').fetchall()
  done=[]
  for jid,raw in rows:
   a=Gateway(self.root,'dell-verifier-v1').accepted(jid)
   if a is None or not a['archived']:raise Rejected('Lost recovery archive proof')
   j=decode(raw.encode());record=decode((self.archive/'jobs'/(jid+'.json')).read_bytes());done.append(dict(folder=self.state/j['binding']['packet_sha256'],job=j,record=record))
  if done:self.reclaim(done)
 def trim_galleries(self):
  cache=self.state/'gallery-cache';entries=sorted(cache.glob('*/gallery-private.json'),key=lambda p:p.stat().st_mtime,reverse=True);active={decode(f.read_bytes())['files']['gallery']['sha256']for f in(self.root/'inputs/jobs').glob('*.json')}
  archived=[]
  for f in entries[2:]:
   v=decode(f.read_bytes())
   if v['sha256']in active:continue
   p=f.parent/'gallery.sqlite';self.object(p,v['sha256']);self.object(f);archived.append((f.parent,v['sha256']))
  with(self.root/'inputs/producer.lock').open('r+')as lock:
   try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
   except BlockingIOError:return
   active={decode(f.read_bytes())['files']['gallery']['sha256']for f in(self.root/'inputs/jobs').glob('*.json')}
   for folder,h in archived:
    if h not in active and folder.resolve().parent==cache.resolve()and not folder.is_symlink():shutil.rmtree(folder)
 def auxiliary(self):
  # Immutable older-hour diagnostics and accepted scheduling hints are not
  # active inputs. Preserve exact bytes before reclaiming their working copies.
  candidates=[];now=time.time()
  for f in(self.state/'events').glob('*.jsonl'):
   if len(f.stem)==11 and f.stem.replace('-','').isdigit()and now-f.stat().st_mtime>3900:candidates.append(f)
  for f in(self.state/'ready-priority').glob('*.json'):
   if not HEX.fullmatch(f.stem)or f.is_symlink():continue
   v=decode(f.read_bytes(),4096)
   if v.get('pilot_id')!=self.generation or v.get('packet_sha256')!=f.stem or not v.get('token'):continue
   with sqlite3.connect('file:'+str(self.db)+'?mode=ro',uri=True,timeout=3)as c:r=c.execute('SELECT status,result_sha256,accepted_at,catalog_id FROM pc_helper_leases WHERE token=?',(v['token'],)).fetchone()
   if r and r[0]=='accepted'and r[1]==f.stem and r[3]==v['catalog_id']and now-r[2]>60:candidates.append(f)
  saved=[(f,self.object(f))for f in candidates]
  with(self.root/'inputs/producer.lock').open('r+')as lock:
   try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
   except BlockingIOError:return
   for f,h in saved:
    if f.exists()and not f.is_symlink()and digest(f)==h:f.unlink()
 def cycle(self):
  self.progress();self.recover_archived()
  done=[]
  for folder in self.state.glob('*'):
   self.progress()
   if HEX.fullmatch(folder.name)and(folder/'manifest.json').exists():
    item=self.archive_folder(folder)
    if item:done.append(item)
  if done:self.reclaim(done)
  self.trim_galleries();self.auxiliary()
  return dict(archived=len(done),archive_bytes=self.used())
