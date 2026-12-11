from pathlib import Path
import time,json,subprocess
P=Path('/home/dan/BlinkDVR/.deployment-checks/pi-exact-fastcache-20261210');M=Path('/home/dan/.local/share/BlinkDRS/pc-helper/claims-paused');OWN='Pi exact fast cache private comparison 20261210\n'
for i in range(300):
 time.sleep(10)
 try:expires=json.loads((P/'heartbeat.json').read_text())['expires']
 except (OSError,ValueError):expires=0
 if time.time()>expires:
  subprocess.run(['sudo','-n','systemctl','stop','blink-exact-fastcache-20261210.service'],check=True)
  from pause_ownership import release
  release()
  break
