"""Verify bounded WAL-consistent snapshot capture without production writes1.0.0."""
from pathlib import Path
import sqlite3,time,json,sys,os,traceback
P=Path('/home/dan/BlinkDVR/.deployment-checks/pi-live-opt-20261206');start=time.monotonic();out=dict(passed=False);remaining=[];last=0
try:
 sys.path.insert(0,'/home/dan/BlinkDRS-Controller');from pi_standby_supervisor import memory_budget
 with sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True,timeout=3)as src,sqlite3.connect(P/'backup-preflight.sqlite')as dst:
  src.execute('BEGIN');before=src.execute('SELECT count(*) FROM clips').fetchone()[0]
  def progress(status,left,total):
   if time.monotonic()-start>240:raise TimeoutError('Bounded snapshot240second guard')
   good,avail,rss=memory_budget(os.getpid())
   if not good:raise RuntimeError('Snapshot memory guard')
   remaining.append(left)
  src.backup(dst,pages=1024,sleep=.01,progress=progress)
  assert before==dst.execute('SELECT count(*) FROM clips').fetchone()[0]
  assert src.execute('PRAGMA page_count').fetchone()==dst.execute('PRAGMA page_count').fetchone()
  assert all(b<=a for a,b in zip(remaining,remaining[1:])), 'Backup restarted despite read snapshot'
  src.rollback()
 out.update(passed=True,pages_steps=len(remaining),restarts=0,clip_count=before)
except BaseException:out['error']=traceback.format_exc()
out['seconds']=time.monotonic()-start;(P/'backup-preflight-result.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
