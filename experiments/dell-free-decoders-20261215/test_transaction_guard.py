"""Check containment of the private publication harness's rollback seam."""
import sqlite3,unittest
class TransactionGuard(unittest.TestCase):
 def test_explicit_and_implicit_commit_are_rejected_without_losing_captured_result(self):
  c=sqlite3.connect(':memory:');c.execute('CREATE TABLE results(id INTEGER PRIMARY KEY,value TEXT)');c.commit()
  def guard(action,arg1,arg2,database,trigger):return sqlite3.SQLITE_DENY if action==sqlite3.SQLITE_TRANSACTION and arg1=='COMMIT'else sqlite3.SQLITE_OK
  c.execute('BEGIN');c.set_authorizer(guard);c.execute("INSERT INTO results VALUES(1,'private')");captured=c.execute('SELECT *FROM results').fetchall()
  with self.assertRaises(sqlite3.DatabaseError):c.commit()
  with self.assertRaises(sqlite3.DatabaseError):c.executescript('SELECT 1;')
  self.assertTrue(c.in_transaction);c.rollback();self.assertEqual(c.execute('SELECT count(*)FROM results').fetchone()[0],0);self.assertEqual(captured,[(1,'private')]);c.close()
if __name__=='__main__':unittest.main()
