from pathlib import Path
import subprocess,json,hashlib,ast
P=Path(__file__).resolve().parent;REMOTE='C:/Users/DanSu/Documents/Codex/2026-10-16/mo/work/remote/bin/Debug/net10.0-windows/Remote.dll';RP='/home/dan/BlinkDVR/.deployment-checks/dell-shadow-verifier-20261210/'
names=['comparison_case.py','pi_coordinator.py','pi_observer.py','pi_guard.py','pi_cleanup.py','shadow_comparison.py','test_shadow_reporting.py','route-flags.json']
pins={}
for n in names:
 if n.endswith('.py'):ast.parse((P/n).read_text())
 pins[n]=hashlib.sha256((P/n).read_bytes()).hexdigest();subprocess.run(['dotnet',REMOTE,'upload',str(P/n),RP+n],check=True)
(P/'harness-hashes.json').write_text(json.dumps(pins,indent=2));subprocess.run(['dotnet',REMOTE,'upload',str(P/'harness-hashes.json'),RP+'harness-hashes.json'],check=True)
(P/'start-pi.sh').write_text('''set -eu
P=/home/dan/BlinkDVR/.deployment-checks/dell-shadow-verifier-20261210
/home/dan/BlinkDRS-Controller/.venv-ai/bin/python -B "$P/test_shadow_reporting.py"
/home/dan/BlinkDRS-Controller/.venv-ai/bin/python -B "$P/comparison_case.py" baseline --selftest
sudo -n systemd-run --quiet --unit=blink-shadow-reference-observer-20261210 --uid=dan -p CPUQuota=20% -p MemoryMax=128M -p MemorySwapMax=0 -p RuntimeMaxSec=46min /usr/bin/python3 -B "$P/pi_observer.py"
sudo -n systemd-run --quiet --unit=blink-shadow-reference-guard-20261210 --uid=dan -p CPUQuota=10% -p MemoryMax=64M -p RuntimeMaxSec=47min /usr/bin/python3 -B "$P/pi_guard.py"
sudo -n systemd-run --quiet --unit=blink-shadow-reference-20261210 --uid=dan -p CPUQuota=100% -p MemoryMax=1536M -p MemorySwapMax=0 -p Nice=19 -p IOWeight=1 -p RuntimeMaxSec=42min -p "ExecStopPost=/usr/bin/python3 -B $P/pi_cleanup.py" /home/dan/BlinkDRS-Controller/.venv-ai/bin/python -B "$P/pi_coordinator.py"
''',newline='\n');print('Private Pi harness and independent safeguards staged; no pause acquired yet')
