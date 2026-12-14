"""Release only this owned claim pause after loss of coordinator heartbeat."""
from pathlib import Path
import json,time
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-analysis-profile-20261214');M=Path('/home/dan/.local/share/BlinkDRS/pc-helper/claims-paused');owner='Dell analysis profiling20261214\n'
while M.exists()and M.read_text()==owner:
 try:expires=json.loads((P/'guard-lease.json').read_text())['expires_utc']
 except(ValueError,OSError,KeyError):expires=0
 if time.time()>=expires:
  if M.exists()and M.read_text()==owner:M.unlink()
  (P/'guard-result.json').write_text(json.dumps(dict(utc=time.time(),owned_pause_released=True,reason='Coordinator heartbeat expired',never_cancelled_analysis=True)));break
 time.sleep(5)
