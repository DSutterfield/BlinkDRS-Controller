"""Process-local OpenMP wait-policy probe; never changes production settings."""
from pathlib import Path
import os,sys,json,subprocess,time,hashlib,ctypes
BASE=(Path(os.environ['LOCALAPPDATA'])/'BlinkDRS/DellBenchmark/runtime')if os.environ.get('COMPUTERNAME','').upper()=='DRS01_SVR'else Path(r'C:/Users/DanSu/AppData/Local/BlinkDRS/PCHelper/versions/1.0.0')
def child(mode):
 os.environ.update(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
 if mode=='passive':os.environ.update(OMP_WAIT_POLICY='PASSIVE',KMP_BLOCKTIME='0')
 sys.path.insert(0,str(BASE/'lib'))
 import torch
 torch.set_num_threads(2);torch.set_num_interop_threads(1)
 lib=ctypes.CDLL(str(BASE/'lib/torch/lib/libiomp5md.dll'));lib.kmp_get_blocktime.argtypes=[];lib.kmp_get_blocktime.restype=ctypes.c_int
 blocktime=lib.kmp_get_blocktime()
 assert torch.get_num_threads()==2
 if mode=='passive':assert blocktime==0
 torch.manual_seed(724);image=torch.rand(2,3,96,96);weight=torch.rand(8,3,3,3);matrix=torch.rand(256,384);other=torch.rand(384,192)
 with torch.inference_mode():
  def work():return torch.nn.functional.conv2d(image,weight),torch.softmax(matrix@other,dim=-1)
  for _ in range(3):work()
  wall=time.perf_counter();cpu=time.process_time()
  for _ in range(30):outputs=work();time.sleep(.02)
  elapsed=time.perf_counter()-wall;used=time.process_time()-cpu
  digest=hashlib.sha256(b''.join(value.numpy().tobytes()for value in outputs)).hexdigest()
 print(json.dumps(dict(mode=mode,torch_threads=torch.get_num_threads(),blocktime_ms=blocktime,wall_seconds=elapsed,cpu_seconds=used,outputs_sha256=digest,wait_policy=os.environ.get('OMP_WAIT_POLICY'),blocktime_environment=os.environ.get('KMP_BLOCKTIME'))))
def run():
 rows=[]
 for mode in('baseline','passive','baseline'):
  result=subprocess.run([sys.executable,'-B',str(Path(__file__).resolve()),'--child',mode],capture_output=True,text=True,timeout=60,creationflags=0x08004000)
  assert result.returncode==0,result.stderr;rows.append(json.loads(result.stdout))
 assert len({row['outputs_sha256']for row in rows})==1,'Wait policy changed native probe tensor outputs'
 out=dict(passed=True,rows=rows,output_tensors_exact=True,production_changed=False)
 (Path(__file__).resolve().parent/'native-wait-gate.json').write_text(json.dumps(out,indent=2));return out
if __name__=='__main__':
 if sys.argv[1:2]==['--child']:child(sys.argv[2])
 else:print(json.dumps(run()))
