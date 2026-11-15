import unittest
import numpy as np
from cat_vector_tracker import follow,cost

def native(key,at,box):
    return dict(key=key,subject_type='Cat',crop_seconds=at,first_seen_seconds=at,last_seen_seconds=at,review_crop_box=box,first_box=box,box=box,views=[])

class PartialBodyMotionTests(unittest.TestCase):
    def test_weak_partial_preserves_body_size_velocity_and_original_observation(self):
        early=native('early',0,[100,100,200,200]);late=native('late',2,[200,100,300,200]);rows={}
        for at in (0,5,10,20):rows[at]=[dict(box=[100+5*at,100,200+5*at,200],subject_type='Cat',confidence=.8,fresh=True)]
        partial=[225,125,255,175];rows[15]=[dict(box=partial,subject_type='Cat',confidence=.34,fresh=True,proposal_source='occlusion-foreground')]
        paths,audit=follow(dict(fps=10,rows=rows),[early,late],native=[early,late],allow_parts=True,max_gap=2.25,saved_anchors=True,weak_locations=True)
        self.assertEqual(len(paths),1);path=paths[0];seen=path['history'][15]
        self.assertTrue(seen['partial']);self.assertEqual(seen['box'],partial)
        np.testing.assert_allclose(np.asarray(seen['body_box'][2:])-seen['body_box'][:2],[100,100])
        np.testing.assert_allclose(path['velocity'],[50,0]);self.assertEqual(audit['reservations'],[])

    def test_partial_body_cannot_attach_outside_motion_reach(self):
        path=dict(box=[100,100,200,200],velocity=np.array([50.,0.]),seen=1,samples=4,conservation=True,history={10:dict(box=[100,100,200,200],observed=True,ambiguous=False)})
        other=dict(box=[500,125,530,175],confidence=.34,fresh=True,proposal_source='occlusion-foreground')
        self.assertIsNone(cost(path,other,1.5,True,2.25))
