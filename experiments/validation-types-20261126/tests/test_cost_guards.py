import unittest,types,contextlib
from unittest.mock import patch
import numpy as np,cv2
from cat_path_runtime import collect,structure_summary
from identity_motion_zones import MotionZones
class CostGuards(unittest.TestCase):
 def test_shared_reachability_equals_original_route_for_every_target(self):
  from cat_presence_policy import reachable,route
  rng=np.random.default_rng(916)
  for fps in(5,15,29.97,30):
   for _ in range(12):
    seed=dict(frame=0,box=[100,100,180,180]);nodes=[]
    for frame in range(1,71,3):
     for animal in range(2):
      x=100+frame*(1 if animal==0 else-1)+float(rng.uniform(-25,25));y=100+float(rng.uniform(-40,40));nodes.append(dict(frame=frame,box=[x,y,x+80,y+80]))
    nodes.append(dict(frame=100,box=[700,700,750,750]));found=reachable(seed,nodes,100,fps)
    for target in nodes:self.assertEqual(id(target)in found,bool(route(seed,nodes,target,fps)))
 def test_structural_threshold_statistics_exactly_match_original(self):
  rng=np.random.default_rng(712)
  for constant in(False,True):
   seq=[(at,np.full((63,81),7,dtype=np.uint8)if constant else rng.integers(0,256,(63,81),dtype=np.uint8))for at in(0,8,16,30,46,60)]
   for target in(0,16,45,60):
    anchor=min(seq,key=lambda r:abs(r[0]-target))[1].astype(float);a=anchor-anchor.mean();values=[]
    for at,im in seq:
     v=im.astype(float)-im.mean();values.append(float(np.sum(a*v)/max(1e-9,np.linalg.norm(a)*np.linalg.norm(v))))
    expected=dict(p10=float(np.percentile(values,10)),minimum=min(values),samples=len(seq),span=60)
    self.assertEqual(structure_summary(seq,target),expected)
 def test_inactive_motion_tiles_do_not_invoke_detector(self):
  image=np.zeros((1080,1920,3),np.uint8);calls=[]
  class Reader:
   def __init__(self,*a):self.capture=types.SimpleNamespace(get=lambda p:30 if p==cv2.CAP_PROP_FPS else 241)
   def read(self,at):return image
   def close(self):pass
  detail=types.SimpleNamespace(transform=lambda im:im,detector=lambda x:(calls.append(1)or[dict(labels=[],scores=[],boxes=[])]),version='test')
  for active,expected in((False,0),(True,2)):
   cells=[0]*256;cells[-1]=int(active);base=types.SimpleNamespace(cv2=cv2,_cat_path_detail=detail,torch=types.SimpleNamespace(inference_mode=contextlib.nullcontext),motion_zones=MotionZones(dict(basic_rows=8,basic_columns=8,sub_rows=2,sub_columns=2,cells=cells)))
   calls.clear()
   with patch('portable_video.Reader',Reader):self.assertEqual(collect('fixture',base),[])
   self.assertEqual(len(calls),expected)
if __name__=='__main__':unittest.main()
