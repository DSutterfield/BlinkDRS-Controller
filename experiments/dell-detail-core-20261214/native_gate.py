from pathlib import Path
import sys,os,json
BASE=(Path(os.environ['LOCALAPPDATA'])/'BlinkDRS/DellBenchmark/runtime')if os.environ.get('COMPUTERNAME','').upper()=='DRS01_SVR'else Path(r'C:/Users/DanSu/AppData/Local/BlinkDRS/PCHelper/versions/1.0.0')
sys.path[:0]=[str(BASE/'lib'),str(BASE/'source')]
os.environ.update(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
import torch
from torchvision.models.detection import fasterrcnn_mobilenet_v3_large_fpn
from detail_backbone import install
torch.set_num_threads(1);torch.set_num_interop_threads(1)
model=fasterrcnn_mobilenet_v3_large_fpn(weights=None,weights_backbone=None,min_size=640,max_size=1024).eval()
model.load_state_dict(torch.load(BASE/'models/fasterrcnn_mobilenet_v3_large_fpn-fb6a3cc7.pth',map_location='cpu',weights_only=True));model.to(memory_format=torch.channels_last)
stats=install(model)
with torch.inference_mode():
 x=torch.rand(1,3,576,1024);expected=model.backbone.original(x);actual=model.backbone(x)
 assert tuple(expected)==tuple(actual)and all(torch.equal(expected[k],actual[k])for k in expected)
 assert stats['compiled']==1 and stats['fallback']==0
 # Training/gradient and mutated parameter paths must use the original backbone.
model.backbone(torch.zeros(1,3,32,32));assert stats['fallback']==1
with torch.inference_mode():
 p=next(model.backbone.original.parameters());p.add_(0)
 expected=model.backbone.original(x);actual=model.backbone(x)
 assert stats['fallback']==2 and all(torch.equal(expected[k],actual[k])for k in expected)
(Path(__file__).resolve().parent/'native-gate.json').write_text(json.dumps(dict(passed=True,stats=stats),indent=2))
print(json.dumps(dict(passed=True,stats=stats)),flush=True)
