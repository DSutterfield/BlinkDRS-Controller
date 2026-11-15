import os
import unittest
from unittest.mock import patch
from route_fragment_attach import attach
from route_species import resolve


def item(key, at, box, vector=(1.,0.)):
    return dict(key=key,subject_type='Unknown',crop_seconds=at,
                first_seen_seconds=at,last_seen_seconds=at,first_box=box,box=box,
                review_crop_box=box,crop_jpeg=key.encode(),embedding=list(vector),
                embedding_model='dinov2-small-cls-v1:test',quality_score=1.,views=[])


class FragmentGuards(unittest.TestCase):
    def presence(self, jpeg):
        return {}

    def test_overlapping_singleton_can_attach_to_one_established_body(self):
        a=item('a',1,[0,0,100,100]);b=item('b',2,[20,0,120,100]);c=item('c',1,[5,0,95,100])
        owners,audit=attach([a,b,c],{'a':1,'b':1,'c':2},30,self.presence)
        self.assertEqual(owners['c'],1);self.assertEqual(audit[0]['method'],'overlapping_source')

    def test_two_overlapping_established_paths_are_ambiguous(self):
        rows=[item('a',1,[0,0,100,100]),item('b',2,[20,0,120,100]),
              item('d',1,[0,0,100,100]),item('e',2,[20,0,120,100]),item('c',1,[5,0,95,100])]
        before=dict(a=1,b=1,d=2,e=2,c=3)
        self.assertEqual(attach(rows,before,30,self.presence)[0],before)

    def test_recovered_view_can_support_native_path_endpoint(self):
        rows=[item('a',1,[0,0,100,100]),item('motion-animal:b',2,[40,0,140,100]),
              item('motion-animal:c',3,[80,0,180,100]),item('other',3,[200,0,300,100],(0.,1.))]
        owners,audit=attach(rows,{'a':1,'motion-animal:b':1,'motion-animal:c':2,'other':3},30,self.presence)
        self.assertEqual(owners['motion-animal:c'],1)
        self.assertEqual(audit[0]['method'],'reachable_source_endpoint')

    def test_endpoint_without_competitor_evidence_abstains(self):
        rows=[item('a',1,[0,0,100,100]),item('b',2,[40,0,140,100]),item('motion-animal:c',3,[80,0,180,100])]
        before={'a':1,'b':1,'motion-animal:c':2}
        self.assertEqual(attach(rows,before,30,self.presence)[0],before)

    def test_two_separate_animals_at_same_time_cannot_attach(self):
        rows=[item('a',1,[0,0,100,100]),item('b',2,[40,0,140,100]),item('motion-animal:c',2,[400,0,500,100])]
        before={'a':1,'b':1,'motion-animal:c':2}
        self.assertEqual(attach(rows,before,30,self.presence)[0],before)


class TypeAndCertificateGuards(unittest.TestCase):
    def evidence(self, kind):
        others=[k for k in ('Dog','Cat','Person') if k!=kind]
        return dict(quality_score=1.,type_ranks=[dict(subject_type=kind,score=.9,independent_similarities=[.8,.7])]+
                    [dict(subject_type=k,score=.05,independent_similarities=[.2,.1])for k in others])

    def test_clear_large_dog_wins_over_tiny_cat_like_head(self):
        body=item('body',0,[0,0,200,200]);head=item('head',1,[0,0,20,20])
        def presence(jpeg):return self.evidence('Dog' if jpeg==b'body' else 'Cat')
        self.assertEqual(resolve([head,body],presence)[0],'Dog')

    def test_unavailable_evidence_does_not_claim_detector_species(self):
        t=item('body',0,[0,0,200,200]);t['subject_type']='Unknown'
        self.assertEqual(resolve([t],lambda jpeg:{})[0],'Unknown')

    def test_weak_later_evidence_does_not_erase_resolved_native_type(self):
        t=item('body',0,[0,0,200,200]);t['subject_type']='Dog'
        self.assertEqual(resolve([t],lambda jpeg:{})[0],'Dog')

    def test_moderate_conflicting_rank_cannot_turn_a_cat_into_a_dog(self):
        t=item('0:Cat:[0, 0, 200, 200]',0,[0,0,200,200])
        evidence=self.evidence('Dog');evidence['type_ranks'][0]['score']=.67
        self.assertEqual(resolve([t],lambda jpeg:evidence)[0],'Unknown')

    def test_typed_route_certificate_supports_large_overlapping_view_union(self):
        from animal_review_routes import Certificate,ISSUER,signature,valid
        from review_link_pilot import scoring_item
        rows=[item(str(i),0,[0,0,100,100])for i in range(12)]
        for row in rows:row['subject_type']='Dog'
        proof=Certificate(ISSUER,tuple(sorted(signature(t)for t in rows)),'video')
        keys=sorted(t['key']for t in rows)
        for row in rows:row.update(_animal_route_certificate=proof,_review_link_keys=keys)
        with patch.dict(os.environ,BLINK_ANIMAL_REVIEW_ROUTES='1'):
            self.assertTrue(valid(rows));self.assertEqual(len(scoring_item(rows[0],rows)['views']),12)
            changed=[dict(t,subject_type='Cat')for t in rows]
            self.assertFalse(valid(changed));self.assertIs(scoring_item(changed[0],changed),changed[0])


if __name__=='__main__':unittest.main()
