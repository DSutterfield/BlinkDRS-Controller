import unittest,sys,json,copy
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from route_weak_singletons import screen

class WeakSingletons(unittest.TestCase):
 def scene(self):
  row=dict(key='photo',subject_type='Cat',confidence=.47,crop_seconds=0.,first_seen_seconds=0.,last_seen_seconds=0.,review_crop_box=[100,100,130,133],detector_model='ssd',views=[])
  data=dict(fps=30,proposals=[dict(frame=0,box=row['review_crop_box'],confidence=.47,subject_type='Cat',detector_model='ssd')])
  background=SimpleNamespace(frames={0:None},stats=lambda *_:dict(fraction=.004,mean=4.,p95=12.))
  return row,data,background
 def test_weak_tiny_unchanged_single_frame_needs_independent_presence(self):
  row,data,bg=self.scene();kept,audit=screen([row],data,bg);self.assertEqual(kept,[]);self.assertEqual(len(audit),1)
 def test_animal_presence_at_another_time_or_from_another_detector_is_kept(self):
  for change in(dict(frame=30),dict(detector_model='other')):
   row,data,bg=self.scene();data['proposals'].append(dict(data['proposals'][0],**change));self.assertEqual(screen([row],data,bg)[0],[row])
 def test_strength_size_movement_and_multiple_native_times_are_protected(self):
  for change in(dict(confidence=.8),dict(review_crop_box=[100,100,180,180]),dict(last_seen_seconds=1.),dict(views=[dict(seconds=.5)])):
   row,data,bg=self.scene();row.update(change);self.assertEqual(screen([row],data,bg)[0],[row])
 def test_every_human_decision_and_missing_evidence_is_protected(self):
  for change in(dict(confirmed=True),dict(identity_id=7),dict(analysis_excluded=True),dict(subject_type='Unknown')):
   row,data,bg=self.scene();row.update(change);self.assertEqual(screen([row],data,bg)[0],[row])
  row,data,bg=self.scene();self.assertEqual(screen([row],data,None)[0],[row]);bg.frames={};self.assertEqual(screen([row],data,bg)[0],[row])
 def test_real_foreground_movement_is_kept(self):
  row,data,bg=self.scene();bg.stats=lambda *_:dict(fraction=.1,mean=10.,p95=50.);self.assertEqual(screen([row],data,bg)[0],[row])

if __name__=='__main__':unittest.main()
