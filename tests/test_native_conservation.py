import os
import unittest
from unittest.mock import patch
from native_animal_continuity import compatible
from route_reservation_reid import resolve
from pc_helper_wire import sha


class NativeContinuityTests(unittest.TestCase):
    def test_contradictory_pet_features_start_a_new_observation(self):
        track=dict(subject_type='Dog',embedding=[1.,0.],embedding_model='dinov2-small-cls-v1:test',quality_score=1.)
        with patch.dict(os.environ,BLINK_ANIMAL_REVIEW_ROUTES='1'):
            self.assertFalse(compatible(track,dict(subject_type='Dog'),[0.,1.],track['embedding_model'],1.))
            self.assertTrue(compatible(track,dict(subject_type='Dog'),[1.,.1],track['embedding_model'],1.))
            self.assertTrue(compatible(track,dict(subject_type='Person'),[0.,1.],track['embedding_model'],1.))
            self.assertTrue(compatible(track,dict(subject_type='Dog'),None,None,0.))
        with patch.dict(os.environ,BLINK_ANIMAL_REVIEW_ROUTES='0'):
            self.assertTrue(compatible(track,dict(subject_type='Dog'),[0.,1.],track['embedding_model'],1.))

    def test_rejected_handoff_retains_both_native_images(self):
        import cv2
        import numpy as np
        from types import SimpleNamespace
        from identity_worker import analyze_video
        class Reader:
            def __init__(self,*a):self.capture=self
            def get(self,key):return 10. if key==cv2.CAP_PROP_FPS else 2.
            def isOpened(self):return True
            def read(self,index):return np.full((100,100,3),255*index,np.uint8)
            def close(self):pass
        model=SimpleNamespace(cv2=cv2,pet_version='dinov2-small-cls-v1:test',detector_version='ssd:test',
              detect=lambda frame:[dict(subject_type='Dog',box=[10,10,90,90],confidence=.9)],
              embedding=lambda crop,kind:([1.,0.]if crop.mean()<100 else[0.,1.],'dinov2-small-cls-v1:test',1.))
        with patch.dict(os.environ,BLINK_ANIMAL_REVIEW_ROUTES='1'),patch('identity_video_decode.SampledFrameReader',Reader),\
                patch('cat_review_small.enrich',side_effect=lambda rows,models:rows),\
                patch('animal_route_runtime.run',side_effect=lambda path,rows,*a:rows):
            rows=analyze_video('unused.mp4',model)
        self.assertEqual(len(rows),2);self.assertNotEqual(rows[0]['crop_jpeg'],rows[1]['crop_jpeg'])
        self.assertTrue(all(len(t['views'])==1 for t in rows))

    def test_rejected_handoff_does_not_birth_vetoed_empty_view(self):
        import cv2
        import numpy as np
        from types import SimpleNamespace
        from identity_worker import analyze_video
        class Reader:
            def __init__(self,*a):self.capture=self
            def get(self,key):return 10. if key==cv2.CAP_PROP_FPS else 2.
            def isOpened(self):return True
            def read(self,index):return np.full((100,100,3),255*index,np.uint8)
            def close(self):pass
        model=SimpleNamespace(cv2=cv2,pet_version='dinov2-small-cls-v1:test',detector_version='ssd:test',type_references=[],
              detect=lambda frame:[dict(subject_type='Dog',box=[10,10,90,90],confidence=.9)],
              embedding=lambda crop,kind:([1.,0.]if crop.mean()<100 else[0.,1.],'dinov2-small-cls-v1:test',1.),
              resolve_animal_type=lambda kind,vector,version,**kw:'Dog'if vector[0]else'Unknown',resolve_track_type=lambda *a:'Dog')
        ranks=[dict(subject_type=k,score=v,independent_similarities=[.8,.7])for k,v in [('Person',.6),('Dog',.3),('Cat',.1)]]
        with patch.dict(os.environ,BLINK_ANIMAL_REVIEW_ROUTES='1'),patch('identity_video_decode.SampledFrameReader',Reader),\
                patch('cat_review_small.enrich',side_effect=lambda rows,models:rows),\
                patch('animal_route_runtime.run',side_effect=lambda path,rows,*a:rows),\
                patch('subject_type_check.rank_types',return_value=ranks):
            rows=analyze_video('unused.mp4',model)
        self.assertEqual(len(rows),1)
        self.assertEqual(len(rows[0]['views']),1)


class ConservedReservationTests(unittest.TestCase):
    def setup_case(self,hidden=False):
        boxes=[[200,200,300,300],[600,200,700,300]]
        paths=[dict(id=i,history={0:dict(box=b,observed=True,ambiguous=False),10:dict(box=b,observed=True,ambiguous=False)})for i,b in enumerate(boxes)]
        events=dict(reservations=[dict(frame=5,reserved=[0,1])]);lookup={};features={};veto=set()
        for i,b in enumerate(boxes):
            for at in(0,10):
                raw=f'{i}:{at}'.encode();lookup[(at,tuple(b))]=raw
                vector=[1.,0.,0.]if i==0 else[0.,1.,0.]
                if hidden and i==0 and at==10:vector=[0.,0.,1.];veto.add(sha(raw))
                features[sha(raw)]=dict(embedding=vector,embedding_model='dinov2-small-cls-v1:test',quality_score=1.)
        def presence(raw):return dict(person_veto=sha(raw)in veto)
        presence.evidence=features
        return paths,events,lambda at,box:lookup.get((at,tuple(box))),presence

    def test_clear_separated_endpoints_resolve_reservation(self):
        p,a,j,f=self.setup_case();self.assertEqual(len(resolve(p,a,10,j,f,(1000,1000))),1)

    def test_one_clear_match_conserves_the_other_animal_with_uncertain_endpoint(self):
        p,a,j,f=self.setup_case(hidden=True);answer=resolve(p,a,10,j,f,(1000,1000))
        self.assertEqual(len(answer),1);self.assertEqual(answer[0]['clear_matches'],[1])

    def test_identical_endpoints_do_not_choose_an_arbitrary_permutation(self):
        p,a,j,f=self.setup_case()
        for row in f.evidence.values():row['embedding']=[1.,0.,0.]
        self.assertEqual(resolve(p,a,10,j,f,(1000,1000)),[])

    def test_swapped_appearance_cannot_certify_followed_ids(self):
        p,a,j,f=self.setup_case()
        f.evidence[sha(b'0:10')]['embedding']=[0.,1.,0.];f.evidence[sha(b'1:10')]['embedding']=[1.,0.,0.]
        self.assertEqual(resolve(p,a,10,j,f,(1000,1000)),[])

    def test_birth_during_the_gap_cannot_be_explained_by_conservation(self):
        p,a,j,f=self.setup_case();p.append(dict(id=2,history={6:dict(box=[400,400,500,500],observed=True,ambiguous=False)}))
        self.assertEqual(resolve(p,a,10,j,f,(1000,1000)),[])

    def test_missing_or_merged_separated_endpoint_abstains(self):
        p,a,j,f=self.setup_case();p[1]['history'].pop(10)
        self.assertEqual(resolve(p,a,10,j,f,(1000,1000)),[])
        p,a,j,f=self.setup_case();p[1]['history'][10]['box']=p[0]['history'][10]['box']
        self.assertEqual(resolve(p,a,10,j,f,(1000,1000)),[])

    def test_frame_edge_and_missing_features_abstain(self):
        p,a,j,f=self.setup_case();self.assertEqual(resolve(p,a,10,j,f,(650,1000)),[])
        p,a,j,f=self.setup_case();f.evidence.clear()
        self.assertEqual(resolve(p,a,10,j,f,(1000,1000)),[])


class ObservedEdgeToleranceTests(unittest.TestCase):
    def test_small_box_jitter_on_real_observed_body_keeps_ownership(self):
        from cat_vector_tracker import match_box
        p=dict(id=0,samples=5,conservation=True,history={5:dict(box=[1347,638,1387,690],observed=True,ambiguous=False)})
        self.assertIsNotNone(match_box([p],5,[1340,635,1364,681],30))
        p['history'][5]['observed']=False
        self.assertIsNone(match_box([p],5,[1340,635,1364,681],30))

    def test_equal_competing_bodies_remain_ambiguous(self):
        from cat_vector_tracker import match_box
        p=dict(id=0,samples=5,conservation=True,history={5:dict(box=[1347,638,1387,690],observed=True,ambiguous=False)})
        other=dict(p,id=1)
        self.assertIsNone(match_box([p,other],5,[1340,635,1364,681],30))


if __name__=='__main__':unittest.main()


class RejectedBirthTests(unittest.TestCase):
    def test_only_usable_explicit_veto_blocks_rejected_birth(self):
        from native_animal_continuity import unsupported_birth
        from types import SimpleNamespace
        ranks=[dict(subject_type=k,score=v,independent_similarities=[.8,.7])for k,v in [('Person',.6),('Dog',.3),('Cat',.1)]]
        model=SimpleNamespace(type_references=[])
        with patch('subject_type_check.rank_types',return_value=ranks):
            self.assertTrue(unsupported_birth('Unknown',[1.],'model',1.,model))
            self.assertFalse(unsupported_birth('Dog',[1.],'model',1.,model))
            self.assertFalse(unsupported_birth('Unknown',None,'model',1.,model))
            self.assertFalse(unsupported_birth('Unknown',[1.],'model',.1,model))
        with patch('subject_type_check.rank_types',return_value=[]):
            self.assertFalse(unsupported_birth('Unknown',[1.],'model',1.,model))
        ranks[0]['score']=.25
        with patch('subject_type_check.rank_types',return_value=ranks):
            self.assertFalse(unsupported_birth('Unknown',[1.],'model',1.,model))


class SameSideFragmentTests(unittest.TestCase):
    def test_unresolved_crossing_blocks_across_but_keeps_same_side_links(self):
        from animal_vector_links import _groups
        box=[100,100,200,200]
        native=[dict(key=str(at),subject_type='Dog',confidence=.9,crop_seconds=at/10,
                 first_seen_seconds=at/10,last_seen_seconds=at/10,first_box=box,box=box,
                 review_crop_box=box,views=[])for at in (0,10,30,40)]
        data=dict(fps=10,proposals=[dict(frame=at,box=box,confidence=.9,subject_type='Dog')for at in (0,10,30,40)])
        path=dict(id=0,history={at:dict(box=box,observed=True,ambiguous=False)for at in (0,10,30,40)})
        with patch('cat_vector_tracker.follow',return_value=([path],dict(reservations=[dict(frame=20,reserved=[0])]))),patch('cat_vector_tracker.match_box',return_value=(1.,0)):
            groups,audit=_groups(data,native)
        self.assertEqual({tuple(g['keys'])for g in groups},{('0','10'),('30','40')})
        self.assertEqual(audit['reservations'],[dict(frame=20,reserved=[0])])


class LegacyExtensionTests(unittest.TestCase):
    def test_certified_legacy_link_preserves_same_side_extension(self):
        from animal_vector_links import groups
        native=[dict(key=k,detector_model='native',first_seen_seconds=i,last_seen_seconds=i,
                     crop_seconds=i,review_crop_box=[100,100,200,200],first_box=[100,100,200,200],box=[100,100,200,200])for i,k in enumerate('abc')]
        modern=([dict(keys=['a','b'],path_id=0)],dict(source_paths={'a':[0],'b':[0],'c':[0]},observed_paths={0:{}}))
        old=([dict(keys=['b','c'],path_id=0)],dict(observed_paths={0:{}}))
        with patch('animal_vector_links._groups',side_effect=[modern,old]):answer,audit=groups(dict(fps=1),native)
        self.assertEqual([g['keys']for g in answer],[['a','b','c']])

    def test_extension_cannot_join_separately_observed_animals(self):
        from animal_vector_links import groups
        native=[dict(key=k,detector_model='native',first_seen_seconds=0,last_seen_seconds=0,crop_seconds=0,
                     review_crop_box=b,first_box=b,box=b)for k,b in [('a',[100,100,200,200]),('b',[100,100,200,200]),('c',[700,100,800,200])]]
        modern=([dict(keys=['a','b'],path_id=0)],dict(source_paths={},observed_paths={0:{}}))
        old=([dict(keys=['b','c'],path_id=0)],dict(observed_paths={0:{}}))
        with patch('animal_vector_links._groups',side_effect=[modern,old]):answer,audit=groups(dict(fps=1),native)
        self.assertFalse(any(set(g['keys'])==set('abc')for g in answer))
