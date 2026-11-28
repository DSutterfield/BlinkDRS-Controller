from pathlib import Path
import unittest,os,tempfile
from unittest.mock import patch
import cv2,numpy as np
from animal_review_routes import _recover
class Reader:
 def __init__(self,*a):self.capture=self
 def get(self,key):return 2 if key==cv2.CAP_PROP_FRAME_COUNT else 1
 def read(self,i):return np.zeros((40,40,3),np.uint8)
 def close(self):pass
class UncertainSources(unittest.TestCase):
 def test_completed_uncertain_scan_keeps_native_without_fabricating_evidence(self):
  row=dict(key='source',subject_type='Unknown',crop_seconds=0,review_crop_box=[2,2,16,16],crop_jpeg=b'original');seen=[]
  with tempfile.TemporaryDirectory()as tmp,patch.dict(os.environ,BLINK_ANIMAL_REVIEW_ROUTES='1'),patch('identity_video_decode.ExactFrameReader',Reader):
   f=Path(tmp)/'v';f.write_bytes(b'fixture');out,audit=_recover(f,[row],dict(fps=1,count=2,proposals=[]),lambda _:dict(unavailable=True,person_veto=False,animal_supported=False),cv2,frame_observer=lambda i,im:seen.append(i))
  self.assertEqual(out,[row]);self.assertEqual(seen,[0,1]);self.assertTrue(audit['no_motion_routes']);self.assertNotIn('abstained',audit)
 def test_uncertain_evidence_cannot_hide_geometry_change(self):
  with tempfile.TemporaryDirectory()as tmp,patch.dict(os.environ,BLINK_ANIMAL_REVIEW_ROUTES='1'),patch('identity_video_decode.ExactFrameReader',Reader):
   f=Path(tmp)/'v';f.write_bytes(b'fixture');_,audit=_recover(f,[],dict(fps=1,count=3,proposals=[]),lambda _:dict(unavailable=True),cv2)
  self.assertEqual(audit['abstained'],'source geometry changed')
if __name__=='__main__':unittest.main(verbosity=2)
