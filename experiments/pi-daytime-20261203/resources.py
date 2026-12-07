"""Read-only CPU/I/O sidecar 1.0.0, 2026-12-03; no job control."""
from pathlib import Path
import json,time
p=Path(__file__).resolve().parent;deadline=json.loads((p/'test-window.json').read_text())['recovery_due_utc']+360
cgroup=Path('/sys/fs/cgroup/system.slice/blink-pi-standby.service')
while time.time()<deadline:
 row=dict(utc=time.time())
 try:
  row['cpu_stat']={v.split()[0]:int(v.split()[1])for v in(cgroup/'cpu.stat').read_text().splitlines()}
  row['io_stat']=(cgroup/'io.stat').read_text()if(cgroup/'io.stat').exists()else None
  status=json.loads(Path('/home/dan/.local/share/BlinkDRS/pc-helper/pi-fallback/supervisor-status.json').read_text());row['supervisor']=status
  pid=status.get('worker_pid')
  if pid:
   proc=Path('/proc')/str(pid)
   row['worker_io']={v.split(':')[0]:int(v.split(':')[1])for v in(proc/'io').read_text().splitlines()}
 except(FileNotFoundError,PermissionError,ProcessLookupError,ValueError)as exc:row['observation_error']=repr(exc)
 with(p/'resources.jsonl').open('a')as f:f.write(json.dumps(row)+'\n')
 try:
  if json.loads((p/'comparison.json').read_text())['state']=='complete':break
 except(FileNotFoundError,json.JSONDecodeError):pass
 time.sleep(10)
