import os,unittest
from unittest.mock import patch
from types import SimpleNamespace
import numpy as np
import pet_feature_cache as cache
from pc_helper_background import route_environment
from pc_helper_route_transfer import CONTRACT

class CacheBudgetTests(unittest.TestCase):
 def owner(self):return SimpleNamespace(pet_version='fixed',pet_model=object(),processor=object())
 def test_default_preserves_original_limits(self):
  with patch.dict(os.environ,{},clear=True):self.assertEqual(cache.limits(),(64,8*1024**2))
 def test_larger_cache_avoids_identical_repeat_under_entry_pressure(self):
  counts=[]
  for budget in ('8','64'):
   owner=self.owner();calls=[]
   def compute():calls.append(1);return [1,2,3]
   with patch.dict(os.environ,BLINK_PET_FEATURE_CACHE_MB=budget):
    for i in range(80):cache.pet_vector(owner,np.full((48,48,3),i,np.uint8),compute)
    result=cache.pet_vector(owner,np.zeros((48,48,3),np.uint8),compute);self.assertEqual(result,[1,2,3])
    self.assertLessEqual(sum(len(v[0])for v in owner._exact_pet_vectors.values()),int(budget)*1024**2)
   counts.append(len(calls))
  self.assertEqual(counts,[81,80])
 def test_changed_bytes_model_and_defensive_copy_still_apply(self):
  owner=self.owner();calls=[]
  def compute():calls.append(1);return [len(calls)]
  with patch.dict(os.environ,BLINK_PET_FEATURE_CACHE_MB='64'):
   crop=np.zeros((48,48,3),np.uint8);a=cache.pet_vector(owner,crop,compute);a[0]=999
   self.assertEqual(cache.pet_vector(owner,crop.copy(),compute),[1])
   crop[0,0,0]=1;self.assertEqual(cache.pet_vector(owner,crop,compute),[2])
   owner.pet_model=object();self.assertEqual(cache.pet_vector(owner,crop,compute),[3])
 def test_oversized_crop_does_not_fill_cache(self):
  owner=self.owner()
  with patch.dict(os.environ,BLINK_PET_FEATURE_CACHE_MB='64'):cache.pet_vector(owner,np.zeros((1800,1800,3),np.uint8),lambda:[1])
  self.assertFalse(owner._exact_pet_vectors)
 def test_environment_bounds_strict(self):
  for bad in ('7','65','64.0','-1',' 64','６４','nan'):
   with patch.dict(os.environ,BLINK_PET_FEATURE_CACHE_MB=bad),self.assertRaises(ValueError):cache.limits()
 def test_config_bounds_strict_and_default_off(self):
  cfg=dict(route_review_pilot=True,contract=CONTRACT)
  self.assertEqual(route_environment(cfg)['BLINK_PET_FEATURE_CACHE_MB'],'8')
  self.assertEqual(route_environment(dict(cfg,pet_feature_cache_mb=64))['BLINK_PET_FEATURE_CACHE_MB'],'64')
  for bad in (True,7,65,'64',64.0):
   with self.assertRaises(ValueError):route_environment(dict(cfg,pet_feature_cache_mb=bad))
