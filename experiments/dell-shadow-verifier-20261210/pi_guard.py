from pathlib import Path
import json,time,subprocess
P=Path('/home/dan/BlinkDVR/.deployment-checks/dell-shadow-verifier-20261210')
for i in range(300):
 time.sleep(10)
 if(P/'pi-result.json').exists():break
 try:expires=json.loads((P/'heartbeat.json').read_text())['expires']
 except(OSError,ValueError):expires=0
 if time.time()>expires:
  subprocess.run(['sudo','-n','systemctl','stop','blink-shadow-reference-20261210'],check=True)
  import pi_cleanup
  break
