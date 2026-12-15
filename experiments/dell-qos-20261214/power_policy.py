"""Private process-local execution-speed policy experiment 1.0.0."""
import ctypes as c
from ctypes import wintypes as w

class State(c.Structure):
 _fields_=[('Version',w.DWORD),('ControlMask',w.DWORD),('StateMask',w.DWORD)]

def api():
 k=c.WinDLL('kernel32',use_last_error=True)
 k.GetCurrentProcess.restype=w.HANDLE
 k.GetProcessInformation.argtypes=[w.HANDLE,c.c_int,c.POINTER(State),w.DWORD];k.GetProcessInformation.restype=w.BOOL
 k.SetProcessInformation.argtypes=[w.HANDLE,c.c_int,c.POINTER(State),w.DWORD];k.SetProcessInformation.restype=w.BOOL
 k.GetPriorityClass.argtypes=[w.HANDLE];k.GetPriorityClass.restype=w.DWORD
 return k,k.GetCurrentProcess()

def query():
 k,h=api();s=State(1,0,0)
 if not k.GetProcessInformation(h,4,c.byref(s),c.sizeof(s)):raise c.WinError(c.get_last_error())
 return dict(control_mask=s.ControlMask,state_mask=s.StateMask,priority_class=k.GetPriorityClass(h))

def apply(candidate):
 before=query()
 assert before['priority_class']==0x4000,'Private worker must retain below-normal scheduling priority'
 assert before['control_mask']==0 and before['state_mask']==0,'Unexpected inherited power policy; stop comparison'
 if candidate:
  k,h=api();s=State(1,1,0)
  if not k.SetProcessInformation(h,4,c.byref(s),c.sizeof(s)):raise c.WinError(c.get_last_error())
 after=query()
 assert after['priority_class']==before['priority_class']
 assert (after['control_mask'],after['state_mask'])==((1,0)if candidate else(0,0))
 return dict(candidate=candidate,before=before,after=after)

if __name__=='__main__':
 import json
 print(json.dumps(apply(True)))
