"""Private native detail-backbone feasibility probe; no live claims or settings."""
from pathlib import Path
import os,sys,time,json,hashlib,warnings
BASE=Path(r'C:/Users/DanSu/AppData/Local/BlinkDRS/PCHelper/versions/1.0.0')
sys.path[:0]=[str(BASE/'lib')]
os.environ.update(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
import torch
from torchvision.models.detection import fasterrcnn_mobilenet_v3_large_fpn
torch.set_num_threads(1);torch.set_num_interop_threads(1)
assert torch.__version__.split('+')[0]=='2.8.0'
model_path=BASE/'models/fasterrcnn_mobilenet_v3_large_fpn-fb6a3cc7.pth'
assert hashlib.sha256(model_path.read_bytes()).hexdigest()=='fb6a3cc702b1df54c18a44b26708cd083614211062d0c36d2ca7bf9270df3533'
model=fasterrcnn_mobilenet_v3_large_fpn(weights=None,weights_backbone=None,min_size=640,max_size=1024).eval()
model.load_state_dict(torch.load(model_path,map_location='cpu',weights_only=True));model.to(memory_format=torch.channels_last)
class Core(torch.nn.Module):
 def __init__(self,backbone):super().__init__();self.backbone=backbone
 def forward(self,x):return tuple(self.backbone(x).values())
core=Core(model.backbone).eval();results=[]
torch.manual_seed(21)
with torch.inference_mode():
 example=torch.rand(1,3,640,640).contiguous(memory_format=torch.channels_last)
 with warnings.catch_warnings(record=True)as seen:
  traced=torch.jit.trace(core,example,check_trace=False)
  conservative=torch.jit.freeze(traced,optimize_numerics=False)
  frozen=torch.jit.freeze(traced)
  optimized=torch.jit.optimize_for_inference(torch.jit.freeze(traced))
 for height,width in((640,640),(640,1024),(1024,640)):
  value=torch.rand(1,3,height,width).contiguous(memory_format=torch.channels_last);expected=core(value)
  for name,fn in(('eager',core),('conservative',conservative),('frozen',frozen),('optimized',optimized)):
   actual=tuple(t.to_dense()if t.is_mkldnn else t for t in fn(value))
   exact=all(torch.equal(a,b)for a,b in zip(expected,actual))and len(expected)==len(actual)
   delta=max(float((a-b).abs().max())for a,b in zip(expected,actual))
   elapsed=[]
   for repeat in range(3):
    started=time.perf_counter();fn(value);elapsed.append(time.perf_counter()-started)
   row=dict(shape=[height,width],candidate=name,exact=exact,max_abs_difference=delta,seconds=elapsed)
   results.append(row);print(json.dumps(row),flush=True)
 output=dict(torch=torch.__version__,threads=torch.get_num_threads(),results=results,warnings=[str(w.message)for w in seen])
 (Path(__file__).resolve().parent/'probe-results.json').write_text(json.dumps(output,indent=2))
