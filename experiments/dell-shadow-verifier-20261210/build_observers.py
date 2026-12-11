from pathlib import Path
import ast
P=Path(__file__).resolve().parent;Q=P.parent/'pi-exact-preparation-20261210'
s=(Q/'observer.py').read_text().replace('pi-exact-preparation-20261210','dell-shadow-verifier-20261210').replace('blink-exact-preparation-20261210','blink-shadow-reference-20261210').replace('Pi exact preparation private comparison 20261210','Pi broader shadow reference20261210');s=s.replace("(P/'observer-result.json')","(P/'pi-observer-result.json')");ast.parse(s);(P/'pi_observer.py').write_text(s)
(P/'pi_guard.py').write_text("from pathlib import Path\nimport json,time,subprocess\nP=Path('/home/dan/BlinkDVR/.deployment-checks/dell-shadow-verifier-20261210')\nfor i in range(300):\n time.sleep(10)\n if(P/'pi-result.json').exists():break\n try:expires=json.loads((P/'heartbeat.json').read_text())['expires']\n except(OSError,ValueError):expires=0\n if time.time()>expires:\n  subprocess.run(['sudo','-n','systemctl','stop','blink-shadow-reference-20261210'],check=True)\n  import pi_cleanup\n  break\n")
print('Built independent native observer/watchdog and exact-owned pause cleanup')
