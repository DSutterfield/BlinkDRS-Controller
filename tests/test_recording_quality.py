import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_recording import media_timing,recording_warning
class QualityTests(unittest.TestCase):
 def test_media_gaps_are_distinct_from_delivery_gaps(self):
  d=dict(streams=[dict(index=0,codec_type='video'),dict(index=1,codec_type='audio')],packets=[dict(stream_index=0,pts_time=str(x))for x in(0,.033,.066,9.0)]+[dict(stream_index=1,pts_time='50')]);m=media_timing(d);self.assertEqual(m['gap_count'],1);self.assertAlmostEqual(m['max_gap_seconds'],8.934);self.assertEqual(m['video_packets'],4)
 def test_normal_clip_is_not_reported_as_interrupted(self):
  self.assertEqual(recording_warning('manual',dict(gap_count=0),dict(gap_count=0),.4),'')
 def test_timeout_is_reported_even_with_valid_media(self):
  self.assertIn('delivery stopped',recording_warning('delivery_timeout',dict(gap_count=0),dict(gap_count=0),0))
 def test_shortfall_does_not_invent_a_timestamp_gap(self):
  text=recording_warning('manual',dict(gap_count=0),dict(gap_count=0),2.193);self.assertIn('2.2s shorter',text);self.assertNotIn('timestamp gap',text)
if __name__=='__main__':unittest.main(verbosity=2)
