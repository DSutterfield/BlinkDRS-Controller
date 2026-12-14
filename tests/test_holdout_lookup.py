from pathlib import Path
import unittest,sqlite3,random,datetime,sys
sys.path.insert(0,str(Path(__file__).resolve().parent));from holdout_lookup import ensure,VIEW
OLD='''CREATE VIEW evaluation_excluded_clips AS SELECT DISTINCT c.id AS catalog_id FROM clips c JOIN evaluation_holdout_clips h ON CAST(c.blink_media_id AS TEXT)=h.blink_media_id OR (c.device_id=h.device_id AND ABS(julianday(c.captured_at)-julianday(h.captured_at))*86400<=300.001)'''
class LookupTests(unittest.TestCase):
 def setUp(self):
  self.c=sqlite3.connect(':memory:');self.addCleanup(self.c.close);self.c.executescript('CREATE TABLE clips(id INTEGER PRIMARY KEY,blink_media_id,device_id,captured_at);CREATE TABLE evaluation_holdout_clips(blink_media_id TEXT PRIMARY KEY,device_id,captured_at);CREATE TABLE subject_type_samples(detection_id INTEGER PRIMARY KEY,model_version,subject_type,embedding,quality_score);CREATE TABLE subject_analysis_exclusions(detection_id INTEGER PRIMARY KEY,crop_sha256);');self.c.execute(OLD)
 def selected(self):return self.c.execute('SELECT catalog_id FROM evaluation_excluded_clips ORDER BY catalog_id').fetchall()
 def test_exact_old_policy_for_random_dates_nulls_and_boundaries(self):
  rng=random.Random(614);base=datetime.datetime(2026,12,14,12,tzinfo=datetime.timezone.utc);fmt=lambda n:(base+datetime.timedelta(seconds=n)).isoformat(timespec='microseconds');self.c.executemany('INSERT INTO evaluation_holdout_clips VALUES(?,?,?)',[(str(i),i%4,fmt(i*2000))for i in range(20)]+[('invalid',1,'bad date'),('null',None,None)])
  rows=[(i,str(rng.randrange(40))if i%7==0 else None,rng.randrange(6),fmt(rng.uniform(-1000,45000)))for i in range(1,2001)]
  for i,n in enumerate([-301,-300.002,-300.0011,-300.001,-300.0009,-300,0,300,300.0009,300.001,300.0011,300.002,301]):rows.append((3000+i,'other',0,fmt(n)))
  rows.extend([(4001,'0',None,None),(4002,None,None,None),(4003,'invalid',1,'bad date'),(4004,0,2,'1900-01-01'),(4005,'0',2,'2999-01-01')]);self.c.executemany('INSERT INTO clips VALUES(?,?,?,?)',rows);before=self.selected();ensure(self.c);self.assertEqual(before,self.selected());self.assertIn((4001,),before);self.assertIn((4003,),before);self.assertIn((4004,),before)
 def test_repeated_setup_leaves_view_and_schema_unchanged(self):
  ensure(self.c);first=self.c.execute('PRAGMA schema_version').fetchone();ensure(self.c);self.assertEqual(first,self.c.execute('PRAGMA schema_version').fetchone())
 def test_new_rows_and_holdout_changes_remain_dynamic(self):
  ensure(self.c);self.c.execute("INSERT INTO evaluation_holdout_clips VALUES('1',1,'2026-12-14T00:00:00Z')");self.c.execute("INSERT INTO clips VALUES(1,'other',1,'2026-12-14T00:05:00Z')");self.assertEqual([(1,)],self.selected());self.c.execute('DELETE FROM evaluation_holdout_clips');self.assertEqual([],self.selected())
 def test_unknown_policy_is_preserved_without_schema_changes(self):
  self.c.execute('DROP VIEW evaluation_excluded_clips');self.c.execute('CREATE VIEW evaluation_excluded_clips AS SELECT id AS catalog_id FROM clips WHERE id<0');before=self.c.execute('PRAGMA schema_version').fetchone();self.assertFalse(ensure(self.c));self.assertEqual(before,self.c.execute('PRAGMA schema_version').fetchone())
 def test_failed_migration_restores_original_view_and_indexes(self):
  from unittest.mock import patch
  before=self.c.execute('PRAGMA schema_version').fetchone()
  with patch('holdout_lookup.VIEW','not valid SQL'):self.assertRaises(sqlite3.OperationalError,ensure,self.c)
  self.assertEqual(before,self.c.execute('PRAGMA schema_version').fetchone());self.assertEqual(OLD,self.c.execute("SELECT sql FROM sqlite_master WHERE name='evaluation_excluded_clips'").fetchone()[0])
 def test_setup_does_not_commit_caller_work(self):
  self.c.execute("INSERT INTO clips VALUES(1,'other',1,'2026-12-14')");self.assertTrue(self.c.in_transaction);ensure(self.c);self.assertTrue(self.c.in_transaction);self.c.rollback();self.assertFalse(self.c.execute('SELECT 1 FROM clips').fetchone())
 def test_unknown_materialized_policy_is_preserved(self):
  self.c.execute('DROP VIEW evaluation_excluded_clips');self.c.execute('CREATE TABLE evaluation_excluded_clips(catalog_id)');before=self.c.execute('PRAGMA schema_version').fetchone();self.assertFalse(ensure(self.c));self.assertEqual(before,self.c.execute('PRAGMA schema_version').fetchone())
 def test_both_predicates_duplicate_membership_once(self):
  self.c.execute("INSERT INTO evaluation_holdout_clips VALUES('1',1,'2026-12-14T00:00:00Z')");self.c.execute("INSERT INTO clips VALUES(1,'1',1,'2026-12-14T00:00:00Z')");ensure(self.c);self.assertEqual([(1,)],self.selected())
if __name__=='__main__':unittest.main()
