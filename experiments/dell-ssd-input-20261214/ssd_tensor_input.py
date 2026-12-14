"""Exact owned RGB tensor preparation1.0.0,2026-12-14; original PIL fallback."""
from PIL import Image

def prepare(models,view):
 rgb=models.cv2.cvtColor(view,models.cv2.COLOR_BGR2RGB)
 torch=models.torch
 from torchvision.transforms._presets import ObjectDetection
 supported=(torch.__version__.split('+')[0]=='2.8.0'and type(models.detector_transform)is ObjectDetection and getattr(rgb.dtype,'name',None)=='uint8'and rgb.ndim==3 and rgb.shape[2]==3)
 stats=models.__dict__.setdefault('_ssd_tensor_input_stats',dict(direct=0,fallback=0))
 if not supported:
  stats['fallback']+=1;return models.detector_transform(Image.fromarray(rgb))
 # cvtColor allocates this RGB buffer. The transform converts uint8 to a fresh
 # float tensor, preserving PIL-to-tensor CHW shape, HWC strides and arithmetic.
 # Neither source frames nor input views can be mutated by owned normalization.
 image=torch.from_numpy(rgb).permute(2,0,1)
 result=models.detector_transform(image);stats['direct']+=1
 return result
