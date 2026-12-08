import json,tempfile,unittest,sys,os,ctypes,ast,types,time
from pathlib import Path
from unittest.mock import patch
D=Path(__file__).resolve().parents[1]/'tools/dell-analyzer';sys.path.insert(0,str(D));from json_atomic import read_helper_status
class MetadataReadTests(unittest.TestCase):
 def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/'status.json';self.path.write_text('{"pid":123,"state":"running"}')
 def tearDown(self):self.tmp.cleanup()
 def test_valid_payload(self):v,e=read_helper_status(self.path);self.assertEqual(v['pid'],123);self.assertIsNone(e)
 def test_transient_permission_then_recovery(self):
  old=Path.read_text;calls=[0]
  def read(p,*a,**k):
   calls[0]+=1
   if calls[0]<3:raise PermissionError(13,'sharing')
   return old(p,*a,**k)
  with patch.object(Path,'read_text',read),patch('json_atomic.time.sleep'):v,e=read_helper_status(self.path)
  self.assertEqual(v['pid'],123);self.assertIsNone(e);self.assertEqual(calls[0],3)
 def test_unreadable_is_explicit_not_fake_fresh(self):
  with patch.object(Path,'read_text',side_effect=PermissionError(13,'sharing')):v,e=read_helper_status(self.path,retry_seconds=0)
  self.assertIsNone(v);self.assertEqual(e['kind'],'PermissionError')
 def test_malformed_then_valid(self):
  self.path.write_text('partial');v,e=read_helper_status(self.path,retry_seconds=0);self.assertIsNone(v);self.assertEqual(e['kind'],'JSONDecodeError');self.path.write_text('{"pid":124}');v,e=read_helper_status(self.path);self.assertEqual(v['pid'],124);self.assertIsNone(e)
 def test_missing_and_non_object_are_explicit(self):
  self.path.unlink();v,e=read_helper_status(self.path,retry_seconds=0);self.assertEqual(e['kind'],'FileNotFoundError');self.path.write_text('[]');v,e=read_helper_status(self.path,retry_seconds=0);self.assertEqual(e['kind'],'ValueError')
 @unittest.skipUnless(os.name=='nt','native Windows sharing violation')
 def test_real_windows_exclusive_reader_does_not_escape(self):
  k=ctypes.WinDLL('kernel32',use_last_error=True);k.CreateFileW.argtypes=[ctypes.c_wchar_p,ctypes.c_uint,ctypes.c_uint,ctypes.c_void_p,ctypes.c_uint,ctypes.c_uint,ctypes.c_void_p];k.CreateFileW.restype=ctypes.c_void_p;k.CloseHandle.argtypes=[ctypes.c_void_p]
  h=k.CreateFileW(str(self.path),0x80000000,0,None,3,0x80,None);self.assertNotEqual(h,ctypes.c_void_p(-1).value)
  try:v,e=read_helper_status(self.path,retry_seconds=0);self.assertIsNone(v);self.assertEqual(e['kind'],'PermissionError')
  finally:k.CloseHandle(h)
  self.assertIsNone(read_helper_status(self.path)[1])
class StopSimulation(BaseException):pass
class MonitorTests(unittest.TestCase):
 def run_monitor(self,fail_reads=False,fail_writes=False,child_exit=False):
  tree=ast.parse((D/'server_runner.py').read_text());body=[n for n in tree.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))];root=Path(tempfile.mkdtemp());(root/'transport').mkdir();(root/'transport/connection.json').write_text(json.dumps({'fingerprint_sha256':'SHA256:V7P5LKdCGX9csfw/3Gme6ldcy5wbRBaTtrYF6xQs7hE'}));records=[];spawn=[];closed=[];iteration=[0];clock=[100.];read_index=[0]
  class Child:
   pid=123;returncode=0
   def poll(self):return 0 if child_exit and iteration[0]>=1 else None
  class Jobs:
   def add(self,pid):pass
   def close(self):closed.append(iteration[0])
  def create(*a,**k):spawn.append(iteration[0]);return Child()
  def sleep(seconds):
   iteration[0]+=1;clock[0]+=seconds
   if iteration[0]>=3:raise StopSimulation()
  def status(state=None,**kw):
   kw['state']=state
   if fail_writes and iteration[0]==1:raise PermissionError(13,'write locked')
   records.append(kw)
  def status_read(path):
   read_index[0]+=1
   return (None,{'kind':'PermissionError','errno':13})if fail_reads and iteration[0]==1 else({'pid':123,'state':'running','updated_at':clock[0]},None)
  def read(name):return {'files':{}}if name=='package-hashes.json'else{'enabled':True,'max_slots':3,'route_ai_threads':1,'proposal_ai_threads':1}
  def memory(ptr):ptr._obj.available=8*1024**3;return True
  def session(pid,ptr):ptr._obj.value=0;return True
  def ticks():return 10000
  fake_ctypes=types.SimpleNamespace(Structure=ctypes.Structure,sizeof=ctypes.sizeof,c_ulong=ctypes.c_ulong,c_ulonglong=ctypes.c_ulonglong,byref=ctypes.byref,windll=types.SimpleNamespace(kernel32=types.SimpleNamespace(GlobalMemoryStatusEx=memory,ProcessIdToSessionId=session,GetTickCount64=ticks)))
  ns={'ctypes':fake_ctypes,'ROOT':root,'os':types.SimpleNamespace(environ={'COMPUTERNAME':'DRS01_SVR','SystemRoot':'C:/Windows'},getpid=lambda:9),'subprocess':types.SimpleNamespace(STDOUT=-2,check_output=lambda *a,**k:'"NT AUTHORITY\\LOCAL SERVICE","S-1-5-19"',Popen=create),'time':types.SimpleNamespace(time=lambda:clock[0],monotonic=lambda:clock[0],sleep=sleep,strftime=lambda *a:'test'),'shutil':types.SimpleNamespace(disk_usage=lambda p:types.SimpleNamespace(free=100*1024**3)),'hashlib':__import__('hashlib'),'json':json,'Path':Path,'WindowsJobs':Jobs,'NO_WINDOW':0,'PY':'python','INSTALL':{},'_metadata_warnings':{}}
  exec(compile(ast.Module(body=body,type_ignores=[]),'server_runner.py','exec'),ns);ns.update(read=read,write=lambda *a:None,status=status,invoke=lambda *a:{'passed':True},read_helper_status=status_read)
  with self.assertRaises(StopSimulation):ns['main']()
  return records,spawn,closed
 def test_read_failure_retains_workers_and_reports_stale_then_recovers(self):
  rows,spawn,closed=self.run_monitor(fail_reads=True);rows=[r for r in rows if'helper_status_read'in r];self.assertEqual(len(spawn),1);self.assertEqual(closed,[3]);self.assertEqual([r['helper_status_read']['stale']for r in rows],[False,True,False]);self.assertEqual(rows[1]['helper']['updated_at'],rows[0]['helper']['updated_at']);self.assertGreater(rows[2]['helper']['updated_at'],rows[1]['helper']['updated_at'])
 def test_telemetry_write_failure_does_not_restart_workers(self):
  rows,spawn,closed=self.run_monitor(fail_writes=True);self.assertEqual(len(spawn),1);self.assertEqual(closed,[3]);self.assertTrue(any(r.get('helper_status_read',{}).get('stale')is False for r in rows))
 def test_real_child_exit_is_still_detected(self):
  rows,spawn,closed=self.run_monitor(child_exit=True);rows=[r for r in rows if'helper_status_read'in r];self.assertTrue(any(r.get('helper_pid')is None and r.get('helper')is None and r['helper_status_read']['stale']for r in rows));self.assertEqual(closed,[3])
if __name__=='__main__':unittest.main(verbosity=2)
