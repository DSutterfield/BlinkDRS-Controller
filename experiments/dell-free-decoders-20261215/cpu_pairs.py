"""Private Windows affinity checks; setters affect only the calling private process."""
import ctypes,os,struct

def kernel():
 if os.name!='nt' or ctypes.sizeof(ctypes.c_void_p)!=8:raise ValueError('64-bit Windows required')
 k=ctypes.WinDLL('kernel32',use_last_error=True)
 k.GetCurrentProcess.restype=ctypes.c_void_p
 k.GetProcessAffinityMask.argtypes=[ctypes.c_void_p,ctypes.POINTER(ctypes.c_size_t),ctypes.POINTER(ctypes.c_size_t)];k.GetProcessAffinityMask.restype=ctypes.c_int
 k.SetProcessAffinityMask.argtypes=[ctypes.c_void_p,ctypes.c_size_t];k.SetProcessAffinityMask.restype=ctypes.c_int
 k.OpenProcess.argtypes=[ctypes.c_uint32,ctypes.c_int,ctypes.c_uint32];k.OpenProcess.restype=ctypes.c_void_p
 k.CloseHandle.argtypes=[ctypes.c_void_p];k.CloseHandle.restype=ctypes.c_int
 return k

def masks(pid=None):
 k=kernel();handle=k.GetCurrentProcess()if pid is None else k.OpenProcess(0x0400,False,pid)
 if not handle:raise ctypes.WinError(ctypes.get_last_error())
 try:
  process=ctypes.c_size_t();system=ctypes.c_size_t()
  if not k.GetProcessAffinityMask(handle,ctypes.byref(process),ctypes.byref(system)):raise ctypes.WinError(ctypes.get_last_error())
  return dict(process_mask=process.value,system_mask=system.value)
 finally:
  if pid is not None:k.CloseHandle(handle)

def parse_cores(raw):
 cores=[];offset=0
 while offset<len(raw):
  if offset+32>len(raw):raise ValueError('Truncated processor relationship')
  relationship,size=struct.unpack_from('<II',raw,offset)
  if relationship!=0 or size<48 or offset+size>len(raw):raise ValueError('Unexpected core record')
  flags,efficiency=struct.unpack_from('<BB',raw,offset+8);groups=struct.unpack_from('<H',raw,offset+30)[0]
  if groups!=1:raise ValueError('Core spans processor groups')
  mask,group=struct.unpack_from('<QH',raw,offset+32)
  if not mask:raise ValueError('Empty core mask')
  cores.append(dict(mask=mask,group=group,flags=flags,efficiency_class=efficiency));offset+=size
 if not cores:raise ValueError('No physical cores found')
 return cores

def topology():
 k=kernel();k.GetActiveProcessorGroupCount.restype=ctypes.c_uint16
 k.GetLogicalProcessorInformationEx.argtypes=[ctypes.c_int,ctypes.c_void_p,ctypes.POINTER(ctypes.c_uint32)];k.GetLogicalProcessorInformationEx.restype=ctypes.c_int
 length=ctypes.c_uint32();ok=k.GetLogicalProcessorInformationEx(0,None,ctypes.byref(length))
 if ok or ctypes.get_last_error()!=122 or not 48<=length.value<=1024**2:raise ValueError('Unexpected topology buffer request')
 data=ctypes.create_string_buffer(length.value)
 if not k.GetLogicalProcessorInformationEx(0,data,ctypes.byref(length)):raise ctypes.WinError(ctypes.get_last_error())
 return dict(active_groups=k.GetActiveProcessorGroupCount(),cores=parse_cores(data.raw[:length.value]),**masks())

def plan(info):
 cores=info['cores']
 if info['active_groups']!=1 or len(cores)!=6:raise ValueError('This experiment requires one group and six physical cores')
 values=[]
 for core in cores:
  if core['group']!=0 or core['flags']!=0 or core['mask'].bit_count()!=1 or core['efficiency_class']!=0:raise ValueError('Expected six homogeneous non-SMT cores')
  values.append(core['mask'])
 if len(set(values))!=6 or sum(values)!=info['system_mask']:raise ValueError('Core coverage mismatch')
 if info['process_mask']!=info['system_mask']:raise ValueError('Parent process already constrained')
 values.sort();pairs=[values[i]|values[i+1]for i in range(0,6,2)]
 return dict(full_mask=info['system_mask'],pairs=pairs,core_masks=values)

def expected(mode,slot,layout):
 if type(slot)is not int or slot not in(1,2,3):raise ValueError('Invalid private slot')
 if mode not in('baseline-before','torch2-control','pinned-control','candidate','baseline-after'):raise ValueError('Unknown experiment arm')
 return layout['pairs'][slot-1]if mode in('candidate','pinned-control')else layout['full_mask']

def set_self(mask):
 current=masks()
 if type(mask)is not int or mask<=0 or mask&~current['system_mask']:raise ValueError('Invalid affinity mask')
 k=kernel()
 if not k.SetProcessAffinityMask(k.GetCurrentProcess(),mask):raise ctypes.WinError(ctypes.get_last_error())
 result=masks()
 if result['process_mask']!=mask:raise ValueError('Actual affinity does not match request')
 return result

def apply(mode,slot):
 info=topology();layout=plan(info);mask=expected(mode,slot,layout)
 if mode in('candidate','pinned-control'):set_self(mask)
 if masks()['process_mask']!=mask:raise ValueError('Private worker affinity mismatch')
 return dict(mode=mode,slot=slot,requested_mask=mask,layout=layout,actual=masks(),topology=info)
