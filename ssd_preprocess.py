"""Exact normalization in buffers owned solely by one helper SSD batch."""
import os
from contextlib import contextmanager

@contextmanager
def owned_inputs(detector,images):
    if getattr(detector,'_ssd_owned_normalize',False)is not True:
        yield;return
    # Aliases can otherwise be normalized twice. General callers keep the
    # original nonmutating behavior; only newly allocated helper tensors enter.
    pointers=[x.untyped_storage().data_ptr()for x in images]
    missing=object();previous=detector.__dict__.get('_ssd_owned_inputs',missing)
    detector._ssd_owned_inputs=tuple(images)if len(set(pointers))==len(pointers)else()
    try:yield
    finally:
        if previous is missing:detector.__dict__.pop('_ssd_owned_inputs',None)
        else:detector._ssd_owned_inputs=previous

def install(detector,torch,environ=None):
    env=os.environ if environ is None else environ;flag=env.get('BLINK_SSD_OWNED_PREPROCESS','0')
    if flag not in('0','1'):raise ValueError('BLINK_SSD_OWNED_PREPROCESS must be 0 or 1')
    if flag=='0':return False
    from torchvision.models.detection.ssd import SSD
    if torch.__version__.split('+')[0]!='2.8.0'or type(detector)is not SSD or detector.training:return False
    transform=detector.transform;original=transform.normalize
    stats=detector._ssd_preprocess_stats=dict(owned=0,original=0)
    def normalize(image):
        if (not detector.training and not torch.is_grad_enabled()and image.device.type=='cpu'and image.dtype==torch.float32
            and any(image is value for value in detector.__dict__.get('_ssd_owned_inputs',()))):
            stats['owned']+=1
            # The pinned SSD uses exactly 0.5 for all three means/stds.
            # Scalar kernels preserve subtract-then-divide FP32 values while
            # avoiding a strided channel broadcast on HWC-backed view tensors.
            if (image.ndim==3 and image.shape[0]==3 and
                    tuple(transform.image_mean)==(.5,.5,.5) and
                    tuple(transform.image_std)==(.5,.5,.5)):
                stats['scalar']=stats.get('scalar',0)+1
                return image.sub_(.5).div_(.5)
            mean=torch.as_tensor(transform.image_mean,dtype=image.dtype,device=image.device)
            std=torch.as_tensor(transform.image_std,dtype=image.dtype,device=image.device)
            return image.sub_(mean[:,None,None]).div_(std[:,None,None])
        stats['original']+=1;return original(image)
    transform.normalize=normalize;detector._ssd_owned_normalize=True
    return True
