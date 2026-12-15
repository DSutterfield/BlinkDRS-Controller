"""Private conservative detail backbone1.0.0; no numerical fusion or new weights."""
from collections import OrderedDict
from types import SimpleNamespace
import time
import torch

class Core(torch.nn.Module):
 def __init__(self,original):super().__init__();self.backbone=original
 def forward(self,x):return tuple(self.backbone(x).values())

class FrozenBackbone(torch.nn.Module):
 def __init__(self,original,compiled,keys,fence,stats):
  super().__init__();self.original=original;self.compiled=compiled;self.keys=keys;self.fence=fence;self.stats=stats;self.out_channels=original.out_channels;self.eval()
 def forward(self,x):
  if(self.training or torch.is_grad_enabled()or x.device.type!='cpu'or x.dtype!=torch.float32 or x.ndim!=4 or x.shape[0]!=1 or x.shape[1]!=3 or any(n<32 or n>1024 or n%32 for n in x.shape[2:])or not self.fence.valid()):
   self.stats['fallback']+=1;return self.original(x)
  values=self.compiled(x)
  if len(values)!=len(self.keys):raise RuntimeError('Private detail feature count changed')
  self.stats['compiled']+=1
  return OrderedDict(zip(self.keys,values))

def install(detector):
 from ssd_compiled import ModelFence
 assert torch.__version__.split('+')[0]=='2.8.0'and not detector.training
 original=detector.backbone
 assert all(p.device.type=='cpu'and p.dtype==torch.float32 for p in original.parameters())
 assert all(not m.training for m in original.modules())
 core=Core(original).eval();started=time.monotonic()
 with torch.inference_mode(),torch.random.fork_rng():
  torch.manual_seed(824)
  example=torch.rand(1,3,640,640)
  traced=torch.jit.trace(core,example,check_trace=False)
  compiled=torch.jit.freeze(traced,optimize_numerics=False)
  keys=tuple(original(example))
  shapes=[]
  for height,width in((640,640),(576,1024),(1024,576),(640,1024),(1024,640)):
   for layout in('contiguous','channels_last'):
    value=torch.rand(1,3,height,width)
    if layout=='channels_last':value=value.contiguous(memory_format=torch.channels_last)
    expected=original(value);actual=compiled(value)
    assert tuple(expected)==keys and len(actual)==len(keys)
    assert all(torch.equal(expected[k],v)for k,v in zip(keys,actual)),'Private conservative detail tensor mismatch'
    shapes.append(dict(height=height,width=width,layout=layout,exact=True))
 fence=ModelFence(SimpleNamespace(backbone=original,head=torch.nn.Identity().eval()))
 stats=dict(compiled=0,fallback=0,compile_seconds=time.monotonic()-started,startup_checks=shapes,optimize_numerics=False)
 detector.backbone=FrozenBackbone(original,compiled,keys,fence,stats)
 return stats
