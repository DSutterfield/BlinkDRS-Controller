import sqlite3, tempfile, unittest
from contextlib import closing
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from clip_numbers import ensure_numbers

class NumberTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.db=Path(self.tmp.name)/'numbers.db';self.c=sqlite3.connect(self.db)
  self.c.executescript('CREATE TABLE clips(id INTEGER PRIMARY KEY,captured_at TEXT, camera TEXT); CREATE TABLE reviews(catalog_id INTEGER PRIMARY KEY, reviewed TEXT); CREATE TABLE results(catalog_id INTEGER, result BLOB);')
 def tearDown(self): self.c.close();self.tmp.cleanup()
 def add(self,cid,stamp,camera='Back Door'):
  self.c.execute('INSERT INTO clips VALUES(?,?,?)',(cid,stamp,camera))
 def numbers(self): return self.c.execute('SELECT catalog_id,clip_number FROM clip_numbers WHERE catalog_id IS NOT NULL ORDER BY catalog_id').fetchall()
 def test_chronological_all_cameras_and_preservation(self):
  for i in range(8,0,-1): self.add(i,f'2026-01-16T12:00:0{i}Z',str(i%3))
  self.c.execute("INSERT INTO reviews VALUES(7,'reviewed')");self.c.execute("INSERT INTO results VALUES(7,x'000102ff')");self.c.commit()
  before={t:self.c.execute('SELECT * FROM '+t).fetchall() for t in ('clips','reviews','results')}
  self.assertEqual(ensure_numbers(self.c),8);self.assertEqual(dict(self.numbers())[7],'260160007')
  self.assertEqual(ensure_numbers(self.c),0)
  for t,rows in before.items():self.assertEqual(self.c.execute('SELECT * FROM '+t).fetchall(),rows)
 def test_local_midnight_leap_and_year(self):
  for i,s in enumerate(('2026-01-17T05:59:59Z','2026-01-17T06:00:00Z','2024-02-29T12:00:00Z','2026-01-01T05:59:59Z','2000-01-01T12:00:00Z'),1):self.add(i,s)
  self.c.commit();ensure_numbers(self.c)
  self.assertEqual(dict(self.numbers()),{1:'260160001',2:'260170001',3:'240600001',4:'253650001',5:'000010001'})
 def test_deletion_id_reuse_and_late_arrival_never_renumbers(self):
  self.add(1,'2026-01-16T15:00:00Z');self.c.commit();ensure_numbers(self.c)
  self.c.execute('DELETE FROM clips');self.add(1,'2026-01-16T14:00:00Z');self.c.commit();ensure_numbers(self.c)
  self.assertEqual(self.numbers(),[(1,'260160002')]);self.assertEqual(self.c.execute('SELECT COUNT(*) FROM clip_numbers').fetchone()[0],2)
  self.add(2,'2026-01-16T13:00:00Z');self.c.commit();ensure_numbers(self.c);self.assertEqual(dict(self.numbers())[2],'260160003')
 def test_outer_transaction_rollback(self):
  self.add(1,'2026-01-16T15:00:00Z');ensure_numbers(self.c);self.c.rollback()
  self.assertEqual(self.c.execute('SELECT COUNT(*) FROM clips').fetchone()[0],0)
 def test_exhaustion_rolls_back_entire_batch(self):
  ensure_numbers(self.c);self.c.execute("INSERT INTO clip_numbers VALUES('260169999',NULL,'2026-01-16',9999)");self.add(1,'2026-01-15T15:00:00Z');self.add(2,'2026-01-16T15:00:00Z');self.c.commit()
  with self.assertRaisesRegex(ValueError,'9999'):ensure_numbers(self.c)
  self.assertEqual(self.numbers(),[])
 def test_invalid_date_and_century_collision_are_atomic(self):
  self.add(1,'invalid');self.c.commit()
  with self.assertRaises(ValueError):ensure_numbers(self.c)
  self.c.execute('DELETE FROM clips');self.add(1,'2026-01-16T12:00:00Z');self.c.commit();ensure_numbers(self.c)
  self.add(2,'2126-01-16T12:00:00Z');self.c.commit()
  with self.assertRaises(sqlite3.IntegrityError):ensure_numbers(self.c)
  self.assertEqual(self.numbers(),[(1,'260160001')])
 def test_concurrent_writers_and_restart(self):
  ensure_numbers(self.c)
  def insert(i):
   with closing(sqlite3.connect(self.db,timeout=20)) as c, c:
    c.execute('INSERT INTO clips VALUES(?,?,?)',(i,'2026-01-16T12:00:00Z','camera'));ensure_numbers(c)
  with ThreadPoolExecutor(max_workers=6) as pool:list(pool.map(insert,range(1,31)))
  self.assertEqual(len(set(n for _,n in self.numbers())),30)
  with closing(sqlite3.connect(self.db)) as c:self.assertEqual(ensure_numbers(c),0)
  self.assertEqual(sorted(n for _,n in self.numbers())[-1],'260160030')

class CatalogWriterTests(unittest.TestCase):
 def test_download_and_live_recording_share_day_and_keep_ids_on_recovery(self):
  from catalog_store import sync_clip
  from live_recording import catalog_recording
  with tempfile.TemporaryDirectory() as folder:
   root=Path(folder);db=root/'catalog.db';(root/'clips').mkdir();(root/'thumbs').mkdir()
   with closing(sqlite3.connect(db)) as c:c.executescript(Path('sql/catalog_schema_v1.sql').read_text())
   identity=dict(blink_system_id='1',system_name='Home',blink_device_id='2',device_name='Back Door',device_type='owl')
   video=root/'clips'/'back-door-2026-01-16t12-00-00-00-00.mp4';video.write_bytes(b'fixture')
   sync_clip(db,root,root/'thumbs',video,identity=identity)
   live=root/'clips'/'live-fixture.mp4';live.write_bytes(b'fixture')
   meta=dict(identity=dict(identity,blink_device_id='3',device_name='Catio'),created_at='2026-01-16T13:00:00Z',duration_ms=1000)
   catalog_recording(db,root,live,meta)
   with closing(sqlite3.connect(db)) as c:
    before=c.execute('SELECT c.id,c.video_path,n.clip_number FROM clips c JOIN clip_numbers n ON n.catalog_id=c.id ORDER BY c.id').fetchall()
   self.assertEqual([r[2] for r in before],['260160001','260160002'])
   sync_clip(db,root,root/'thumbs',video,identity=identity);catalog_recording(db,root,live,meta)
   with closing(sqlite3.connect(db)) as c:self.assertEqual(c.execute('SELECT c.id,c.video_path,n.clip_number FROM clips c JOIN clip_numbers n ON n.catalog_id=c.id ORDER BY c.id').fetchall(),before)

if __name__=='__main__':unittest.main()
