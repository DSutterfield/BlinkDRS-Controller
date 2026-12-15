"""Native passive-probe checks; no models or production changes."""
from pathlib import Path
import os,sys,json
BASE=(Path(os.environ['LOCALAPPDATA'])/'BlinkDRS/DellBenchmark/runtime')if os.environ.get('COMPUTERNAME','').upper()=='DRS01_SVR'else Path(r'C:/Users/DanSu/AppData/Local/BlinkDRS/PCHelper/versions/1.0.0')
sys.path.insert(0,str(BASE/'lib'))
import torch
from ssd_work_probe import Probe,tensor_key
a=torch.arange(12,dtype=torch.float32).reshape(3,2,2)
assert tensor_key(a)[0]==tensor_key(a.clone())[0]
assert tensor_key(a)[0]!=tensor_key(a.to(torch.float64))[0]
assert tensor_key(a)[0]!=tensor_key(a.reshape(3,1,4))[0]
assert tensor_key(a)[0]!=tensor_key(a.transpose(1,2))[0]
calls=[];p=Probe();returned=[]
for i in range(3):
 images=[torch.ones(3,2,2)]
 def compute():
  calls.append(i);images[0].zero_()
  value=[dict(boxes=torch.zeros(1,4),labels=torch.ones(1,dtype=torch.int64),scores=torch.ones(1))]
  returned.append(value);return value
 result=p.run(images,compute,'test')
 assert result is returned[-1]and not images[0].any()
assert len(calls)==3 and p.calls==3 and p.image_repeats==2 and p.batch_repeats==2 and p.batch_conflicts==0
assert p.caches[8]['hits']==2 and not p.summary()['reuse_enabled']
print(json.dumps(dict(passed=True,actual_calls=len(calls),summary=p.summary())))
