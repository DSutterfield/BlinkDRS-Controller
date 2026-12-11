from pathlib import Path
import subprocess,json,time,shutil
P=Path(__file__).resolve().parent;REMOTE='C:/Users/DanSu/Documents/Codex/2026-10-16/mo/work/remote/bin/Debug/net10.0-windows/Remote.dll';RP='/home/dan/BlinkDVR/.deployment-checks/dell-shadow-verifier-20261210/';D=Path(r'\\DRS01_SVR\Users\DanSu\AppData\Local\BlinkDRS\DellBenchmark\shadow-verifier-20261210')
assert json.loads((P/'completed.json').read_text())['test_completed'];subprocess.run(['dotnet',REMOTE,'upload',str(P/'final_check.py'),RP+'final_check.py'],check=True)
(P/'final-check.sh').write_text('set -eu\npython3 -B '+RP+'final_check.py\n',newline='\n')
time.sleep(12);result=subprocess.run(['dotnet',REMOTE,str(P/'final-check.sh')],capture_output=True,text=True,check=True);(P/'final-console.txt').write_text(result.stdout+result.stderr)
for n in('final-check.json','live-samples.jsonl','live-config.json','live-complete.json','live-transfers.jsonl','shadow-finished.json','snapshot-samples.jsonl'):
 subprocess.run(['dotnet',REMOTE,'download',RP+n,str(P/n)],check=True)
for n in('completed.json','progress.json','job-selftest.json','samples.jsonl','status.json'):shutil.copyfile(D/n,P/('dell-'+n))
prod=D.parent.parent/'DellAnalyzer';(P/'private').mkdir(exist_ok=True);shutil.copyfile(prod/'data/rpc-events.jsonl',P/'private/rpc-events-final.jsonl')
print('Collected private paired outputs and live postflight/resource evidence')
