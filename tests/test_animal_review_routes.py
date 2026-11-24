from types import SimpleNamespace
import copy
import os
import pickle
import unittest
from unittest.mock import patch
from animal_review_routes import (ISSUER,Certificate,signature,valid,bound,group_for,
                                  recover,eligible,endpoint_evidence,can_join)
from animal_route_runtime import run


def item(key, at=0., kind='Unknown'):
    return dict(key=key,subject_type=kind,first_seen_seconds=at,last_seen_seconds=at,
                crop_seconds=at,first_box=[10,10,50,50],box=[10,10,50,50],
                review_crop_box=[10,10,50,50],crop_jpeg=b'original-'+key.encode(),
                embedding=[1.,0.],embedding_model='dinov2-small-cls-v1:test',views=[])


class RouteCertificateTests(unittest.TestCase):
    def setUp(self):
        self.env=patch.dict(os.environ,BLINK_ANIMAL_REVIEW_ROUTES='1');self.env.start();self.addCleanup(self.env.stop)
        self.members=[item('a'),item('b',1.)]
        keys=['a','b'];proof=Certificate(ISSUER,tuple(sorted(signature(t) for t in self.members)),'video')
        for t in self.members:t.update(_animal_route_certificate=proof,_review_link_keys=keys)

    def test_review_membership_is_local_and_complete(self):
        self.assertTrue(valid(self.members));self.assertEqual(group_for(self.members[0],self.members),['a','b'])
        self.assertTrue(bound(self.members[0],'video'));self.assertFalse(bound(self.members[0],'other'))
        self.assertFalse(valid(self.members[:1]))
        self.assertIsNone(group_for(dict(item('outsider'),_review_link_keys=['a','b']),self.members))

    def test_crops_views_geometry_and_tracking_features_are_bound(self):
        for change in ({'crop_jpeg':b'other'},{'first_box':[1,2,3,4]},
                       {'embedding':[0.,1.]},{'views':[dict(seconds=0.,crop_jpeg=b'new')]}):
            changed=[dict(t) for t in self.members];changed[0].update(change)
            self.assertFalse(valid(changed))

    def test_human_decisions_exclusions_and_working_ids_are_protected(self):
        for change in ({'confirmed':True},{'analysis_excluded':True},{'identity_id':7}):
            changed=[dict(t) for t in self.members];changed[0].update(change)
            self.assertFalse(valid(changed));self.assertFalse(eligible(changed[0]))

    def test_names_and_suggestion_tiers_do_not_change_route_membership(self):
        changed=[dict(t,suggested_name='Duke',suggestion_tier='probable') for t in self.members]
        self.assertTrue(valid(changed))

    def test_unknown_species_cannot_be_automatically_changed_by_metadata(self):
        changed=[dict(t) for t in self.members];changed[0]['subject_type']='Dog'
        self.assertFalse(valid(changed))

    def test_flag_off_or_serialized_capability_cannot_authorize_membership(self):
        with patch.dict(os.environ,BLINK_ANIMAL_REVIEW_ROUTES='0'):self.assertFalse(valid(self.members))
        self.assertFalse(valid(pickle.loads(pickle.dumps(self.members))))
        changed=[dict(t,_animal_route_certificate={'valid':True}) for t in self.members]
        self.assertFalse(valid(changed))

    def test_pc_wire_still_rejects_review_only_unknown_groups(self):
        from pc_helper_wire import validate_review_links
        with self.assertRaises(ValueError):validate_review_links(self.members)

    def test_disabled_runtime_never_reads_models_or_video(self):
        with patch.dict(os.environ,BLINK_ANIMAL_REVIEW_ROUTES='0'):
            self.assertIs(run('not-a-video',self.members,object()),self.members)
            out,audit=recover('not-a-video',self.members,{},None,None)
            self.assertIs(out,self.members);self.assertTrue(audit['disabled'])

    def test_search_budget_failure_defers_publication(self):
        with patch('animal_route_runtime.presence_reader',return_value=lambda _:{}),patch('animal_route_runtime.collect',side_effect=TimeoutError('budget')):
            with self.assertRaisesRegex(TimeoutError,'Animal analysis incomplete'):run('unused',self.members,SimpleNamespace())

    def test_worker_cancellation_is_not_swallowed_as_a_safe_abstention(self):
        def collect(video,tracks,models,presence,check,**kwargs):check()
        def cancel():raise RuntimeError('cancelled')
        with patch('animal_route_runtime.presence_reader',return_value=lambda _:{}),patch('animal_route_runtime.collect',side_effect=collect):
            with self.assertRaisesRegex(RuntimeError,'cancelled'):run('unused',self.members,SimpleNamespace(),cancel)

    def test_regular_publication_can_import_routes_without_numpy(self):
        import subprocess,sys
        from pathlib import Path
        root=str(Path(__file__).resolve().parents[1])
        code="import sys;sys.modules['numpy']=None;sys.path.insert(0,"+repr(root)+");import animal_review_routes as r;assert not r.valid([])"
        subprocess.run([sys.executable,'-c',code],check=True,capture_output=True)


class EndpointTests(unittest.TestCase):
    def test_type_changes_can_share_an_endpoint_route(self):
        a=item('a',kind='Cat');b=item('b',1.,'Dog')
        self.assertIsNotNone(endpoint_evidence(a,b,[]))

    def test_equal_competing_endpoint_refuses_an_arbitrary_identity(self):
        a=item('a');b=item('b',1.);peer=item('other')
        self.assertIsNone(endpoint_evidence(a,b,[peer]))

    def test_nonoverlap_time_distance_and_feature_space_are_required(self):
        a=item('a');b=item('b',1.)
        for change in ({'first_seen_seconds':0.},{'first_seen_seconds':3.},
                       {'first_box':[500,500,550,550]}, {'embedding_model':'different'}):
            self.assertIsNone(endpoint_evidence(a,dict(b,**change),[]))

    def test_transitive_merged_box_cannot_join_separately_observed_animals(self):
        def route(box,detector=True):return (dict(seed=0,detector=detector),{0:dict(box=box)})
        routes=[route([0,0,40,40]),route([200,0,240,40]),route([-10,-10,250,50],False)]
        roots={0:0,1:1,2:0}
        self.assertFalse(can_join(routes,roots.__getitem__,0,1))
        self.assertTrue(can_join(routes,lambda i:i,0,2))


if __name__=='__main__':unittest.main()
