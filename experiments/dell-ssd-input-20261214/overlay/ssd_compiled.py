"""Private SSD feature-geometry experiment1.0.0,2026-12-14; baseline default."""
"""Opt-in, in-memory FP32 compilation of SSD's fixed-size neural core."""
import os,time

def signature(detector):
    blocks=(detector.backbone,detector.head)
    return (tuple(id(m)for m in blocks),
            tuple((p.data_ptr(),p._version,p.dtype,p.device)for block in blocks for p in (*block.parameters(),*block.buffers())),
            tuple(m.training for block in blocks for m in block.modules()))

class ModelFence:
    """Retain the same state checks without repeating recursive enumeration."""
    def __init__(self,detector):
        self.detector=detector;self.roots=(detector.backbone,detector.head)
        seen=set();self.records=[];self.tensors=[]
        for block in self.roots:
            for module in block.modules():
                if id(module)in seen:continue
                seen.add(id(module))
                registries=tuple((name,tuple(getattr(module,name).items()),tuple(getattr(module,name)))for name in('_modules','_parameters','_buffers'))
                self.records.append((module,module.training,registries))
                self.tensors.extend(value for name,items,keys in registries if name!='_modules'for key,value in items if value is not None)
        self.state=self.tensor_state()
    def tensor_state(self):
        return tuple((p.data_ptr(),p._version,p.dtype,p.device)for p in self.tensors)
    def valid(self):
        if self.detector.backbone is not self.roots[0]or self.detector.head is not self.roots[1]:return False
        for module,training,registries in self.records:
            if module.training!=training:return False
            for name,items,keys in registries:
                current=getattr(module,name)
                if tuple(current)!=keys or any(current[key]is not value for key,value in items):return False
        return self.tensor_state()==self.state

def optimize(detector,torch,environ=None):
    env=os.environ if environ is None else environ;flag=env.get('BLINK_SSD_COMPILED','0')
    if flag not in('0','1'):raise ValueError('BLINK_SSD_COMPILED must be 0 or 1')
    if flag=='0':return 'original',0.
    from torchvision.models.detection.ssd import SSD
    if (torch.__version__.split('+')[0]!='2.8.0'or type(detector)is not SSD or detector.training
        or any(p.device.type!='cpu'or p.dtype!=torch.float32 for p in detector.parameters())
        or any(b.device.type!='cpu'or(b.is_floating_point()and b.dtype!=torch.float32)for b in detector.buffers())):
        return 'original-unsupported',0.
    compact=env.get('BLINK_SSD_COMPACT_FEATURES','0')
    if compact not in('0','1'):raise ValueError('Compact feature experiment must be0or1')
    class Core(torch.nn.Module):
        def __init__(self):
            super().__init__();self.backbone=detector.backbone;self.head=detector.head
        def forward(self,x):
            features=list(self.backbone(x).values());heads=self.head(features)
            if compact=='1':
                geometry=[torch.empty((0,0,f.shape[-2],f.shape[-1]),dtype=x.dtype,device=x.device)for f in features]
                return(heads['bbox_regression'],heads['cls_logits'],*geometry)
            return(heads['bbox_regression'],heads['cls_logits'],*features)
    started=time.monotonic();core=Core().eval()
    with torch.inference_mode():
        example=torch.zeros(2,3,320,320)
        compiled=torch.jit.optimize_for_inference(torch.jit.freeze(torch.jit.trace(core,example,check_trace=False)))
        for size in(1,2):
            expected=core(example[:size]);actual=compiled(example[:size])
            if len(expected)!=len(actual)or not all(a.shape==b.shape and torch.allclose(a,b.to_dense()if b.is_mkldnn else b,rtol=1e-3,atol=1e-3)for a,b in zip(expected,actual)):
                raise RuntimeError('SSD compiled-core startup validation failed')
    fence=ModelFence(detector);original=detector.forward
    stats=detector._compiled_ssd_stats=dict(compiled=0,fallback=0)
    def forward(images,targets=None):
        if (detector.training or targets is not None or torch.is_grad_enabled()or len(images)not in(1,2)
            or not fence.valid()
            or any(x.device.type!='cpu'or x.dtype!=torch.float32 or x.ndim!=3 or x.shape[0]!=3 for x in images)):
            stats['fallback']+=1;return original(images,targets)
        original_sizes=[tuple(x.shape[-2:])for x in images]
        transformed,_=detector.transform(images,None)
        if tuple(transformed.tensors.shape)!=(len(images),3,320,320):
            # Continue the original eager path from the already transformed
            # tensors; never normalize owned input a second time.
            stats['fallback']+=1
            features=detector.backbone(transformed.tensors)
            features=list(features.values())if isinstance(features,dict)else[features]
            heads=detector.head(features)
        else:
            stats['compiled']+=1
            output=tuple(x.to_dense()if x.is_mkldnn else x for x in compiled(transformed.tensors))
            heads=dict(bbox_regression=output[0],cls_logits=output[1]);features=list(output[2:])
        anchors=detector.anchor_generator(transformed,features)
        detections=detector.postprocess_detections(heads,anchors,transformed.image_sizes)
        return detector.transform.postprocess(detections,transformed.image_sizes,original_sizes)
    detector.forward=forward
    return 'compiled-fp32-v1',time.monotonic()-started
