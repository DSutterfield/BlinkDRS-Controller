"""Read-only laptop resource headroom and real LAN API timings, bounded to pilot end."""
from pathlib import Path
from urllib.request import urlopen
import json,time,ctypes
P=Path(__file__).resolve().parent;end=json.loads((P/'live-start-console.txt').read_text())['end_utc']
class Memory(ctypes.Structure):_fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong),*[(n,ctypes.c_ulonglong)for n in('physical','available','pagefile','available_pagefile','virtual','available_virtual','extended')]]
def cpu():
 values=[ctypes.c_ulonglong()for _ in range(3)];assert ctypes.windll.kernel32.GetSystemTimes(*[ctypes.byref(v)for v in values]);return[v.value for v in values]
previous=cpu();print('Laptop headroom and LAN observation started',flush=True)
while time.time()<end:
 current=cpu();elapsed=(current[1]-previous[1])+(current[2]-previous[2]);busy=1-(current[0]-previous[0])/elapsed if elapsed else 0;previous=current
 m=Memory();m.length=ctypes.sizeof(m);assert ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m));row=dict(utc=time.time(),laptop_cpu_busy_fraction=busy,laptop_available_bytes=m.available,api={})
 for ep in('health','clips?limit=20','liveview/status','liveview/recording'):
  t=time.monotonic()
  try:
   with urlopen('http://192.168.0.124:8000/api/v1/'+ep,timeout=3)as r:json.load(r)
   row['api'][ep]=dict(ok=True,seconds=time.monotonic()-t)
  except Exception as e:row['api'][ep]=dict(ok=False,seconds=time.monotonic()-t,error=type(e).__name__)
 with(P/'lan-samples.jsonl').open('a')as f:f.write(json.dumps(row)+'\n')
 time.sleep(min(10,max(.1,end-time.time())))
print('Laptop and LAN observation complete',flush=True)
