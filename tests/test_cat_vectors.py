import unittest
from cat_vector_tracker import follow,group,next_frame
import numpy as np
from unittest.mock import patch,Mock
from types import SimpleNamespace

def box(x):return [x,20,x+40,60]
def detection(x):return dict(subject_type='Cat',confidence=.9,box=box(x))
def native(key,x):return dict(key=key,subject_type='Cat',first_seen_seconds=0.,last_seen_seconds=0.,first_box=box(x),box=box(x),crop_seconds=0.,review_crop_box=box(x))

class CatVectorTests(unittest.TestCase):
    def test_identity_features_and_names_do_not_change_motion_groups(self):
        a=native('a',10);b=dict(native('b',10),first_seen_seconds=.2,last_seen_seconds=.2,crop_seconds=.2)
        data=dict(fps=10.,rows={'0':[detection(10)],'2':[detection(10)],'4':[detection(10)]})
        baseline,_=group(data,[a,b])
        changed,_=group(data,[dict(a,embedding=[1.,0.],suggested_name='A'),dict(b,embedding=[0.,1.],suggested_name='B')])
        self.assertEqual([t.get('_review_link_keys') for t in baseline],[t.get('_review_link_keys') for t in changed])
        self.assertTrue(all(t.get('_review_link_keys')==['a','b'] for t in baseline))

    def test_missing_optional_detector_abstains_and_closes_the_video(self):
        from cat_vector_tracker import annotate
        reader=SimpleNamespace(capture=SimpleNamespace(get=lambda k:30. if k==5 else 90),close=Mock())
        models=SimpleNamespace(cv2=SimpleNamespace(CAP_PROP_FPS=5,CAP_PROP_FRAME_COUNT=7))
        tracks=[native('a',10),native('b',150)]
        with patch.dict('os.environ',{'BLINK_CROSSING_TRACKER':'1'}),patch('identity_video_decode.ExactFrameReader',return_value=reader),patch('cat_proposals.CatProposalDetector',side_effect=OSError('model missing')):
            self.assertIs(annotate('offline',tracks,models),tracks)
        reader.close.assert_called_once()

    def test_stationary_path_samples_less_but_lost_or_competing_paths_stay_dense(self):
        path=dict(seen=0.,box=box(10),velocity=np.zeros(2),history={0:dict(observed=True)})
        self.assertEqual(next_frame(0,30.,450,[path],[]),8)
        self.assertEqual(next_frame(0,30.,450,[path,path],[]),4)
        path['history'][0]['observed']=False
        self.assertEqual(next_frame(0,30.,450,[path],[]),4)

    def test_native_anchor_is_never_skipped_by_adaptive_sampling(self):
        t=native('a',10);t.update(first_seen_seconds=.1,last_seen_seconds=.1,crop_seconds=.1)
        self.assertEqual(next_frame(0,30.,450,[],[t]),3)

    def test_two_vectors_survive_a_merged_detection_and_keep_their_sides(self):
        rows={'0':[detection(10),detection(150)],'2':[detection(35),detection(125)],
              '4':[dict(subject_type='Cat',confidence=.9,box=[55,20,145,60])],
              '6':[detection(105),detection(55)]}
        paths,audit=follow(dict(fps=10.,rows=rows),[native('a',10),native('b',150)])
        self.assertEqual(len(paths),2)
        self.assertEqual(audit['reservations'],[dict(frame=4,reserved=[0,1])])
        self.assertEqual(paths[0]['history'][6]['box'],box(105))
        self.assertEqual(paths[1]['history'][6]['box'],box(55))

    def test_repeated_unconfirmed_vegetation_proposals_cannot_start_a_path(self):
        rows={str(i):[detection(10),detection(150),detection(300)] for i in range(0,10,2)}
        paths,_=follow(dict(fps=10.,rows=rows),[native('a',10),native('b',150)])
        self.assertEqual(len(paths),2)

    def test_cat_vectors_do_not_absorb_dog_fragments(self):
        cat=native('a',10);dog=dict(native('b',10),subject_type='Dog',first_seen_seconds=.2,last_seen_seconds=.2,crop_seconds=.2)
        out,_=group(dict(fps=10.,rows={'0':[detection(10)],'2':[detection(10)]}),[cat,dog])
        self.assertTrue(all('_review_link_keys' not in t for t in out))

    def test_positive_duration_overlap_is_still_not_merged(self):
        a=native('a',10);a['last_seen_seconds']=1.
        b=dict(native('b',10),first_seen_seconds=.2,last_seen_seconds=1.,crop_seconds=.2)
        out,_=group(dict(fps=10.,rows={str(i):[detection(10)] for i in range(0,12,2)}),[a,b])
        self.assertTrue(all('_review_link_keys' not in t for t in out))
