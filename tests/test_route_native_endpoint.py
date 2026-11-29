import unittest
from route_species import resolve

def row(at,kind='Cat',box=None,confidence=.75):return dict(key=f'{at}:{kind}:box',subject_type='Unknown'if kind=='Cat'else kind,crop_seconds=float(at),review_crop_box=box or[0,0,150,120],crop_jpeg=str(at).encode(),confidence=confidence,views=[])
def ranks(kind,score=.83,second=.48,other=.25):
 alt='Dog'if kind=='Cat'else'Cat';return dict(quality_score=1,person_veto=False,type_ranks=[dict(subject_type=kind,score=score,independent_similarities=[.65,second]),dict(subject_type=alt,score=other,independent_similarities=[.4,.35]),dict(subject_type='Person',score=0,independent_similarities=[.2,.1])])
class Endpoints(unittest.TestCase):
 def run_case(self,rows,answers):return resolve(rows,lambda j:answers[j])
 def test_native_edge_endpoint_needs_separate_full_view(self):
  rr=[row(0),row(5,'Dog'),row(14,box=[0,0,130,31])];a={b'0':ranks('Cat',.4,.57),b'5':ranks('Cat',.56,.58,other=.4),b'14':ranks('Cat')};k,p=self.run_case(rr,a);self.assertEqual(k,'Cat');self.assertTrue(p['clear_native_endpoint_type'])
 def test_same_rule_can_resolve_dog_without_cat_bias(self):
  rr=[row(0,'Dog'),row(5,'Cat'),row(14,'Dog',box=[0,0,130,31])];a={b'0':ranks('Dog',.4,.57),b'5':ranks('Dog',.56,.58,other=.4),b'14':ranks('Dog')};k,p=self.run_case(rr,a);self.assertEqual(k,'Dog');self.assertTrue(p['clear_native_endpoint_type'])
 def test_weak_duplicate_tiny_or_contrary_views_cannot_override(self):
  for change in('weak','duplicate','tiny','contrary','no_detector','recovered','context_contrary'):
   rr=[row(0),row(5,'Dog'),row(14,box=[0,0,130,31])];a={b'0':ranks('Cat',.4,.57),b'5':ranks('Cat',.56,.58,other=.4),b'14':ranks('Cat')}
   if change=='weak':a[b'14']=ranks('Cat',.79)
   if change=='duplicate':rr[2]['crop_jpeg']=b'0'
   if change=='tiny':rr[2]['review_crop_box']=[0,0,130,20]
   if change=='contrary':a[b'5']=ranks('Dog',.9,.8,other=.1)
   if change=='no_detector':rr[0]['confidence']=.59
   if change=='recovered':rr[0]['key']='motion-animal:Cat:0'
   if change=='context_contrary':
    rr[1]['views']=[dict(crop_jpeg=b'context',seconds=5,box=[0,0,160,130])];a[b'context']=ranks('Dog',.9,.8,other=.1)
   _,p=self.run_case(rr,a);self.assertNotIn('clear_native_endpoint_type',p,change)
if __name__=='__main__':unittest.main()
