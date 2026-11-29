import unittest,io,itertools
from types import SimpleNamespace as NS
from unittest.mock import patch
from portable_video import Reader,plan_frames,frame_selector
class FakeProcess:
 def __init__(self,data):self.stdout=io.BytesIO(data)
 def poll(self):return 0
class Synthetic(Reader):
 def __init__(self,checkpoint=None):
  self.health=NS(usable_frames=10);self.capture=NS(get=lambda _:1,release=lambda:None);self.cv2=NS(CAP_PROP_FPS=5);self.width=self.height=1;self.path='unused';self.executable='unused';self.checkpoint=checkpoint;self.process=self.errors=None;self.next_index=0;self.last_frame=None;self._plan=self._plan_set=self._selector=None;self._reading_started=False;self._plan_pos=0;self._last_requested=None;self.starts=0
 def _start(self):
  self.starts+=1;self.process=FakeProcess(b''.join(bytes([i])*3 for i in(self._plan if self._plan is not None else range(10))));self._plan_pos=0;self._last_requested=None;self.next_index=0;self.last_frame=None
class Plans(unittest.TestCase):
 def setUp(self):
  p=patch('portable_video.selection_available',return_value=True);p.start();self.addCleanup(p.stop)
 def test_selected_forward_backward_duplicate_and_immutable(self):
  r=Synthetic();self.assertTrue(r.plan_frames([1,4,7]));self.assertEqual(r.read_view(7).tobytes(),bytes([7])*3);self.assertFalse(r.read_view(7).flags.writeable);self.assertEqual(r.read(1).tobytes(),bytes([1])*3);self.assertEqual(r.starts,2);r.read(1)[:]=0;self.assertEqual(r.read_view(1).tobytes(),bytes([1])*3);r.close()
 def test_dynamic_read_restarts_original_exact_decoder(self):
  r=Synthetic();r.plan_frames([1,4]);self.assertEqual(r.read(4).tobytes(),bytes([4])*3);self.assertEqual(r.read(3).tobytes(),bytes([3])*3);self.assertIsNone(r._plan);self.assertEqual(r.read(7).tobytes(),bytes([7])*3);r.close()
 def test_bounds_bool_and_infinite_schedule(self):
  for indices in([True],[10],[-1],itertools.repeat(1)):
   r=Synthetic()
   with self.assertRaises(ValueError):r.plan_frames(indices)
  r=Synthetic()
  with self.assertRaises(ValueError):r.read(10)
 def test_plan_must_precede_reads(self):
  r=Synthetic();r.read(0)
  with self.assertRaises(ValueError):r.plan_frames([1])
  r.close()
 def test_dense_and_complex_schedules_fall_back(self):
  r=Synthetic();self.assertFalse(r.plan_frames(range(10)));self.assertIsNone(r._plan);self.assertIsNone(frame_selector(range(0,300,2)));self.assertEqual(frame_selector(range(450)),r'between(n\,0\,449)');self.assertLess(len(frame_selector(range(0,254,2))),8192)
 def test_replanning_before_reads_does_not_retain_old_plan(self):
  r=Synthetic();r.plan_frames([1]);self.assertFalse(r.plan_frames(range(10)));self.assertIsNone(r._plan)
 def test_short_decode_closes_process(self):
  r=Synthetic();r.plan_frames([1]);r._start();p=r.process;p.stdout=io.BytesIO(b'')
  with self.assertRaisesRegex(ValueError,'Planned source frame'):r.read(1)
  self.assertIsNone(r.process);self.assertTrue(p.stdout.closed)
 def test_launch_failure_closes_error_file(self):
  r=Synthetic();r.plan_frames([1]);r._start=Reader._start.__get__(r)
  with patch('portable_video.subprocess.Popen',side_effect=OSError('test launch')):
   with self.assertRaises(OSError):r.read(1)
  self.assertIsNone(r.errors);self.assertIsNone(r.process)
 def test_cancellation_caller_finally_closes_process(self):
  r=Synthetic(checkpoint=lambda:(_ for _ in()).throw(RuntimeError('cancel')));r.plan_frames([1])
  with self.assertRaisesRegex(RuntimeError,'cancel'):
   try:r.read(1)
   finally:r.close()
  self.assertIsNone(r.process)
 def test_missing_selection_filter_retains_exact_linear(self):
  with patch('portable_video.selection_available',return_value=False):
   r=Synthetic();self.assertFalse(r.plan_frames([1,4]));self.assertEqual(r.read(4).tobytes(),bytes([4])*3);self.assertIsNone(r._plan);r.close()
 def test_legacy_reader_needs_no_new_interface(self):self.assertFalse(plan_frames(NS(),[1,2]))
if __name__=='__main__':unittest.main()
