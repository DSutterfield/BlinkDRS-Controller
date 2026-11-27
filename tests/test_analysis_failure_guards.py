import unittest,os
from unittest.mock import patch
import cv2,numpy as np
from pc_helper_route_transfer import source_crop_validator
from portable_video import preview

class CropFormats(unittest.TestCase):
 def setUp(self):
  self.env=patch.dict(os.environ,BLINK_PORTABLE_SOURCE='1');self.env.start()
  self.image=np.random.default_rng(15).integers(0,256,(320,400,3),dtype=np.uint8)
 def tearDown(self):self.env.stop()
 def row(self,raw):
  box=[10,20,350,310];im=self.image[20:310,10:350];im=im if raw else preview(cv2,im)
  jpeg=cv2.imencode('.jpg',im,[cv2.IMWRITE_JPEG_QUALITY,85])[1].tobytes()
  return dict(key='motion-animal:0:[10, 20, 350, 310]'if raw else'native',subject_type='Dog',crop_seconds=0,review_crop_box=box,crop_jpeg=jpeg,detector_model='motion-animal-location-v1'if raw else'ssdlite-coco:test',views=[])
 def test_exact_generated_and_native_formats(self):
  for raw in (True,False):
   v=source_crop_validator([self.row(raw)],1,2,cv2);v(0,self.image);self.assertFalse(v.pending)
 def test_wrong_format_is_rejected(self):
  row=self.row(True);row['crop_jpeg']=self.row(False)['crop_jpeg']
  with self.assertRaisesRegex(ValueError,'differs'):source_crop_validator([row],1,2,cv2)(0,self.image)
 def test_changed_pixels_rejected(self):
  for raw in(True,False):
   changed=self.image.copy();changed[20:310,10:350]=0
   with self.assertRaisesRegex(ValueError,'differs'):source_crop_validator([self.row(raw)],1,2,cv2)(0,changed)
 def test_shifted_geometry_rejected(self):
  row=self.row(True);row['review_crop_box']=[11,20,351,310]
  with self.assertRaisesRegex(ValueError,'differs'):source_crop_validator([row],1,2,cv2)(0,self.image)
 def test_raw_format_not_selected_by_key_alone(self):
  row=self.row(True);row['detector_model']='ssdlite-coco:test'
  with self.assertRaisesRegex(ValueError,'differs'):source_crop_validator([row],1,2,cv2)(0,self.image)

class EmptyRoute(unittest.TestCase):
 def test_duplicate_sources_still_abstain(self):
  from animal_review_routes import _recover
  rows=[dict(key='same'),dict(key='same')]
  with patch.dict(os.environ,BLINK_ANIMAL_REVIEW_ROUTES='1'):
   result,audit=_recover('unused',rows,dict(proposals=[]),lambda b:None,cv2)
  self.assertIs(result,rows);self.assertIn('abstained',audit);self.assertNotIn('no_motion_routes',audit)
 def test_completed_empty_scan_is_not_incomplete_proof(self):
  import tempfile
  from pathlib import Path
  from animal_review_routes import _recover
  class Reader:
   def __init__(self,*a):self.capture=self
   def get(self,key):return 2 if key==cv2.CAP_PROP_FRAME_COUNT else 1
   def read(self,i):return np.zeros((40,40,3),np.uint8)
   def close(self):pass
  seen=[]
  with tempfile.TemporaryDirectory()as temp,patch.dict(os.environ,BLINK_ANIMAL_REVIEW_ROUTES='1'),patch('identity_video_decode.ExactFrameReader',Reader):
   path=Path(temp)/'v.mp4';path.write_bytes(b'fixture')
   rows,audit=_recover(path,[],dict(fps=1,count=2,proposals=[]),lambda b:None,cv2,frame_observer=lambda i,im:seen.append(i))
  self.assertEqual(rows,[]);self.assertTrue(audit['no_motion_routes']);self.assertNotIn('abstained',audit);self.assertEqual(seen,[0,1])
