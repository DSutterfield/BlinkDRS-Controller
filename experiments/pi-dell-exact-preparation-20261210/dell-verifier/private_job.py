"""Windows private-worker containment1.0.0,2026-12-10; never owns live workers."""
import ctypes,os,subprocess,sys,time,json
from ctypes import wintypes as w

class BASIC(ctypes.Structure):
 _fields_=[('process_time',ctypes.c_int64),('job_time',ctypes.c_int64),('flags',w.DWORD),('minimum_working_set',ctypes.c_size_t),('maximum_working_set',ctypes.c_size_t),('active_limit',w.DWORD),('affinity',ctypes.c_size_t),('priority',w.DWORD),('scheduling',w.DWORD)]
class IO(ctypes.Structure):
 _fields_=[(n,ctypes.c_uint64)for n in('read_ops','write_ops','other_ops','read_bytes','write_bytes','other_bytes')]
class EXTENDED(ctypes.Structure):
 _fields_=[('basic',BASIC),('io',IO),('process_memory',ctypes.c_size_t),('job_memory',ctypes.c_size_t),('peak_process_memory',ctypes.c_size_t),('peak_job_memory',ctypes.c_size_t)]
class CPU(ctypes.Structure):_fields_=[('flags',w.DWORD),('rate',w.DWORD)]
class MEMORY(ctypes.Structure):
 _fields_=[('length',w.DWORD),('load',w.DWORD)]+[(n,ctypes.c_uint64)for n in('total','available','page_total','page_available','virtual_total','virtual_available','extended')]

class Job:
 def __init__(self):
  self.k=ctypes.WinDLL('kernel32',use_last_error=True);k=self.k
  k.CreateJobObjectW.argtypes=[ctypes.c_void_p,w.LPCWSTR];k.CreateJobObjectW.restype=w.HANDLE
  k.SetInformationJobObject.argtypes=[w.HANDLE,ctypes.c_int,ctypes.c_void_p,w.DWORD];k.QueryInformationJobObject.argtypes=[w.HANDLE,ctypes.c_int,ctypes.c_void_p,w.DWORD,ctypes.c_void_p];k.AssignProcessToJobObject.argtypes=[w.HANDLE,w.HANDLE];k.CloseHandle.argtypes=[w.HANDLE]
  self.handle=k.CreateJobObjectW(None,None)
  if not self.handle:raise ctypes.WinError(ctypes.get_last_error())
  self.limit=1536*1024**2;self.rate=max(1,10000//(os.cpu_count()or 1));limits=EXTENDED();limits.basic.flags=0x2000|0x200|0x20;limits.basic.priority=0x4000;limits.job_memory=self.limit
  if not k.SetInformationJobObject(self.handle,9,ctypes.byref(limits),ctypes.sizeof(limits)):self.close();raise ctypes.WinError(ctypes.get_last_error())
  cpu=CPU(1|4,self.rate)
  if not k.SetInformationJobObject(self.handle,15,ctypes.byref(cpu),ctypes.sizeof(cpu)):self.close();raise ctypes.WinError(ctypes.get_last_error())
  proof=self.info();assert proof['memory_limit']==self.limit and proof['cpu_rate']==self.rate and proof['kill_on_close']
 def assign(self,child):
  if not self.k.AssignProcessToJobObject(self.handle,int(child._handle)):raise ctypes.WinError(ctypes.get_last_error())
 def info(self):
  limits=EXTENDED();cpu=CPU()
  if not self.k.QueryInformationJobObject(self.handle,9,ctypes.byref(limits),ctypes.sizeof(limits),None):raise ctypes.WinError(ctypes.get_last_error())
  if not self.k.QueryInformationJobObject(self.handle,15,ctypes.byref(cpu),ctypes.sizeof(cpu),None):raise ctypes.WinError(ctypes.get_last_error())
  return {'memory_limit':limits.job_memory,'peak_memory':limits.peak_job_memory,'cpu_rate':cpu.rate,'cpu_flags':cpu.flags,'kill_on_close':bool(limits.basic.flags&0x2000),'below_normal':limits.basic.priority==0x4000}
 def close(self):
  if self.handle:self.k.CloseHandle(self.handle);self.handle=None

def available_memory():
 k=ctypes.WinDLL('kernel32',use_last_error=True);v=MEMORY();v.length=ctypes.sizeof(v)
 if not k.GlobalMemoryStatusEx(ctypes.byref(v)):raise ctypes.WinError(ctypes.get_last_error())
 return v.available

def selftest():
 job=Job();start=time.monotonic();child=subprocess.Popen([sys.executable,'-c','import time;time.sleep(30)'],creationflags=0x08004000)
 try:job.assign(child);proof=job.info()
 finally:job.close()
 try:child.wait(timeout=5)
 except subprocess.TimeoutExpired:child.terminate();child.wait(timeout=5);raise AssertionError('Owned job child survived job close')
 assert time.monotonic()-start<5
 return {'passed':True,'owned_child_killed_on_close':True,'job':proof,'available_bytes':available_memory()}

if __name__=='__main__':print(json.dumps(selftest()))
