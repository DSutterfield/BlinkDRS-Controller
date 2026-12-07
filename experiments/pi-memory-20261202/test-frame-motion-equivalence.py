"""Actual OpenCV contrast/flow must remain exact after cache eviction."""
import os,sys,tempfile,json
from pathlib import Path
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
p=Path(__file__).resolve().parent;sys.path.insert(0,str(p/'source'))
import cv2,numpy as np
from route_frame_store import ExactFrameMap
from route_motion_points import trace
cv2.setNumThreads(1)
rng=np.random.default_rng(12);base=rng.integers(0,256,(160,240),dtype=np.uint8)
frames={i:np.roll(base,i,axis=1)for i in range(80)}
contrast=cv2.createCLAHE(clipLimit=2.,tileGridSize=(8,8))
motion={i:contrast.apply(frame)for i,frame in frames.items()}
def normal(value):
 if isinstance(value,np.ndarray):return value.tolist()
 if isinstance(value,dict):return {str(k):normal(v)for k,v in value.items()}
 if isinstance(value,(list,tuple)):return [normal(v)for v in value]
 return value
with tempfile.TemporaryDirectory()as folder:
 bank=ExactFrameMap(2*base.nbytes,folder);adjusted=ExactFrameMap(2*base.nbytes,folder)
 try:
  for key,frame in frames.items():bank[key]=frame
  for key,frame in bank.items():adjusted[key]=contrast.apply(frame)
  assert all(np.array_equal(adjusted[i],motion[i])for i in frames)
  expected=normal(trace(motion,20,[80,60,180,180],cv2))
  actual=normal(trace(adjusted,20,[80,60,180,180],cv2))
  assert len(expected)>5 and expected==actual
  assert bank.loads>0 and adjusted.loads>0 and bank.cache_bytes<=2*base.nbytes and adjusted.cache_bytes<=2*base.nbytes
 finally:bank.close();adjusted.close()
out=dict(passed=True,clahe_pixels_exact=True,optical_flow_history_exact=True,frames=80,tracked_frames=len(expected),eviction_exercised=True,cv_threads=1)
(p/'motion-equivalence-regression.json').write_text(json.dumps(out,indent=2));print(json.dumps(out))
