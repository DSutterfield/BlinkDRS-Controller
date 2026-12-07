"""Safe drain and resource guard for private complete-path fixture1.0.0."""
from pathlib import Path
import sys,time,json,subprocess,os,signal,sqlite3,traceback
from urllib.request import urlopen
P=Path('/home/dan/BlinkDVR/.deployment-checks/pi-live-opt-20261206');sys.path[:0]=[str(P),'/home/dan/BlinkDRS-Controller'];from pilot_control import MARK,TEXT,pause,release,verify
from pi_standby_supervisor import memory_budget
start=time.time();child=None;error=None;peak=0;http=[]
def check():
 for ep in('health','clips?limit=10','liveview/status','liveview/recording'):
  t=time.perf_counter()
  with urlopen('http://127.0.0.1:8000/api/v1/'+ep,timeout=3)as r:v=json.load(r)
  elapsed=time.perf_counter()-t;http.append(elapsed);assert elapsed<2,'Controller responsiveness guard'
  if ep=='liveview/status':assert not v.get('active'),'Live View takes priority'
  if ep=='liveview/recording':assert v.get('state')in('idle','saved'),'Recording takes priority'
 assert int(Path('/sys/class/thermal/thermal_zone0/temp').read_text())<78000
try:
 verify();pause();zero=None;deadline=time.time()+1800
 while time.time()<deadline:
  with sqlite3.connect('file:/home/dan/BlinkDVR/blink_catalog.db?mode=ro',uri=True)as c:n=c.execute("SELECT count(*)FROM pc_helper_leases WHERE status='leased'AND expires>?",(time.time(),)).fetchone()[0]
  zero=(zero or time.time())if n==0 else None
  if zero and time.time()-zero>25:break
  check();time.sleep(5)
 else:raise TimeoutError('Safe private fixture drain30minutes')
 begun=time.time()
 with(P/'capture-full-fixture.log').open('w')as log:
  child=subprocess.Popen(['/home/dan/BlinkDRS-Controller/.venv-ai/bin/python','-B',str(P/'test_capture_full.py')],stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
  while child.poll()is None:
   good,available,rss=memory_budget(child.pid);peak=max(peak,rss);assert good,'Original memory guard'
   assert time.time()-begun<1200,'Private fixture20minute budget';check();time.sleep(2)
 assert child.returncode==0,json.loads((P/'capture-full-fixture-result.json').read_text())
except BaseException:error=traceback.format_exc()
finally:
 if child and child.poll()is None:
  os.killpg(child.pid,signal.SIGTERM)
  try:child.wait(timeout=10)
  except subprocess.TimeoutExpired:os.killpg(child.pid,signal.SIGKILL);child.wait()
 if error:release()
 out=dict(passed=error is None,error=error,seconds=time.time()-start,peak_rss_mib=peak/1024**2,http_requests=len(http),http_max_ms=max(http)*1000 if http else None,owned_pause_held_for_restart=MARK.exists());(P/'capture-full-guard-result.json').write_text(json.dumps(out,indent=2));print(json.dumps(out),flush=True)
