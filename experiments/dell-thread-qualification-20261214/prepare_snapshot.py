"""Read-only online snapshot setup with API/memory/temperature guards."""
from pathlib import Path
import subprocess,json,time,sys
from json_atomic import atomic_json
P=Path(__file__).resolve().parent;REMOTE='C:/Users/DanSu/Documents/Codex/2026-10-16/mo/work/remote/bin/Debug/net10.0-windows/Remote.dll'
def remote(name):
 value=subprocess.run(['dotnet',REMOTE,str(P/name)],capture_output=True,text=True,timeout=50)
 if value.returncode:raise RuntimeError(name+': '+value.stdout+'\n'+value.stderr)
 return value.stdout
complete=False;bad=0
try:
 finishing=sys.argv[1:]==['--finish-existing']
 remote('finish-snapshot-start.sh'if finishing else'snapshot-start.sh');deadline=time.time()+(650 if finishing else 930)
 while True:
  health=json.loads(remote('online-health.sh'));snapshot=json.loads(remote('snapshot-status.sh'))
  with(P/'snapshot-online-health.jsonl').open('a')as stream:stream.write(json.dumps(health)+'\n')
  bad=bad+1 if any(row['seconds']>1.5 for row in health['api'].values())else 0
  assert bad<3 and health['available_kib']>1024**2 and health['temperature_c']<78,'Private online-copy resource guard'
  assert not health['api']['liveview/status']['active']and health['api']['liveview/recording']['state']in('idle','saved'),'Live View/recording takes priority'
  atomic_json(P/'snapshot-online-status.json',dict(utc=time.time(),snapshot=snapshot,health=health))
  if snapshot['state']=='complete':complete=True;break
  if snapshot['state']=='stopped':raise RuntimeError(snapshot.get('error','Snapshot stopped'))
  if time.time()>deadline:raise TimeoutError('Private online snapshot setup deadline')
  time.sleep(10)
finally:
 if not complete:remote('stop-private.sh')
