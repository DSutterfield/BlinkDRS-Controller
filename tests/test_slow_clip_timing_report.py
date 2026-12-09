import importlib.util,unittest,datetime
from pathlib import Path
spec=importlib.util.spec_from_file_location('report',Path(__file__).resolve().parents[1]/'tools/observations/slow_clip_timing_report.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class ReportTests(unittest.TestCase):
 def test_cutoff_duplicates_and_thresholds(self):
  base=datetime.datetime(2026,12,9,0,0,tzinfo=datetime.timezone(datetime.timedelta(hours=-6))).timestamp()
  rows=[dict(token=str(i),catalog_id=i,owner='DRS01_SVR-slot-1',accepted_at=base+i)for i in range(1,5)]
  rows.append(dict(token='end',catalog_id=99,owner='DRS01_SVR-slot-1',accepted_at=base+10))
  rpc=[dict(action='commit',server_status='accepted',token=str(i),utc=base+i,total_seconds=100,gate_wait_seconds=30,pi_service_seconds=70)for i in range(1,5)]
  rpc.append(dict(rpc[0],utc=base+2))
  logs='\n'.join(f'2026-12-09 00:00:0{i},000 INFO Accepted clip {i} in {seconds}s, duplicate=False'for i,seconds in [(1,600),(2,600.1),(3,720),(4,720.1)])
  r=m.analyze({'accepted':rows},rpc,[(1,logs)],base,base+10)
  self.assertEqual(r['accepted_attempts'],4);self.assertEqual(r['over_10_minutes']['n'],3);self.assertEqual(r['over_12_minutes']['n'],1);self.assertEqual(r['rpc_timing_coverage'],4)
 def test_missing_timings_are_not_zero(self):
  r=m.analyze({'accepted':[dict(token='a',catalog_id=1,owner='DRS01_SVR-slot-1',accepted_at=2)]},[],[],0,3)
  self.assertEqual(r['worker_timing_coverage'],0);self.assertEqual(r['missing_worker_timing'],[1]);self.assertIsNone(r['all']['total_seconds']['median'])
if __name__=='__main__':unittest.main()
