import unittest,tempfile,subprocess
from pathlib import Path
from unittest.mock import patch
from source_frame_health import inspect_source
class PrefixProofTests(unittest.TestCase):
 def inventory(self,values):
  return '#tb 0: 1/1000\n'+''.join(f'0,{i},{i},1,10,h{i}\n'for i in values)
 def run_case(self,packet_change=False,prefix_error=False,missing=False):
  original=self.inventory(range(4));prefix=self.inventory(range(3));changed=prefix.replace('h1','tampered')if packet_change else prefix
  outputs=[(original,''),(original,'corrupt decoded frame'),('',''),(changed,''),(self.inventory(range(2))if missing else prefix,'interior decoder error'if prefix_error else '')]
  responses=[subprocess.CompletedProcess([],0,o,e)for o,e in outputs]
  with tempfile.TemporaryDirectory()as temp:
   video=Path(temp)/'original.mp4';renderer=Path(temp)/'ffmpeg';video.write_bytes(b'original');renderer.write_bytes(b'renderer')
   with patch('source_frame_health.subprocess.run',side_effect=responses)as call:
    if packet_change or prefix_error or missing:
     with self.assertRaises(ValueError):inspect_source(video,4,renderer)
    else:
     health=inspect_source(video,4,renderer);self.assertEqual((health.usable_frames,health.omitted_tail_frames),(3,(3,)))
     remux=call.call_args_list[2].args[0];self.assertIn('copy',remux);self.assertNotIn('libx264',remux)
    self.assertEqual(video.read_bytes(),b'original')
 def test_emitted_bad_tail_requires_complete_clean_packet_identical_prefix(self):self.run_case()
 def test_container_copy_cannot_change_retained_packet(self):self.run_case(packet_change=True)
 def test_interior_corruption_remains_rejected(self):self.run_case(prefix_error=True)
 def test_missing_retained_picture_remains_rejected(self):self.run_case(missing=True)
