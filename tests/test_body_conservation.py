import unittest
from cat_vector_tracker import follow,same_observation_order,match_box,cost,assignments
import numpy as np
from animal_vector_links import refine

def source(key,at,box):return dict(key=key,subject_type='Unknown',confidence=.1,crop_seconds=at,first_seen_seconds=at,last_seen_seconds=at,review_crop_box=box,first_box=box,box=box,views=[])
def observation(box,score=.9,fresh=True):return dict(box=box,confidence=score,subject_type='Cat',fresh=fresh)

class BodyConservationTests(unittest.TestCase):
    def test_nested_views_cannot_serve_two_conserved_individuals(self):
        paths=[dict(box=[0,0,100,100],velocity=np.zeros(2),seen=0,samples=2,conservation=True,history={}),dict(box=[10,10,90,90],velocity=np.zeros(2),seen=0,samples=2,conservation=True,history={})]
        choices=assignments(paths,[observation([0,0,100,100]),observation([10,10,90,90])],.1,True,2.25)
        self.assertTrue(choices);self.assertTrue(all(sum(j is not None for j in order)<=1 for _,order in choices))
        paths[1]['box']=[120,0,220,100]
        choices=assignments(paths,[observation([0,0,100,100]),observation([120,0,220,100])],.1,True,2.25)
        self.assertTrue(any(sum(j is not None for j in order)==2 for _,order in choices))

    def test_partial_view_retains_recent_body_scale(self):
        large=[0,0,200,180]
        path=dict(box=large,velocity=np.array([300.,-150.]),seen=0,samples=3,conservation=True,history={0:dict(box=large,observed=True,ambiguous=False)})
        self.assertIsNotNone(cost(path,observation([220,-100,270,0]),.7,True,2.25))
        path.update(box=[220,-100,270,0],seen=.7)
        path['history'][7]=dict(box=path['box'],observed=True,ambiguous=False)
        self.assertIsNotNone(cost(path,observation([220,-200,270,-100]),1.7,True,2.25))

    def test_nested_views_do_not_reserve_a_second_animal(self):
        detections=[observation([0,0,100,100]),observation([20,10,60,70]),observation([110,0,210,100])]
        self.assertTrue(same_observation_order((0,),(1,),detections))
        self.assertFalse(same_observation_order((0,1),(1,0),detections))
        self.assertFalse(same_observation_order((0,),(2,),detections))

    def test_missing_box_is_not_an_identity_permutation(self):
        detections=[observation([0,0,100,100])]
        self.assertTrue(same_observation_order((0,),(None,),detections))
        self.assertFalse(same_observation_order((0,None),(None,0),detections))

    def test_weak_locations_rescue_only_the_unmatched_animal(self):
        a=source('a',0,[0,0,100,100]);b=source('b',0,[300,0,400,100])
        rows={0:[observation(a['box']),observation(b['box'])],5:[observation([15,0,115,100],.2),observation([285,0,385,100]),observation([600,500,700,600],.2)],10:[observation([30,0,130,100],.1,False),observation([270,0,370,100])]}
        paths,_=follow(dict(fps=10,rows=rows),[a,b],native=[a,b],allow_parts=True,max_gap=2.25,saved_anchors=True,weak_locations=True)
        self.assertEqual(len(paths),2)
        self.assertTrue(paths[0]['history'][5]['weak']);self.assertEqual(paths[1]['history'][5]['box'],[285,0,385,100])
        self.assertEqual(paths[0]['history'][10]['box'],[30,0,130,100])

    def test_weak_detection_cannot_create_an_animal(self):
        a=source('a',0,[0,0,100,100])
        paths,_=follow(dict(fps=10,rows={0:[observation(a['box'],.2)]}),[a],native=[a],allow_parts=True,max_gap=2.25,saved_anchors=True,weak_locations=True)
        self.assertEqual(paths,[])

    def test_saved_low_score_crop_remains_a_location(self):
        a=source('a',0,[0,0,100,100]);data=dict(fps=10,rows={0:[observation(a['box'],.1,False)]})
        self.assertEqual(len(follow(data,[a],native=[a],saved_anchors=True)[0]),1)
        self.assertEqual(follow(data,[a],native=[a])[0],[])

    def test_small_part_does_not_replace_the_body_or_birth_another(self):
        a=source('a',0,[0,0,100,100]);part=source('ear',1.1,[100,10,115,25])
        rows={0:[observation(a['box'])],5:[observation([10,0,110,100],.2)],10:[observation([20,0,120,100],.2)],11:[observation(part['box'],.8,False)]}
        paths,_=follow(dict(fps=10,rows=rows),[a,part],native=[a,part],allow_parts=True,max_gap=2.25,saved_anchors=True,weak_locations=True)
        self.assertEqual(len(paths),1);self.assertEqual(paths[0]['box'],[20,0,120,100]);self.assertEqual(match_box(paths,11,part['box'],10)[1],0)

    def test_unmatched_crop_cannot_inherit_a_drifting_point_component(self):
        native=[source('a',0,[0,0,100,100]),source('b',1,[0,0,100,100]),source('unmatched',.5,[300,0,400,100])]
        association=([dict(keys=['a','b'],path_id=0)],dict(source_paths=dict(a=[0],b=[0],unmatched=[]),reservations=[]))
        result,_=refine(dict(fps=10),native,dict(a=1,b=1,unmatched=1),association=association)
        self.assertNotEqual(result['a'],result['unmatched']);self.assertEqual(result['a'],result['b'])
