import unittest
from unittest.mock import patch
import numpy as np
import motion_detail_paths as policy

class MotionProofTests(unittest.TestCase):
    def sequence(self,moving):
        rng=np.random.default_rng(7);texture=rng.integers(20,240,(36,36),dtype=np.uint8);frames={}
        for at in range(16):
            frame=np.zeros((120,160),np.uint8);x=20+at*3 if moving else 20;frame[40:76,x:x+36]=texture;frames[at]=frame
        return frames
    def test_same_source_points_move_with_animal(self):
        result=policy.trace(self.sequence(True),0,[20,40,56,76],15,[65,40,101,76])
        self.assertGreaterEqual(result['count'],3);self.assertAlmostEqual(result['displacement'][0],45,delta=1)
    def test_static_structure_is_not_continuity_to_another_body(self):
        result=policy.trace(self.sequence(False),0,[20,40,56,76],15,[65,40,101,76])
        self.assertEqual(result['count'],0)
    def test_two_static_endpoint_boxes_do_not_create_moving_path(self):
        result=policy.trace(self.sequence(False),0,[20,40,56,76],15,[20,40,56,76])
        self.assertEqual(result['count'],0)
    def candidate(self,key,seconds,box,resolved=None):
        return dict(key=key,crop_seconds=seconds,subject_type='Cat',confidence=.8,embedding=[1.],quality_score=1,box=box,resolved_type=resolved)
    def recover(self,candidates,proof):
        class Reader:
            def __init__(self,*a):pass
            def read(self,at):return np.zeros((120,160,3),np.uint8)
            def close(self):pass
        with patch('identity_video_decode.ExactFrameReader',Reader),patch('portable_video.plan_frames'),patch.object(policy,'trace',side_effect=proof):
            return policy.recover('private.mp4',[],candidates,10)
    def test_one_clear_endpoint_types_continuous_weaker_view(self):
        rows=[self.candidate('a',0,[20,40,56,76],'Cat'),self.candidate('b',1,[50,40,86,76])]
        groups,audit=self.recover(rows,lambda *a:dict(count=5))
        self.assertEqual([[c['key']for c in g]for g in groups],[['a','b']])
        self.assertTrue(all(c['subject_type']=='Cat'for c in groups[0]))
    def test_no_accepted_type_endpoint_does_not_invent_type(self):
        rows=[self.candidate('a',0,[20,40,56,76]),self.candidate('b',1,[50,40,86,76])]
        groups,_=self.recover(rows,lambda *a:dict(count=5));self.assertEqual(groups,[])
    def test_separated_simultaneous_targets_are_ambiguous(self):
        rows=[self.candidate('a',0,[20,40,56,76],'Cat'),self.candidate('b',1,[20,40,56,76]),self.candidate('c',1,[70,40,106,76])]
        groups,audit=self.recover(rows,lambda *a:dict(count=5));self.assertEqual(groups,[]);self.assertEqual(audit['ambiguous_edges'],2)
    def test_contrary_accepted_species_does_not_merge(self):
        rows=[self.candidate('a',0,[20,40,56,76],'Cat'),self.candidate('b',1,[50,40,86,76],'Dog')]
        groups,_=self.recover(rows,lambda *a:dict(count=5));self.assertEqual(groups,[])
    def jump_sequence(self):
        rng=np.random.default_rng(11);texture=rng.integers(20,240,(20,20),dtype=np.uint8);frames={}
        for at in range(11):
            frame=np.zeros((128,128),np.uint8);y=80-at*5;x=30+at;frame[y:y+20,x:x+20]=texture;frames[at]=frame
        rows=[self.candidate('start',0,[30,80,50,100],'Cat'),self.candidate('flight',5/30,[35,55,55,75]),self.candidate('land',10/30,[40,30,60,50])]
        return rows,frames
    def test_three_neural_bodies_and_dense_source_jump(self):
        rows,frames=self.jump_sequence();edges=policy.jump_edges(rows,frames,30)
        self.assertEqual([(a,b)for a,b,_,_ in edges],[(0,1),(1,2)])
        self.assertEqual(edges[0][2]['motion_steps'],10)
    def test_two_endpoints_alone_cannot_invent_a_jump(self):
        rows,frames=self.jump_sequence();self.assertEqual(policy.jump_edges([rows[0],rows[-1]],frames,30),[])
    def test_static_source_cannot_justify_three_claimed_jump_boxes(self):
        rows,frames=self.jump_sequence();frames={i:frames[0]for i in frames};self.assertEqual(policy.jump_edges(rows,frames,30),[])
    def test_another_nearby_simultaneous_body_blocks_jump(self):
        rows,frames=self.jump_sequence();rows.append(self.candidate('other',5/30,[65,55,85,75],'Cat'));rows.sort(key=lambda r:r['crop_seconds']);self.assertEqual(policy.jump_edges(rows,frames,30),[])

if __name__=='__main__':unittest.main(verbosity=2)


