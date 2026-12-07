"""Bound private profiling with production-equivalent RSS and API safety checks."""
import json,subprocess,time,sys,os,signal,threading
from pathlib import Path
from urllib.request import urlopen
p=Path(__file__).resolve().parent;sys.path.insert(0,str(p/'source'))
from pi_standby_supervisor import memory_budget
assert json.loads((p/'prepared.json').read_text())['source_pins']==170
cases=sys.argv[1:]or['loaded','released','lean'];results=[]
for mode in cases:
 name='profile-'+mode+'-40906';run=p/name
 if(p/'profile-stop').exists():(p/'profile-stop').unlink()
 log=(p/(name+'.log')).open('w')
 cmd=['sudo','-n','systemd-run','--quiet','--wait','--pipe','--collect','--unit','blink-memory-'+mode+'-20261202','--uid=dan','--property=Nice=19','--property=CPUQuota=100%','--property=IOWeight=1','/home/dan/BlinkDRS-Controller/.venv-ai/bin/python','-B',str(p/'memory-profile.py'),'--mode',mode,'--cid','40906']
 child=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT);start=time.monotonic();unsafe=None;bad=0;last_http=0
 (p/'run-status.json').write_text(json.dumps(dict(state='running',mode=mode,results=results)))
 while child.poll()is None:
  # Find only the exact private profiler, not normal Pi/PC workers.
  for proc in Path('/proc').iterdir():
   if not proc.name.isdigit():continue
   try:argv=(proc/'cmdline').read_bytes().split(b'\0')
   except(FileNotFoundError,PermissionError,ProcessLookupError):continue
   if str(p/'memory-profile.py').encode()not in argv or mode.encode()not in argv:continue
   ok,available,used=memory_budget(int(proc.name))
   with(p/'rss-samples.jsonl').open('a')as f:f.write(json.dumps(dict(utc=time.time(),mode=mode,pid=int(proc.name),rss_bytes=used,available_bytes=available,ok=ok))+'\n')
   if not ok:unsafe='Production-equivalent RSS/memory reserve guard reached'
  if time.monotonic()-last_http>=2:
   last_http=time.monotonic()
   for endpoint in('health','liveview/status','liveview/recording','clips?limit=10'):
    t=time.perf_counter();error=None
    try:
     with urlopen('http://127.0.0.1:8000/api/v1/'+endpoint,timeout=3)as response:d=json.load(response)
     if endpoint=='liveview/status'and d['active']or endpoint=='liveview/recording'and d['state']not in('idle','saved'):unsafe='Live camera activity started'
    except Exception as exc:error=repr(exc)
    seconds=time.perf_counter()-t;bad=bad+1 if error or seconds>2 else 0
    with(p/'http-samples.jsonl').open('a')as f:f.write(json.dumps(dict(utc=time.time(),mode=mode,endpoint=endpoint,seconds=seconds,error=error))+'\n')
    if bad>=3:unsafe='Controller safety-response guard reached'
   temp=int(Path('/sys/class/thermal/thermal_zone0/temp').read_text())/1000
   if temp>78:unsafe='Thermal guard reached'
  if time.monotonic()-start>3600:unsafe='Private profile timeout'
  if unsafe:
   (p/'profile-stop').write_text(unsafe)
   subprocess.run(['sudo','-n','systemctl','stop','blink-memory-'+mode+'-20261202.service'],check=False,capture_output=True);break
  time.sleep(.5)
 try:child.wait(timeout=15)
 except subprocess.TimeoutExpired:child.terminate();child.wait(timeout=10)
 log.close();result=dict(mode=mode,returncode=child.returncode,seconds=time.monotonic()-start,safety_stop=unsafe)
 results.append(result);(p/'run-status.json').write_text(json.dumps(dict(state='running',mode=mode,results=results)))
 if unsafe and unsafe!='Production-equivalent RSS/memory reserve guard reached':break
(p/'run-status.json').write_text(json.dumps(dict(state='complete',results=results)));print(json.dumps(results),flush=True)


