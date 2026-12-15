from pathlib import Path
import os,sys,json,subprocess
BASE=(Path(os.environ['LOCALAPPDATA'])/'BlinkDRS/DellBenchmark/runtime')if os.environ.get('COMPUTERNAME','').upper()=='DRS01_SVR'else Path(r'C:/Users/DanSu/AppData/Local/BlinkDRS/PCHelper/versions/1.0.0')
if __name__=='__main__':
 sys.path[:0]=[str(BASE/'lib'),str(BASE/'source')]
 import torch,cv2
 from identity_models import configure_cpu_threads
 requested=int(sys.argv[1]);configure_cpu_threads(torch,cv2,dict(BLINK_AI_THREADS=str(requested),BLINK_AI_CV_THREADS='1'))
 assert torch.get_num_threads()==requested and torch.get_num_interop_threads()==1 and cv2.getNumThreads()==1
 print(json.dumps(dict(passed=True,torch_threads=torch.get_num_threads(),interop_threads=torch.get_num_interop_threads(),opencv_threads=cv2.getNumThreads())))
else:
 results=[]
 for value in(1,2):
  run=subprocess.run([sys.executable,'-B',str(Path(__file__).resolve()),str(value)],capture_output=True,text=True,timeout=60,creationflags=0x08004000)
  assert run.returncode==0,run.stderr;results.append(json.loads(run.stdout))
 (Path(__file__).resolve().parent/'native-thread-gate.json').write_text(json.dumps(dict(passed=True,results=results)))
