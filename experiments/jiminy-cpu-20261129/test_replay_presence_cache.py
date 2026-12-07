"""Exercise replay-local memoization; pixel checks have separate integration controls."""
import os,unittest
from types import SimpleNamespace
from unittest.mock import patch
from test_pc_route_transfer import RouteWireTests
from pc_helper_route_transfer import replay
from pc_helper_wire import decode,sha

class PresenceMemoTests(unittest.TestCase):
 def fixture(self):
  f=RouteWireTests();f.setUp();j=f.native[0]['crop_jpeg'];model=f.proof['model'];f.proof['presence']={sha(j):dict(embedding=[1.]+[0.]*383,embedding_model=model,quality_score=.8)};packet,rows=decode(f.packet());m=dict(f.manifest,catalog_id=1,video_sha256=sha(b'x'),references_sha256=sha(b'x'));return packet,rows,m,j
 def test_repeated_jpeg_reuses_rank_only_within_one_replay(self):
  packet,rows,m,j=self.fixture();observed=[]
  def recover(video,tracks,data,presence,cv2,**kw):
   a=presence(j);b=presence(j);self.assertEqual(a,b);observed.append(a['type_ranks'][0]['subject_type']);return rows,{}
  def ranks(kind):return [dict(subject_type=k,score=.9 if k==kind else .1,independent_similarities=[.8,.7])for k in [kind,*[t for t in ('Cat','Dog','Person')if t!=kind]]]
  with patch.dict(os.environ,BLINK_ANIMAL_REVIEW_ROUTES='1',BLINK_PORTABLE_SOURCE='1'),patch('pc_helper_route_transfer.Path.read_bytes',return_value=b'x'),patch('subject_type_learning.load_references',side_effect=[[],[]]),patch('subject_type_check.rank_types',side_effect=[ranks('Cat'),ranks('Dog')])as rank,patch('animal_review_routes.recover',side_effect=recover),patch('pc_helper_route_transfer.source_crop_validator',return_value=SimpleNamespace(pending={})):
   replay(packet,rows,m,'copy-video','first-gallery');replay(packet,rows,m,'copy-video','changed-gallery')
   self.assertEqual(rank.call_count,2);self.assertEqual(observed,['Cat','Dog'])
 def test_missing_bound_feature_fails_on_next_replay(self):
  packet,rows,m,j=self.fixture();packet['route_evidence']['presence']={}
  def recover(video,tracks,data,presence,cv2,**kw):presence(j);return rows,{}
  with patch.dict(os.environ,BLINK_ANIMAL_REVIEW_ROUTES='1',BLINK_PORTABLE_SOURCE='1'),patch('pc_helper_route_transfer.Path.read_bytes',return_value=b'x'),patch('subject_type_learning.load_references',return_value=[]),patch('animal_review_routes.recover',side_effect=recover),patch('pc_helper_route_transfer.source_crop_validator',return_value=SimpleNamespace(pending={})):
   with self.assertRaisesRegex(ValueError,'Missing source-bound presence feature'):replay(packet,rows,m,'copy-video','gallery')
if __name__=='__main__':unittest.main()

