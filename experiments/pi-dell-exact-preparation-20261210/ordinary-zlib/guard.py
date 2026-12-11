from pathlib import Path
import time,json,subprocess
P=Path('/home/dan/BlinkDVR/.deployment-checks/pi-exact-preparation-20261210');M=Path('/home/dan/.local/share/BlinkDRS/pc-helper/claims-paused');OWN='Pi exact preparation private comparison 20261210\n'
for i in range(300):
 time.sleep(10)
 try:expires=json.loads((P/'heartbeat.json').read_text())['expires']
 except (OSError,ValueError):expires=0
 if time.time()>expires:
  subprocess.run(['sudo','-n','systemctl','stop','blink-exact-preparation-20261210.service'],check=True)
  if M.exists()and M.read_text()==OWN:M.unlink()
  break
