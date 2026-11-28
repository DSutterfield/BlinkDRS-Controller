import unittest
from types import SimpleNamespace
from unittest.mock import patch
from animal_route_runtime import collect_native_bridge
class BridgeFrontiers(unittest.TestCase):
 def rows(self):return [dict(key=str(i),subject_type='Cat',crop_jpeg=str(i).encode(),crop_seconds=float(i),first_seen_seconds=float(i),last_seen_seconds=float(i),review_crop_box=[1,1,20,20])for i in range(19)]
 def run_bridge(self,groups):
  rows=self.rows();models=SimpleNamespace(detect=lambda *a:[],cv2=SimpleNamespace());reader=SimpleNamespace(close=lambda:None)
  with patch('animal_vector_links.groups',return_value=(groups,{})),patch('animal_vector_links.separated_sources',return_value=False),patch('identity_video_decode.ExactFrameReader',return_value=reader):
   out=collect_native_bridge('unused',rows,models,lambda _:dict(person_veto=False),dict(fps=30,proposals=[]))
  self.assertEqual(len(rows),19);return out
 def test_many_crops_on_one_established_path_do_not_exhaust_endpoints(self):
  out=self.run_bridge([dict(keys=[str(i)for i in range(19)])]);self.assertNotIn('abstained',out);self.assertEqual(out['inference_calls'],0)
 def test_independent_unresolved_sources_still_hit_endpoint_limit(self):
  out=self.run_bridge([]);self.assertEqual(out['abstained'],'too many crop endpoints')
if __name__=='__main__':unittest.main(verbosity=2)
