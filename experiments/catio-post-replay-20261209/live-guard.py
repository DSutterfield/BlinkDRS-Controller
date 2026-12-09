"""Pilot observer guard: disable next-attempt cache, never cancel analysis."""
from pathlib import Path
import json,time,os,signal
P=Path('/home/dan/BlinkDVR/.deployment-checks/catio-post-replay-20261209');D=P/'live';H=Path('/home/dan/.local/share/BlinkDRS/pc-helper');reason=None;bad={};seen=set();peak=0;monitor_error=None
def disable():
 c=json.loads((H/'config.json').read_text());c['prepared_identity_scoring']=False;t=H/'config.frame-cache-safety.json';t.write_text(json.dumps(c,indent=2));os.chmod(t,0o600);os.replace(t,H/'config.json')
try:
 cfg=json.loads((D/'config.json').read_text());stop=cfg['stop_utc']+30
 while time.time()<stop:
  if(D/'complete.json').exists():break
  if(D/'samples.jsonl').exists():
   lines=(D/'samples.jsonl').read_text().splitlines()
   for raw in lines:
    r=json.loads(raw)
    if r['utc']in seen:continue
    seen.add(r['utc'])
    for ep,a in r['api'].items():
     bad[ep]=bad.get(ep,0)+1 if not a['ok']or a['seconds']>1.5 else 0
     if bad[ep]>=3:reason='Three consecutive slow or unsuccessful controller probes: '+ep
    if r['available_bytes']<512*1024**2:reason='Host memory reserve below 512 MiB'
    for proc in r['processes']:
     m=proc['limits'];peak=max(peak,int(m.get('memory.peak','0')))
     events=dict(l.split()for l in m.get('memory.events','').splitlines())
     if int(events.get('oom_kill',0))or int(events.get('oom',0)):reason='Validation cgroup OOM event'
     if int(m.get('memory.peak','0'))>=1440*1024**2:reason='Validation cgroup peak reached 1440 MiB'
  for f in(D/'cache-audit').glob('*.json'):
   a=json.loads(f.read_text());m=a.get('metrics',{})
   if a.get('error'):reason='Cache-enabled replay error: '+a['error']
   if m.get('peak_bytes',0)>128*1024**2:reason='Cache byte bound exceeded'
   if m.get('allocation_fallbacks',0):reason='Cache allocation pressure; native fallback retained'
   if m.get('enabled')and not m.get('frames_cleared'):reason='Cache cleanup telemetry failed'
  if reason:
   disable();break
  time.sleep(5)
 if not(D/'complete.json').exists()and reason is None:raise RuntimeError('Pilot observer did not complete')
except BaseException as exc:
 monitor_error=type(exc).__name__+': '+str(exc);reason='Pilot guard failure: '+monitor_error;disable()
finally:
 (D/'guard-result.json').write_text(json.dumps(dict(utc=time.time(),scoring_disabled=bool(reason),reason=reason,samples=len(seen),observed_cgroup_peak_bytes=peak,never_cancelled_jobs=True,monitor_error=monitor_error,observer_complete=(D/'complete.json').exists()),indent=2))
