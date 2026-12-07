"""Regression checks for standby worker 1.0.1 on private WAL fixtures."""
import importlib.util,json,sqlite3,tempfile,threading,time
from pathlib import Path
p=Path(__file__).resolve().parent
def load(name,file):
 s=importlib.util.spec_from_file_location(name,file);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
new=load('candidate',p/'pi_memory_worker_candidate.py')
old=load('old',Path('/home/dan/BlinkDRS-Controller/pi_fallback_worker.py'))
results=[]
with tempfile.TemporaryDirectory()as folder:
 db=Path(folder)/'fixture.db'
 def reset(pc=False):
  with sqlite3.connect(db)as c:
   c.executescript("PRAGMA journal_mode=WAL;CREATE TABLE IF NOT EXISTS pc_helper_leases(token TEXT PRIMARY KEY,catalog_id INTEGER,owner TEXT,status TEXT,expires REAL,accepted_at REAL);CREATE INDEX IF NOT EXISTS pc_helper_expiry ON pc_helper_leases(status,expires);CREATE INDEX IF NOT EXISTS pc_helper_acceptance ON pc_helper_leases(status,accepted_at,owner);CREATE TABLE IF NOT EXISTS identity_analysis_jobs(catalog_id INTEGER,state TEXT,message TEXT,updated_at TEXT);DELETE FROM pc_helper_leases;DELETE FROM identity_analysis_jobs;INSERT INTO pc_helper_leases VALUES('pi',1,'PI-fallback-slot-1','leased',9999999999,NULL);INSERT INTO identity_analysis_jobs VALUES(1,'running','Pi standby analyzing','unchanged');")
   if pc:c.execute("INSERT INTO pc_helper_leases VALUES('pc',2,'PC-slot-1','leased',9999999999,NULL)")
 def state():
  with sqlite3.connect(db)as c:return [c.execute('select *from pc_helper_leases order by token').fetchall(),c.execute('select *from identity_analysis_jobs').fetchall()]
 for name,fn in(('old',old.return_to_pc),('new',new.return_to_pc)):
  reset();ready=threading.Event()
  def hold():
   with sqlite3.connect(db)as c:c.execute('BEGIN IMMEDIATE');ready.set();time.sleep(.75)
  t=threading.Thread(target=hold);t.start();ready.wait();start=time.perf_counter();v=fn(db,'pi');seconds=time.perf_counter()-start;t.join()
  assert v is False
  if name=='new':assert seconds<.3
  results.append(dict(case='held_writer_offline',worker=name,seconds=seconds))
 reset(True);assert new.return_to_pc(db,'pi') is True
 with sqlite3.connect(db)as c:
  assert c.execute("select status from pc_helper_leases where token='pi'").fetchone()[0]=='retired'
  assert c.execute('select state from identity_analysis_jobs').fetchone()[0]=='queued'
 results.append(dict(case='pc_present_fences_and_requeues',passed=True))
 for change,expected in(("UPDATE pc_helper_leases SET owner='PC-new'WHERE token='pi'",'ownership_error'),("UPDATE pc_helper_leases SET status='retired'WHERE token='pi'",False),("DELETE FROM pc_helper_leases WHERE token='pc'",False)):
  reset(True);original=sqlite3.connect;changed=[]
  class RacingConnection(sqlite3.Connection):
   def execute(self,sql,*args,**kwargs):
    if sql=='BEGIN IMMEDIATE'and not changed:
     with original(db)as other:other.execute(change)
     changed.append(True)
    return super().execute(sql,*args,**kwargs)
  def connect(*args,**kwargs):kwargs['factory']=RacingConnection;return original(*args,**kwargs)
  sqlite3.connect=connect
  try:
   try:v=new.return_to_pc(db,'pi')
   except ValueError:v='ownership_error'
   assert v==expected,(change,v)
  finally:sqlite3.connect=original
  with sqlite3.connect(db)as c:assert c.execute('select state from identity_analysis_jobs').fetchone()[0]=='running'
  results.append(dict(case='race',change=change,result=v,passed=True))
 for kind in('missing','other_owner','retired'):
  reset()
  with sqlite3.connect(db)as c:
   if kind=='missing':c.execute("delete from pc_helper_leases where token='pi'")
   elif kind=='other_owner':c.execute("update pc_helper_leases set owner='PC'where token='pi'")
   else:c.execute("update pc_helper_leases set status='retired'where token='pi'")
  before=state()
  try:v=new.return_to_pc(db,'pi')
  except ValueError:v='ownership_error'
  assert v==(False if kind=='retired'else'ownership_error')and state()==before
  results.append(dict(case=kind,passed=True))
out=dict(passed=True,results=results,version=new.VERSION,date_updated=new.UPDATED)
(p/'regression.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))

