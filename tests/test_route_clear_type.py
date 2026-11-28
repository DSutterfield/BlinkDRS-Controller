import unittest
from route_species import resolve

def row(i,jpeg=None,box=None):return dict(key=str(i)+':Dog:box',subject_type='Dog',crop_seconds=float(i),review_crop_box=box or[0,0,100,100],crop_jpeg=jpeg or str(i).encode(),views=[])
def answer(kind='Cat',quality=1,score=.78,second=.58,veto=False):
 other='Dog'if kind=='Cat'else'Cat'
 return dict(quality_score=quality,person_veto=veto,type_ranks=[dict(subject_type=kind,score=score,independent_similarities=[.68,second]),dict(subject_type=other,score=.3,independent_similarities=[.4,.35]),dict(subject_type='Person',score=0,independent_similarities=[.2,.1])])
class PathType(unittest.TestCase):
 def test_two_clear_source_times_correct_detector_type(self):
  kind,audit=resolve([row(0),row(1)],lambda _:answer());self.assertEqual(kind,'Cat');self.assertTrue(audit['clear_path_type'])
 def test_one_clear_time_cannot_override(self):
  kind,audit=resolve([row(0),dict(row(1),crop_seconds=0)],lambda _:answer());self.assertEqual(kind,'Dog');self.assertNotIn('clear_path_type',audit)
 def test_duplicate_image_does_not_count_twice(self):
  kind,audit=resolve([row(0,b'same'),row(1,b'same')],lambda _:answer());self.assertEqual(kind,'Dog');self.assertNotIn('clear_path_type',audit)
 def test_contrary_clear_evidence_vetoes_override(self):
  _,audit=resolve([row(0),row(1),row(2)],lambda jpeg:answer('Dog'if jpeg==b'2'else'Cat'));self.assertNotIn('clear_path_type',audit)
 def test_person_veto_low_quality_weak_reference_and_small_part_do_not_supply_second_view(self):
  for weak in(answer(quality=.1),answer(second=.54),answer(veto=True)):
   _,audit=resolve([row(0),row(1)],lambda jpeg:answer()if jpeg==b'0'else weak);self.assertNotIn('clear_path_type',audit)
  _,audit=resolve([row(0),row(1,box=[0,0,20,20])],lambda _:answer());self.assertNotIn('clear_path_type',audit)
if __name__=='__main__':unittest.main(verbosity=2)
