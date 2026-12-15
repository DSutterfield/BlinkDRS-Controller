"""Start only a newly created owned child with its final affinity before execution."""
import ctypes,subprocess
from cpu_pairs import kernel,masks

class ThreadEntry(ctypes.Structure):
 _fields_=[('size',ctypes.c_uint32),('usage',ctypes.c_uint32),('tid',ctypes.c_uint32),('pid',ctypes.c_uint32),('base_priority',ctypes.c_int32),('delta_priority',ctypes.c_int32),('flags',ctypes.c_uint32)]

def decoder_mask(mode,slot,layout):
 if type(slot)is not int or slot not in(1,2,3):raise ValueError('Invalid private slot')
 if mode not in('baseline-before','torch2-control','pinned-control','candidate','baseline-after'):raise ValueError('Unknown private arm')
 return layout['pairs'][slot-1]if mode=='pinned-control'else layout['full_mask']

def primary_thread(k,pid):
 k.CreateToolhelp32Snapshot.argtypes=[ctypes.c_uint32,ctypes.c_uint32];k.CreateToolhelp32Snapshot.restype=ctypes.c_void_p
 k.Thread32First.argtypes=[ctypes.c_void_p,ctypes.POINTER(ThreadEntry)];k.Thread32First.restype=ctypes.c_int
 k.Thread32Next.argtypes=k.Thread32First.argtypes;k.Thread32Next.restype=ctypes.c_int
 snapshot=k.CreateToolhelp32Snapshot(4,0)
 if snapshot==ctypes.c_void_p(-1).value or not snapshot:raise ctypes.WinError(ctypes.get_last_error())
 try:
  entry=ThreadEntry();entry.size=ctypes.sizeof(entry);ok=k.Thread32First(snapshot,ctypes.byref(entry));ids=[]
  while ok:
   if entry.size<16:raise ValueError('Truncated thread entry')
   if entry.pid==pid:ids.append(entry.tid)
   entry.size=ctypes.sizeof(entry);ok=k.Thread32Next(snapshot,ctypes.byref(entry))
  if ctypes.get_last_error()!=18:raise ctypes.WinError(ctypes.get_last_error())
  if len(ids)!=1:raise ValueError('New suspended child must have exactly one primary thread')
  return ids[0]
 finally:k.CloseHandle(snapshot)

def start(command,mask,**kwargs):
 current=masks()
 if type(mask)is not int or mask<=0 or mask&~current['system_mask']:raise ValueError('Invalid child affinity')
 if kwargs.get('shell')or kwargs.get('executable')or kwargs.get('startupinfo'):raise ValueError('Unexpected private child launch override')
 kwargs['creationflags']=kwargs.get('creationflags',0)|4
 process=subprocess.Popen(command,**kwargs);thread=None;k=kernel()
 try:
  handle=ctypes.c_void_p(int(process._handle));k.GetProcessId.argtypes=[ctypes.c_void_p];k.GetProcessId.restype=ctypes.c_uint32
  if k.GetProcessId(handle)!=process.pid:raise ValueError('Owned Popen handle/PID mismatch')
  if not k.SetProcessAffinityMask(handle,mask):raise ctypes.WinError(ctypes.get_last_error())
  actual=masks(process.pid)
  if actual['process_mask']!=mask:raise ValueError('Child affinity readback mismatch')
  tid=primary_thread(k,process.pid)
  k.OpenThread.argtypes=[ctypes.c_uint32,ctypes.c_int,ctypes.c_uint32];k.OpenThread.restype=ctypes.c_void_p
  k.GetProcessIdOfThread.argtypes=[ctypes.c_void_p];k.GetProcessIdOfThread.restype=ctypes.c_uint32
  k.ResumeThread.argtypes=[ctypes.c_void_p];k.ResumeThread.restype=ctypes.c_uint32
  thread=k.OpenThread(0x0802,False,tid)
  if not thread:raise ctypes.WinError(ctypes.get_last_error())
  if k.GetProcessIdOfThread(thread)!=process.pid:raise ValueError('Primary thread owner mismatch')
  if masks()!=current:raise ValueError('Decoder launch changed worker affinity')
  if k.ResumeThread(thread)!=1:raise ValueError('New child was not suspended exactly once')
  process._private_affinity=dict(pid=process.pid,requested_mask=mask,actual=actual,configured_before_resume=True,worker_mask_unchanged=True)
  return process
 except BaseException:
  if process.poll()is None:process.terminate()
  process.wait(timeout=5)
  if process.stdout:process.stdout.close()
  if process.stderr:process.stderr.close()
  raise
 finally:
  if thread:k.CloseHandle(thread)

class ReaderSubprocess:
 """Module-local view; never replaces subprocess.Popen globally."""
 def __init__(self,executable,mask,records):self.executable=executable;self.mask=mask;self.records=records
 def __getattr__(self,name):return getattr(subprocess,name)
 def Popen(self,command,**kwargs):
  from pathlib import Path
  if not isinstance(command,list)or Path(command[0]).resolve()!=Path(self.executable).resolve():raise ValueError('Only the pinned source renderer is allowed')
  process=start(command,self.mask,**kwargs);self.records.append(process._private_affinity);return process
