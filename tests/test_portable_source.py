import os,unittest,hashlib
from pathlib import Path
from unittest.mock import patch

def fixture_video():
 video=Path(os.environ['BLINK_TEST_PORTABLE_VIDEO']) if os.environ.get('BLINK_TEST_PORTABLE_VIDEO') else Path(__file__).resolve().parents[3]/'path-transfer/archive/35249.mp4'
 if not video.is_file():raise FileNotFoundError('Set BLINK_TEST_PORTABLE_VIDEO to the original 35249.mp4 fixture')
 return video

class PortableReaderTests(unittest.TestCase):
 def test_exact_frame_reuse_backward_read_and_closed_lifetime(self):
  import cv2
  from identity_video_decode import ExactFrameReader
  video=fixture_video()
  with patch.dict(os.environ,BLINK_PORTABLE_SOURCE='1'):
   reader=ExactFrameReader(video,cv2)
   try:
    first=reader.read(0);digest=hashlib.sha256(first.tobytes()).hexdigest()
    self.assertEqual(digest,'81d48d40aaba2103ac33ac6b56c670e5cf0f7caeba971f7ed43502be0beb008a')
    view=reader.read_view(0);self.assertFalse(view.flags.writeable)
    with self.assertRaises(ValueError):view[:]=0
    first[:]=0;self.assertEqual(hashlib.sha256(reader.read(0).tobytes()).hexdigest(),digest)
    reader.read(30);self.assertEqual(hashlib.sha256(reader.read(0).tobytes()).hexdigest(),digest)
   finally:reader.close()
 def test_missing_renderer_fails_closed(self):
  import cv2
  from identity_video_decode import ExactFrameReader
  video=fixture_video()
  with patch.dict(os.environ,BLINK_PORTABLE_SOURCE='1'),patch('portable_video.shutil.which',return_value=None):
   with self.assertRaisesRegex(ValueError,'unavailable'):ExactFrameReader(video,cv2)
 def test_legacy_decoder_remains_default(self):
  import cv2
  from identity_video_decode import ExactFrameReader
  with patch.dict(os.environ,BLINK_PORTABLE_SOURCE='0'):
   reader=ExactFrameReader(fixture_video(),cv2)
   try:self.assertEqual(type(reader).__name__,'ExactFrameReader')
   finally:reader.close()

if __name__=='__main__':unittest.main()


class SharedSourceValidationTests(unittest.TestCase):
 def fixture(self):
  import cv2,numpy as np
  from portable_video import preview
  image=np.arange(48*64*3,dtype=np.uint8).reshape(48,64,3)
  box=[4,5,28,34];ok,jpeg=cv2.imencode('.jpg',preview(cv2,image[5:34,4:28]),[cv2.IMWRITE_JPEG_QUALITY,85]);assert ok
  row=dict(key='animal',subject_type='Cat',crop_seconds=.2,review_crop_box=box,crop_jpeg=jpeg.tobytes(),views=[dict(seconds=.2,box=box,crop_jpeg=jpeg.tobytes()),dict(seconds=.4,box=box,crop_jpeg=jpeg.tobytes())])
  return cv2,image,row
 def test_checks_all_canonical_and_saved_views_at_shared_frames(self):
  from pc_helper_route_transfer import source_crop_validator
  cv2,image,row=self.fixture();check=source_crop_validator([row],10,10,cv2)
  self.assertEqual(set(check.pending),{2,4});check(0,image);check(2,image)
  self.assertEqual(set(check.pending),{4});check(4,image);self.assertFalse(check.pending)
 def test_changed_view_at_shared_frame_fails_and_remains_pending(self):
  from pc_helper_route_transfer import source_crop_validator
  cv2,image,row=self.fixture();row['views'][0]['crop_jpeg']=b'changed'
  check=source_crop_validator([row],10,10,cv2)
  with self.assertRaisesRegex(ValueError,'Source crop differs'):check(2,image)
  self.assertIn(2,check.pending)
 def test_missing_frames_cannot_complete_validation(self):
  from pc_helper_route_transfer import source_crop_validator
  cv2,image,row=self.fixture();check=source_crop_validator([row],10,10,cv2);check(2,image)
  self.assertTrue(check.pending)
 def test_negative_geometry_fails_before_encoding(self):
  from pc_helper_route_transfer import source_crop_validator
  cv2,image,row=self.fixture();row['review_crop_box'][0]=-1;check=source_crop_validator([row],10,10,cv2)
  with self.assertRaisesRegex(ValueError,'outside recording'):check(2,image)
