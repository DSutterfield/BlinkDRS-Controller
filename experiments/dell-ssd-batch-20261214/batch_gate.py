"""Raw neural-output gate1.0.0,2026-12-14; no model/thread/production change."""
def verify(original_path,candidate_path):
 import importlib.util,torch
 from torchvision.models.detection import ssdlite320_mobilenet_v3_large
 torch.set_num_threads(1);torch.set_num_interop_threads(1);torch.manual_seed(71)
 def module(name,path):
  spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
 a=ssdlite320_mobilenet_v3_large(weights=None,weights_backbone=None).eval();b=ssdlite320_mobilenet_v3_large(weights=None,weights_backbone=None).eval();b.load_state_dict(a.state_dict());module('batch_gate_original',original_path).optimize(a,torch,dict(BLINK_SSD_COMPILED='1'));module('batch_gate_candidate',candidate_path).optimize(b,torch,dict(BLINK_SSD_COMPILED='1',BLINK_SSD_BATCH_FOUR='1'))
 def core(m):return dict(zip(m.forward.__code__.co_freevars,[c.cell_contents for c in m.forward.__closure__]))['compiled']
 ca,cb=core(a),core(b);cases=[]
 with torch.inference_mode():
  for seed in range(3):
   torch.manual_seed(seed);x=torch.rand(4,3,320,320)*2-1;left,right=ca(x[:2]),ca(x[2:]);actual=cb(x)
   for i in(0,1):
    dense=lambda t:t.to_dense()if t.is_mkldnn else t
    expected=torch.cat([dense(left[i]),dense(right[i])]);observed=dense(actual[i]);cases.append(dict(seed=seed,head=i,exact=torch.equal(expected,observed),maximum_error=float((expected-observed).abs().max())))
 return dict(passed=all(r['exact']for r in cases),cases=cases,threads=1,weights_or_precision_changed=False)
