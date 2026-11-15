import unittest
from copy import deepcopy
from unittest.mock import patch
from route_moving_gaps import inspect

class MovingGapTests(unittest.TestCase):
    def setup(self):
        routes=[]
        for seed,start,stop,offset in((0,0,25,0),(40,28,44,60),(56,53,63,60)):
            box=lambda at:[500+8*at+offset,400,600+8*at+offset,460]
            routes.append((dict(seed=seed,box=box(seed),detector=True,observed_boxes={seed:box(seed)}),{at:dict(box=box(at))for at in range(start,stop+1)}))
        answers={seed:self.answer('Cat',strong=seed!=40)for seed in(0,40,56)}
        class Color:
            def jpeg(self,at,box):return str(at).encode()
        return routes,answers,Color()
    def answer(self,kind,strong=True):
        other='Dog'if kind=='Cat'else'Cat'
        return dict(quality_score=1.,person_veto=False,animal_supported=strong,type_ranks=[
            dict(subject_type=kind,score=.9 if strong else .7,independent_similarities=[.7,.6 if strong else .4]),
            dict(subject_type=other,score=.1 if strong else .2,independent_similarities=[.5,.4]),
            dict(subject_type='Person',score=0. if strong else .1,independent_similarities=[.3,.2])])
    def run_case(self,routes,answers,color,veto=lambda a,b:True):
        parents=list(range(len(routes)));calls=[]
        def root(i):
            while parents[i]!=i:i=parents[i]
            return i
        def union(a,b):calls.append((a,b));parents[root(b)]=root(a);return True
        accepted,search=inspect(routes,root,veto,union,30,color,lambda raw:answers[int(raw)],(2000,1400))
        return accepted,search,calls
    def test_clear_ends_and_weak_middle_form_one_path(self):
        r,a,c=self.setup();links,search,calls=self.run_case(r,a,c);self.assertEqual(len(links),1);self.assertEqual(links[0]['subject_type'],'Cat');self.assertEqual(len(calls),2)
    def test_weak_opposing_middle_type_does_not_replace_clear_ends(self):
        r,a,c=self.setup();a[40]=self.answer('Dog',False);self.assertEqual(len(self.run_case(r,a,c)[0]),1)
    def test_strong_opposing_middle_is_not_borrowed(self):
        r,a,c=self.setup();a[40]=self.answer('Dog');self.assertEqual(self.run_case(r,a,c)[0],[])
    def test_different_clear_endpoint_species_do_not_link(self):
        r,a,c=self.setup();a[56]=self.answer('Dog');self.assertEqual(self.run_case(r,a,c)[0],[])
    def test_person_veto_blocks_even_the_middle(self):
        r,a,c=self.setup();a[40]['person_veto']=True;self.assertEqual(self.run_case(r,a,c)[0],[])
    def test_low_quality_endpoint_abstains(self):
        r,a,c=self.setup();a[0]['quality_score']=.1;self.assertEqual(self.run_case(r,a,c)[0],[])
    def test_missing_detector_observation_abstains(self):
        r,a,c=self.setup();r[1][0]['observed_boxes']={};self.assertEqual(self.run_case(r,a,c)[0],[])
    def test_stationary_background_cannot_make_a_bridge(self):
        r,a,c=self.setup()
        for v in r[1][1].values():v['box']=[880,400,980,460]
        self.assertEqual(self.run_case(r,a,c)[0],[])
    def test_opposing_motion_abstains(self):
        r,a,c=self.setup()
        for at,v in r[1][1].items():v['box']=[1000-8*(at-28),400,1100-8*(at-28),460]
        self.assertEqual(self.run_case(r,a,c)[0],[])
    def test_all_pairs_separation_veto_prevents_partial_commit(self):
        r,a,c=self.setup();links,search,calls=self.run_case(r,a,c,lambda x,y:{x,y}!={0,2});self.assertEqual(links,[]);self.assertEqual(calls,[])
    def test_competing_continuation_is_not_chosen_arbitrarily(self):
        r,a,c=self.setup();other=deepcopy(r[1]);other[0]['seed']=41;other[0]['observed_boxes']={41:other[0]['box']};a[41]=a[40];r.append(other);self.assertEqual(self.run_case(r,a,c)[0],[])
    def test_frame_edge_cannot_claim_conservation(self):
        r,a,c=self.setup()
        for meta,hist in r:
            meta['box']=[meta['box'][0]-450,400,meta['box'][2]-450,460]
            for v in hist.values():v['box']=[v['box'][0]-450,400,v['box'][2]-450,460]
        self.assertEqual(self.run_case(r,a,c)[0],[])
    def test_two_endpoints_only_schedule_search_and_never_join(self):
        r,a,c=self.setup();links,search,calls=self.run_case([r[0],r[2]],a,c);self.assertEqual(links,[]);self.assertEqual(len(search),1);self.assertEqual(calls,[])
    def test_missing_source_picture_abstains(self):
        r,a,c=self.setup()
        with patch.object(c,'jpeg',return_value=None):self.assertEqual(self.run_case(r,a,c)[0],[])

class MovingGapSearchTests(unittest.TestCase):
    def test_bounded_source_windows_and_live_zone_filter(self):
        import numpy as np
        import cv2
        from types import SimpleNamespace
        from animal_route_runtime import collect_moving_gap
        frames=[];calls=[]
        class Reader:
            def __init__(self,*a):pass
            def read(self,at):frames.append(at);return np.zeros((1080,1920,3),np.uint8)
            def close(self):pass
        class Detector:
            def detect(self,im):calls.append(im.shape);return[dict(subject_type='Cat',confidence=.6,box=[1,1,40,40])]
        model=SimpleNamespace(cv2=cv2,cat_proposal_detector=Detector());data=dict(fps=30,proposals=[]);gap=dict(end=25,start=53,left_box=[1000,600,1150,680],right_box=[1300,650,1450,730])
        with patch('identity_video_decode.ExactFrameReader',Reader),patch('identity_motion_zones.permits',return_value=False):r=collect_moving_gap('unused',model,data,[gap])
        self.assertEqual(frames,[32,40,48]);self.assertEqual(len(calls),6);self.assertEqual(r['observations'],0);self.assertEqual(data['proposals'],[])
