import unittest,time,tempfile,threading,json
from pathlib import Path
from unittest.mock import patch
from safe_lease import Lease
from json_atomic import atomic_json
class LeaseTests(unittest.TestCase):
 def test_read_denial_keeps_only_unexpired_verified_grant(self):
  g=dict(purpose='owned',expires_utc=time.time()+60);l=Lease('unused','owned',0)
  with patch('safe_lease.read_helper_status',side_effect=[(g,None),(None,{'kind':'PermissionError'}),(None,{'kind':'PermissionError'})]):
   self.assertEqual(l.check(),g);self.assertEqual(l.check(),g)
   with patch('safe_lease.time.time',return_value=g['expires_utc']+1):
    with self.assertRaises(AssertionError):l.check()
 def test_missing_initial_grant_never_starts(self):
  with patch('safe_lease.read_helper_status',return_value=(None,{'kind':'PermissionError'})):
   with self.assertRaises(OSError):Lease('unused','owned').check()
 def test_wrong_owner_does_not_fall_back(self):
  l=Lease('unused','owned',0)
  with patch('safe_lease.read_helper_status',side_effect=[({'purpose':'owned','expires_utc':time.time()+60},None),({'purpose':'other','expires_utc':time.time()+60},None)]):
   l.check()
   with self.assertRaises(AssertionError):l.check()
 def test_rate_limit_reduces_checkpoint_reads(self):
  with patch('safe_lease.read_helper_status',return_value=({'purpose':'owned','expires_utc':time.time()+60},None))as read:
   l=Lease('unused','owned',10)
   for _ in range(1000):l.check()
   self.assertEqual(read.call_count,1)
 def test_concurrent_readers_and_atomic_writer(self):
  # The path is local when launched on Dell, SMB during the laptop preflight.
  root=Path(__file__).resolve().parent/'io-selftest';root.mkdir(exist_ok=True);p=root/('grant-'+str(time.time_ns())+'.json');atomic_json(p,dict(purpose='owned',expires_utc=time.time()+60));errors=[];stop=threading.Event()
  def reader():
   l=Lease(p,'owned',.01)
   try:
    while not stop.is_set():l.check();time.sleep(.001)
   except BaseException as e:errors.append(repr(e))
  workers=[threading.Thread(target=reader)for _ in range(3)]
  for t in workers:t.start()
  try:
   for n in range(100):atomic_json(p,dict(purpose='owned',expires_utc=time.time()+60,revision=n));time.sleep(.005)
  finally:
   stop.set()
   for t in workers:t.join(5)
  self.assertFalse(errors,errors);self.assertTrue(all(not t.is_alive()for t in workers))
if __name__=='__main__':unittest.main()
