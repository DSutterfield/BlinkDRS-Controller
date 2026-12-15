from pathlib import Path
import subprocess,sys,json,ast
P=Path(__file__).resolve().parent
for candidate in(False,True):
 code='import sys,json;sys.path.insert(0,'+repr(str(P))+');from power_policy import apply,query;p=apply('+repr(candidate)+');assert query()==p["after"];print(json.dumps(p))'
 run=subprocess.run([sys.executable,'-B','-c',code],capture_output=True,text=True,creationflags=0x08004000,timeout=30)
 assert run.returncode==0,run.stderr
 value=json.loads(run.stdout);assert value['after']['priority_class']==16384
 print(json.dumps(value))
for f in P.glob('*.py'):ast.parse(f.read_text())
print('Both policy arms and Python syntax passed; only disposable test children changed policy.')
