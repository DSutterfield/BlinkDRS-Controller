"""Pi standby supervisor 1.0.2, 2026-12-01: avoid no-op status writer locks."""
import argparse
from contextlib import closing
import hashlib
import importlib.util
import json
import logging
import os
from pathlib import Path
import signal
import sqlite3
import subprocess
import sys
import time
from urllib.request import urlopen

VERSION='1.0.2'
UPDATED='2026-12-01'
def memory_budget(pid=None,proc=Path('/proc')):
 """Fail closed when Linux memory measurements are unavailable."""
 available=None;parents={};rss={}
 for line in (proc/'meminfo').read_text().splitlines():
  if line.startswith('MemAvailable:'):available=int(line.split()[1])*1024
 if available is None:raise ValueError('MemAvailable unavailable')
 if pid is not None:
  for item in proc.iterdir():
   if not item.name.isdigit():continue
   try:
    values={line.split(':',1)[0]:line.split(':',1)[1].strip()for line in (item/'status').read_text().splitlines()if ':'in line}
    parents[int(item.name)]=int(values['PPid']);rss[int(item.name)]=int(values.get('VmRSS','0 kB').split()[0])*1024
   except (FileNotFoundError,ProcessLookupError):continue
  members={pid}
  while True:
   expanded=members|{p for p,parent in parents.items()if parent in members}
   if expanded==members:break
   members=expanded
  used=sum(rss.get(p,0)for p in members)
 else:used=0
 return available>=((1536 if pid is None else 512)*1024**2)and used<1536*1024**2,available,used

def digest(path):
 h=hashlib.sha256()
 with Path(path).open('rb')as f:
  for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
 return h.hexdigest()
def load_worker(path,expected):
 if digest(path)!=expected:raise ValueError('Standby worker fingerprint mismatch')
 spec=importlib.util.spec_from_file_location('standby_policy',path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module
def controller_idle(base):
 for endpoint in ('liveview/status','liveview/recording'):
  with urlopen(base.rstrip('/')+'/api/v1/'+endpoint,timeout=3)as response:value=json.load(response)
  if endpoint.endswith('status')and value['active']:return False
  if endpoint.endswith('recording')and value['state']not in ('idle','saved'):return False
 return True
def hand_back(worker,db):
 with closing(worker.connection(db))as c:
  tokens=[r[0]for r in c.execute("SELECT token FROM pc_helper_leases WHERE owner=?AND status='leased'",(worker.OWNER,))]
 return sum(bool(worker.return_to_pc(db,token))for token in tokens)
def label_local(worker,db):
 # A no-op UPDATE still needs SQLite's single writer lock. Read first so an
 # already-correct display label cannot contend with reviews or publication.
 with closing(worker.connection(db))as reader:
  needed=reader.execute("""SELECT 1 FROM identity_analysis_jobs
   WHERE state='running'AND message<>'Pi standby analyzing'AND catalog_id IN
   (SELECT catalog_id FROM pc_helper_leases WHERE owner=?AND status='leased')
   LIMIT 1""",(worker.OWNER,)).fetchone()
 if needed is None:return False
 with closing(sqlite3.connect(db,timeout=.2))as c,c:
  changed=c.execute("""UPDATE identity_analysis_jobs SET message='Pi standby analyzing'
   WHERE state='running'AND message<>'Pi standby analyzing'AND catalog_id IN
   (SELECT catalog_id FROM pc_helper_leases WHERE owner=?AND status='leased')""",(worker.OWNER,))
  return changed.rowcount>0
def recover_orphans(worker,db,folder):
 import fcntl
 with (folder/'worker.lock').open('a+b')as lock:
  try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  except BlockingIOError:return 0
  with closing(worker.connection(db))as c:
   if not c.execute("SELECT 1 FROM pc_helper_leases WHERE owner=?AND status='leased'",(worker.OWNER,)).fetchone():return 0
  with closing(sqlite3.connect(db,timeout=3))as c,c:
   c.execute('BEGIN IMMEDIATE');rows=c.execute("SELECT token,catalog_id FROM pc_helper_leases WHERE owner=?AND status='leased'",(worker.OWNER,)).fetchall()
   for token,cid in rows:
    c.execute("UPDATE pc_helper_leases SET status='retired'WHERE token=?AND status='leased'",(token,))
    c.execute("UPDATE identity_analysis_jobs SET state='queued',message='Pi standby interrupted; original work retained',updated_at=CURRENT_TIMESTAMP WHERE catalog_id=?AND state='running'",(cid,))
   return len(rows)
def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ('root','source','worker','policy'):p.add_argument('--'+name,type=Path,required=True)
 for name in ('self-sha','worker-sha','policy-sha'):p.add_argument('--'+name,required=True)
 p.add_argument('--check',action='store_true');a=p.parse_args()
 if digest(__file__)!=a.self_sha:raise ValueError('Standby supervisor fingerprint mismatch')
 worker=load_worker(a.worker,a.worker_sha)
 if digest(a.policy)!=a.policy_sha:raise ValueError('Standby policy fingerprint mismatch')
 root=a.root.resolve();folder=root/'pi-fallback';folder.mkdir(exist_ok=True)
 import fcntl
 lock=(folder/'supervisor.lock').open('a+b');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 logging.basicConfig(level=logging.INFO,format='%(asctime)s %(levelname)s %(message)s')
 stopping=False;child=None
 def stop(*unused):
  nonlocal stopping
  stopping=True
 signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
 def status(state,**extra):
  target=folder/'supervisor-status.json';stage=target.with_suffix('.partial');stage.write_text(json.dumps(dict(version=VERSION,date_updated=UPDATED,state=state,updated_at=time.time(),**extra)));os.replace(stage,target)
 def read_cfg():
  if digest(a.policy)!=a.policy_sha or digest(a.worker)!=a.worker_sha:raise ValueError('Standby pins changed')
  return json.loads((root/'config.json').read_text())
 try:
  while not stopping:
   try:
    cfg=read_cfg()
    if cfg.get('enabled')is True:recover_orphans(worker,cfg['db'],folder)
    allowed=cfg.get('enabled')is True and not(root/'claims-paused').exists()and worker.eligible(cfg['db'])
    if a.check:print(json.dumps(dict(version=VERSION,eligible=allowed,model_process_started=False)));break
    if not allowed or not controller_idle(cfg.get('controller_url','http://127.0.0.1:8000')):
     status('standby',model_process_started=False);time.sleep(10);continue
    budget,available,used=memory_budget()
    if not budget:
     status('deferred',reason='memory reserve',available_bytes=available);time.sleep(30);continue
    args=[sys.executable,'-B',str(a.worker),'--root',str(root),'--source',str(a.source),'--policy',str(a.policy),'--policy-sha',a.policy_sha,'--self-sha',a.worker_sha,'--once']
    child=subprocess.Popen(args);status('analyzing',worker_pid=child.pid);retired=False;deadline=None
    while child.poll()is None:
     try:budget,available,used=memory_budget(child.pid)
     except Exception:budget=False;available=None;used=None
     if not budget and deadline is None:
      status('deferred',reason='memory pressure',available_bytes=available,worker_rss_bytes=used)
      child.terminate();deadline=time.monotonic()+10;retired=True
     if not stopping and deadline is None:
      try:
       with closing(worker.connection(cfg['db']))as c:pc=worker.pc_present(c,time.time())
       if pc and not retired:
        hand_back(worker,cfg['db']);retired=True;child.terminate();deadline=time.monotonic()+120
       elif not pc:label_local(worker,cfg['db'])
      except sqlite3.Error:logging.warning('Standby return check deferred: database busy')
     elif deadline is None:child.terminate();deadline=time.monotonic()+120
     if deadline is not None and time.monotonic()>deadline:child.kill()
     time.sleep(2)
    code=child.wait();child=None;recover_orphans(worker,cfg['db'],folder)
    if code and not retired and not stopping:
     status('deferred',worker_exit=code);logging.warning('Standby job deferred, exit %s',code);time.sleep(30)
   except Exception:
    logging.exception('Standby deferred; live PC slots unchanged');status('deferred');time.sleep(15)
 finally:
  if child is not None and child.poll()is None:
   child.terminate()
   try:child.wait(timeout=120)
   except subprocess.TimeoutExpired:child.kill();child.wait()
  status('stopped')
if __name__=='__main__':main()
