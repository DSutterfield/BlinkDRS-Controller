"""Release only this owned claim pause after loss of coordinator heartbeat."""
from pathlib import Path
import json,time,subprocess
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-thread-wait-20261214');M=Path('/home/dan/.local/share/BlinkDRS/pc-helper/claims-paused');owner='Dell thread wait comparison20261214\n'
while M.exists()and M.read_text()==owner:
 try:expires=json.loads((P/'guard-lease.json').read_text())['expires_utc']
 except(ValueError,OSError,KeyError):expires=0
 if time.time()>=expires:
  for unit in('blink-dell-thread-wait-recognition-20261214.service','blink-dell-thread-wait-snapshot-20261214.service'):subprocess.run(['sudo','-n','systemctl','stop',unit],capture_output=True,timeout=20)
  if M.exists()and M.read_text()==owner:M.unlink()
  (P/'guard-result.json').write_text(json.dumps(dict(utc=time.time(),owned_pause_released=True,reason='Coordinator heartbeat expired',never_cancelled_analysis=True)));break
 time.sleep(5)
