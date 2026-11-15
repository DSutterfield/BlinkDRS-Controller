import unittest
from types import SimpleNamespace
from pc_helper_wire import sha
from route_endpoint_reid import attach

def crop(key,seconds,box):
    return dict(key=key,subject_type='Unknown',crop_seconds=seconds,crop_jpeg=key.encode(),first_seen_seconds=seconds,last_seen_seconds=seconds,first_box=box,box=box,review_crop_box=box,views=[])

class EndpointReidentificationTests(unittest.TestCase):
    def setUp(self):
        self.tracks=[crop('a',0,[0,0,100,100]),crop('b',.5,[30,0,130,100]),crop('other',0,[200,0,300,100]),crop('motion-animal:target',1,[80,0,180,100])]
        self.owners={'a':0,'b':0,'other':1,'motion-animal:target':2}
        vectors=[[1.,0.],[.98,.2],[0.,1.],[1.,0.]]
        self.evidence={sha(t['crop_jpeg']):dict(embedding=v,embedding_model='dinov2-small-cls-v1:test',quality_score=.8)for t,v in zip(self.tracks,vectors)}
    def run_attach(self):
        return attach(self.tracks,self.owners,10,SimpleNamespace(evidence=self.evidence))
    def test_two_clear_reachable_prototypes_reidentify_only_loose_crop(self):
        result,audit=self.run_attach()
        self.assertEqual(result,dict(self.owners,**{'motion-animal:target':0}));self.assertEqual(len(audit),1)
    def test_equally_plausible_other_animal_keeps_loose_crop_separate(self):
        self.evidence[sha(b'other')]['embedding']=[1.,0.]
        self.assertEqual(self.run_attach()[0],self.owners)
    def test_one_clear_view_does_not_claim_a_crossing(self):
        self.owners['b']=3
        self.assertEqual(self.run_attach()[0],self.owners)
    def test_older_nearby_competitor_still_participates(self):
        for t,at in zip(self.tracks,[1.,1.5,.2,3.]):
            t.update(crop_seconds=at,first_seen_seconds=at,last_seen_seconds=at)
        self.assertEqual(self.run_attach()[0]['motion-animal:target'],0)
        self.evidence[sha(b'other')]['embedding']=[1.,0.]
        self.assertEqual(self.run_attach()[0],self.owners)
    def test_absent_competitor_does_not_remove_the_margin_requirement(self):
        self.tracks[2]['crop_seconds']=-5
        self.assertEqual(self.run_attach()[0],self.owners)
    def test_distant_or_missing_descriptor_does_not_assign(self):
        self.tracks[-1]['crop_seconds']=5
        self.assertEqual(self.run_attach()[0],self.owners)
        self.tracks[-1]['crop_seconds']=1;self.evidence.pop(sha(b'motion-animal:target'))
        self.assertEqual(self.run_attach()[0],self.owners)
