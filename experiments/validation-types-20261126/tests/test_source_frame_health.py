import unittest,tempfile,subprocess
from pathlib import Path
from fractions import Fraction
from unittest.mock import patch
from source_frame_health import decide,timeline,decode_session,inspect_source,SourceCapture

class SourceFrameHealthTests(unittest.TestCase):
 def test_packet_warnings_still_fail_closed(self):
  stdout='#tb 0: 1/1000\n0,0,0,33,424,h\n0,33,33,33,424,h\n'
  with tempfile.TemporaryDirectory()as temp:
   video=Path(temp)/'video';renderer=Path(temp)/'renderer';video.write_bytes(b'video');renderer.write_bytes(b'renderer')
   with patch('source_frame_health.subprocess.run',return_value=subprocess.CompletedProcess([],0,stdout,'unexplained packet warning')):
    with self.assertRaisesRegex(ValueError,'packet inventory'):inspect_source(video,2,renderer)
 def test_renderer_requires_same_release_not_distribution_fallback(self):
  from portable_video import source_renderer
  with patch.dict('os.environ',{'BLINK_SOURCE_FFMPEG':'test-ffmpeg'}):
   for version in ('7.1.5-debian','9.0.1','10.0'):
    with self.subTest(version=version),patch('portable_video.subprocess.run',return_value=subprocess.CompletedProcess([],0,'ffmpeg version '+version+' Copyright','')):
     with self.assertRaisesRegex(ValueError,'must be FFmpeg 9.0'):source_renderer()
   with patch('portable_video.subprocess.run',return_value=subprocess.CompletedProcess([],0,'ffmpeg version 9.0-full_build Copyright','')):
    self.assertEqual(source_renderer(),'test-ffmpeg')
 def test_full_clean_inventory_keeps_every_frame(self):
  p=decide('hash',4,[0,1,2,3],[0,1,2,3],'')
  self.assertEqual((p.usable_frames,p.omitted_tail_frames),(4,()))
 def test_one_corrupt_trailing_picture_is_the_only_omission(self):
  p=decide('hash',4,[0,1,2,3],[0,1,2],'decoder rejected packet')
  self.assertEqual((p.usable_frames,p.omitted_tail_frames),(3,(3,)))
 def test_middle_damage_multiple_missing_and_unexplained_loss_fail(self):
  for decoded,error in (([0,2,3],'corrupt'),([0,1],'corrupt'),([0,1,2],''),([0,1,2,3],'corrupt'),([], 'corrupt')):
   with self.subTest(decoded=decoded,error=error),self.assertRaises(ValueError):decide('hash',4,[0,1,2,3],decoded,error)
 def test_packet_count_and_duplicate_timestamps_cannot_be_forgiven(self):
  for count,packets in ((5,[0,1,2,3]),(4,[0,1,1,3]),(0,[])):
   with self.assertRaises(ValueError):decide('hash',count,packets,packets,'')
 def test_concealed_corrupt_output_is_not_an_acceptable_prefix(self):
  with self.assertRaisesRegex(ValueError,'corrupt source pixels'):
   decide('hash',4,[0,1,2,3],[0,1,2],'corrupt decoded frame; rejected final packet')
 def test_frame_inventory_preserves_exact_rational_times(self):
  tb,points=timeline('#tb 0: 1/1000\n0,0,0,33,424,hash\n0,33,33,33,424,hash\n')
  self.assertEqual(tb,Fraction(1,1000));self.assertEqual(points,[0,Fraction(33,1000)])
  for bad in ('#tb 0: 1/1000\n','0,0,0,33,424,h\n','#tb 0: 1/1000\n0,0,0,33,424,h\n0,0,0,33,424,h\n'):
   with self.assertRaises(ValueError):timeline(bad)
 def test_cache_is_content_bound_and_ends_with_each_attempt(self):
  stdout='#tb 0: 1/1000\n0,0,0,33,424,h\n0,33,33,33,424,h\n'
  response=subprocess.CompletedProcess([],0,stdout,'')
  with tempfile.TemporaryDirectory()as temp:
   video=Path(temp)/'clip.mp4';renderer=Path(temp)/'ffmpeg';video.write_bytes(b'a');renderer.write_bytes(b'renderer')
   with patch('source_frame_health.subprocess.run',return_value=response)as call:
    with decode_session():
     a=inspect_source(video,2,renderer);self.assertIs(inspect_source(video,2,renderer),a);self.assertEqual(call.call_count,2)
     for invocation in call.call_args_list:
      command=invocation.args[0]
      self.assertLess(command.index('-guess_layout_max'),command.index('-i'))
      self.assertEqual(command[command.index('-guess_layout_max')+1],'0')
     video.write_bytes(b'b');b=inspect_source(video,2,renderer);self.assertNotEqual(a.source_sha256,b.source_sha256);self.assertEqual(call.call_count,4)
    with decode_session():inspect_source(video,2,renderer)
    self.assertEqual(call.call_count,6)
 def test_capture_only_changes_validated_frame_count(self):
  class Capture:
   def get(self,key):return key*2
   def isOpened(self):return True
  view=SourceCapture(Capture(),7,166)
  self.assertEqual(view.get(7),166);self.assertEqual(view.get(5),10);self.assertTrue(view.isOpened())
