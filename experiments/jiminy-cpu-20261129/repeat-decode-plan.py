from pathlib import Path
import subprocess,sys,json
P=Path(__file__).resolve().parent;sys.path.insert(0,str(P/'candidate'));from pc_helper_background import WindowsJobs
j=WindowsJobs()
try:
 for name,tag,cid in [('decode-plan-prototype.py','planned2',40019),('decode-plan-prototype.py','planned-bella',39291),('decode-plan-prototype.py','planned-cats',39336),('decode-bench.py','b2',40019)]:
  p=subprocess.Popen([sys.executable,'-B',str(P/name),'candidate'if name.startswith('decode-plan')else'baseline',tag,str(cid)],creationflags=0x08000000);j.add(p.pid);assert p.wait(timeout=300)==0
finally:j.close()
