from pathlib import Path
import unittest,sqlite3,tempfile
from contextlib import contextmanager
from unittest.mock import patch
import subject_type_learning as learning

@contextmanager
def connection(path):
 c=sqlite3.connect(path,timeout=.02);c.row_factory=sqlite3.Row
 try:
  with c:yield c
 finally:c.close()

class LearningLocks(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.db=Path(self.temp.name)/'test.sqlite'
  with connection(self.db)as c:
   c.executescript('''CREATE TABLE clip_detections(detection_id INTEGER PRIMARY KEY,catalog_id,subject_type,confirmed);
CREATE TABLE identity_evidence(detection_id INTEGER PRIMARY KEY,crop_jpeg);
CREATE TABLE subject_type_samples(detection_id INTEGER PRIMARY KEY,subject_type,embedding,model_version,quality_score,crop_hash);
CREATE TABLE subject_analysis_exclusions(detection_id INTEGER PRIMARY KEY);
CREATE TABLE evaluation_holdout_clips(catalog_id INTEGER PRIMARY KEY);
CREATE TABLE evaluation_excluded_clips(catalog_id INTEGER PRIMARY KEY);
INSERT INTO clip_detections VALUES(1,10,'Cat',1);
INSERT INTO identity_evidence VALUES(1,X'616263');''')
  self.p=patch.object(learning,'connect',connection);self.p.start();self.item=dict(detection_id=1,subject_type='Cat',crop_jpeg=b'abc')
 def tearDown(self):self.p.stop();self.temp.cleanup()
 def count(self):
  with connection(self.db)as c:return c.execute('SELECT count(*)FROM subject_type_samples').fetchone()[0]
 def test_locked_write_defers_then_learns(self):
  writer=sqlite3.connect(self.db);writer.execute('BEGIN IMMEDIATE')
  try:self.assertFalse(learning.save_reference(self.db,self.item,[1.,0.],'test',1));self.assertEqual(self.count(),0)
  finally:writer.rollback();writer.close()
  self.assertEqual(len(learning.pending(self.db,'test')),1)
  self.assertTrue(learning.save_reference(self.db,self.item,[1.,0.],'test',1));self.assertEqual(self.count(),1);self.assertEqual(learning.pending(self.db,'test'),[])
 def test_human_edit_after_deferral_wins(self):
  writer=sqlite3.connect(self.db);writer.execute('BEGIN IMMEDIATE')
  self.assertFalse(learning.save_reference(self.db,self.item,[1.,0.],'test',1))
  writer.execute("UPDATE clip_detections SET subject_type='Dog' WHERE detection_id=1");writer.commit();writer.close()
  learning.save_reference(self.db,self.item,[1.,0.],'test',1);self.assertEqual(self.count(),0)
 def test_exclusions_after_deferral_win(self):
  for table,column,value in [('subject_analysis_exclusions','detection_id',1),('evaluation_excluded_clips','catalog_id',10)]:
   with connection(self.db)as c:c.execute('INSERT INTO '+table+'('+column+')VALUES(?)',(value,))
   learning.save_reference(self.db,self.item,[1.,0.],'test',1);self.assertEqual(self.count(),0)
   with connection(self.db)as c:c.execute('DELETE FROM '+table)
 def test_exclusive_read_lock_defers(self):
  writer=sqlite3.connect(self.db);writer.execute('BEGIN EXCLUSIVE')
  try:self.assertEqual(learning.pending(self.db,'test'),[])
  finally:writer.rollback();writer.close()
  self.assertEqual(len(learning.pending(self.db,'test')),1)
 def test_busy_commit_rolls_back_and_remains_pending(self):
  reader=sqlite3.connect(self.db);reader.execute('BEGIN');reader.execute('SELECT *FROM subject_type_samples').fetchall()
  try:self.assertFalse(learning.save_reference(self.db,self.item,[1.,0.],'test',1))
  finally:reader.rollback();reader.close()
  self.assertEqual(self.count(),0);self.assertEqual(len(learning.pending(self.db,'test')),1)
  self.assertTrue(learning.save_reference(self.db,self.item,[1.,0.],'test',1));self.assertEqual(self.count(),1)
 def test_other_database_errors_are_not_hidden(self):
  with connection(self.db)as c:c.execute('DROP TABLE subject_type_samples')
  with self.assertRaises(sqlite3.OperationalError):learning.pending(self.db,'test')
  with self.assertRaises(sqlite3.OperationalError):learning.save_reference(self.db,self.item,[1.,0.],'test',1)
 def test_later_crop_change_or_unconfirmation_wins(self):
  for sql in ("UPDATE identity_evidence SET crop_jpeg=X'646566' WHERE detection_id=1", "UPDATE clip_detections SET confirmed=0 WHERE detection_id=1"):
   with connection(self.db)as c:c.execute(sql)
   learning.save_reference(self.db,self.item,[1.,0.],'test',1);self.assertEqual(self.count(),0)
 def test_busy_batch_stops_after_first_deferred_save(self):
  from types import SimpleNamespace
  models=SimpleNamespace(pet_version='test',cv2=SimpleNamespace(IMREAD_COLOR=1,imdecode=lambda *a:None))
  with patch.object(learning,'pending',return_value=[self.item,self.item]),patch.object(learning,'save_reference',return_value=False)as save:
   learning.learn_pending(self.db,models,lambda:None)
  self.assertEqual(save.call_count,1)
 def test_busy_extended_code(self):
  e=sqlite3.OperationalError('snapshot changed');e.sqlite_errorcode=517;self.assertTrue(learning.busy(e))
  e.sqlite_errorcode=11;self.assertFalse(learning.busy(e))

if __name__=='__main__':unittest.main(verbosity=2)
