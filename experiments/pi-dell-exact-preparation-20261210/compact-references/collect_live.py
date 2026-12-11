from pathlib import Path
import subprocess,json,shutil
P=Path(__file__).resolve().parent;REMOTE='C:/Users/DanSu/Documents/Codex/2026-10-16/mo/work/remote/bin/Debug/net10.0-windows/Remote.dll';RP='/home/dan/BlinkDVR/.deployment-checks/pi-compact-references-20261210/';D=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellAnalyzer')
for n in('final_check.py',):subprocess.run(['dotnet',REMOTE,'upload',str(P/n),RP+n],check=True)
(P/'finish-live.sh').write_text('set -eu\npython3 -B '+RP+'final_check.py\npython3 -B '+RP+'capture-runtime.py\n',newline='\n')
r=subprocess.run(['dotnet',REMOTE,str(P/'finish-live.sh')],capture_output=True,text=True,check=True);(P/'final-console.txt').write_text(r.stdout+r.stderr)
for n in('final-check.json','pi-runtime.json','live-config.json','live-progress.json','live-complete.json','live-samples.jsonl','live-transfers.jsonl','qualification.json','result.json','host-result.json','drain-start.json','claims-resumed.json'):
 subprocess.run(['dotnet',REMOTE,'download',RP+n,str(P/n)],check=True)
(P/'private').mkdir(exist_ok=True);shutil.copyfile(D/'data/rpc-events.jsonl',P/'private/rpc-events-final.jsonl')
print('Collected native live outcome, runtime inventory and private RPC timing evidence')
