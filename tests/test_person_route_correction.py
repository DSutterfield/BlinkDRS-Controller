import copy,unittest
from types import SimpleNamespace
from unittest.mock import Mock,patch
import person_animal_correction as c
from identity_worker import record_person_veto

def ranks(dog=.48,person=.28,cat=.24,support=(.72,.68),human=(.54,.50),other=(.55,.50)):
    return sorted([dict(subject_type=k,score=s,independent_similarities=list(v))for k,s,v in
        [('Dog',dog,support),('Person',person,human),('Cat',cat,other)]],key=lambda r:-r['score'])
def person(**changes):
    t=dict(key='384:Person:box',subject_type='Person',detail_person_only=True,embedding=None,embedding_model=None,
        views=[],sample_hits=2,quality_score=1,first_box=[100,100,240,364],box=[101,101,241,365])
    t.update(changes);return t
class PersonRouteSafety(unittest.TestCase):
    def test_clear_nearest_references_with_weak_aggregate(self):self.assertEqual(c.route_reference_kind(ranks(),1),'Dog')
    def test_existing_strong_reference_rule_remains_available(self):self.assertEqual(c.route_reference_kind(ranks(.79,.02,.19,(.696,.677),(.46,.43),(.56,.53)),1),'Dog')
    def test_strong_first_and_separate_second_reference(self):self.assertEqual(c.route_reference_kind(ranks(.625,.104,.271,(.812,.59),(.425,.395),(.538,.463)),1),'Dog')
    def test_strong_first_still_needs_second_species_separation(self):self.assertIsNone(c.route_reference_kind(ranks(.625,.104,.271,(.812,.59),(.425,.395),(.56,.463)),1))
    def test_clear_aggregate_and_two_separated_references(self):self.assertEqual(c.route_reference_kind(ranks(.614,.194,.192,(.690,.632),(.492,.487),(.551,.540)),1),'Dog')
    def test_clear_aggregate_still_needs_first_reference_floor(self):self.assertIsNone(c.route_reference_kind(ranks(.614,.194,.192,(.640,.632),(.492,.487),(.551,.540)),1))
    def test_clear_aggregate_still_needs_second_reference_floor(self):self.assertIsNone(c.route_reference_kind(ranks(.614,.194,.192,(.690,.599),(.47,.45),(.54,.53)),1))
    def test_insufficient_quality(self):self.assertIsNone(c.route_reference_kind(ranks(),.19))
    def test_missing_type(self):self.assertIsNone(c.route_reference_kind(ranks()[:2],1))
    def test_person_preferred(self):self.assertIsNone(c.route_reference_kind(ranks(.3,.5,.2),1))
    def test_aggregate_margin_does_not_erase_independent_matches(self):self.assertEqual(c.route_reference_kind(ranks(.4,.28,.32),1),'Dog')
    def test_weak_regression_without_independent_support_is_not_enough(self):self.assertIsNone(c.route_reference_kind(ranks(.34,.33,.33,support=(.6,.58)),1))
    def test_one_independent_reference(self):self.assertIsNone(c.route_reference_kind(ranks(support=(.8,)),1))
    def test_weak_second_reference(self):self.assertIsNone(c.route_reference_kind(ranks(support=(.72,.64)),1))
    def test_person_reference_too_close(self):self.assertIsNone(c.route_reference_kind(ranks(human=(.57,.5)),1))
    def test_other_species_too_close(self):self.assertIsNone(c.route_reference_kind(ranks(other=(.64,.5)),1))
    def test_cat_rule_is_symmetric(self):
        r=ranks()
        for x in r:x['subject_type']={'Dog':'Cat','Cat':'Dog','Person':'Person'}[x['subject_type']]
        self.assertEqual(c.route_reference_kind(r,1),'Cat')
    def test_faster_only_no_face_legacy_aggregate_is_eligible(self):self.assertTrue(c.route_person_eligible(person()))
    def test_unknown_native_guard_is_not_assumed_safe(self):self.assertFalse(c.route_person_eligible(person(detail_person_only=False)))
    def test_explicit_safe_ssd_guard_is_eligible(self):self.assertTrue(c.route_person_eligible(person(detail_person_only=False,person_type_veto=False)))
    def test_any_consensus_veto_is_absolute(self):self.assertFalse(c.route_person_eligible(person(person_type_veto=True)))
    def test_any_face_feature_is_absolute(self):self.assertFalse(c.route_person_eligible(person(embedding=[1.])))
    def test_any_saved_face_view_is_absolute(self):self.assertFalse(c.route_person_eligible(person(views=[{'embedding':[1.]}])))
    def test_confirmed_is_never_changed(self):self.assertFalse(c.route_person_eligible(person(confirmed=True)))
    def test_named_is_never_changed(self):self.assertFalse(c.route_person_eligible(person(identity_id=1)))
    def test_excluded_is_never_changed(self):self.assertFalse(c.route_person_eligible(person(analysis_excluded=True)))
    def test_single_frame_detail_can_be_checked_against_certified_path(self):self.assertTrue(c.route_person_eligible(person(sample_hits=1)))
    def test_moving_person_is_not_promoted(self):self.assertFalse(c.route_person_eligible(person(box=[400,100,540,364])))
    def test_low_quality_native_is_not_promoted(self):self.assertFalse(c.route_person_eligible(person(quality_score=.19)))
    def test_without_existing_path_nothing_is_changed_or_inferred(self):
        args=('unused.mp4',[person()],{'proposals':[]},Mock(),Mock(),Mock(),[person()],{})
        with patch('animal_review_routes.group_for',return_value=None):result=c.correct_routes(*args)
        self.assertEqual(result,(args[1],args[2],args[6],args[7]));args[3].assert_not_called();args[5].assert_not_called()
    def test_no_person_candidate_is_a_no_op(self):
        t=person(subject_type='Dog');args=('unused.mp4',[t],{'proposals':[]},Mock(),Mock(),Mock(),[t],{})
        self.assertEqual(c.correct_routes(*args),(args[1],args[2],args[6],args[7]))

class NativeVetoRecording(unittest.TestCase):
    def test_false_guard_is_explicit(self):
        t={};record_person_veto(t,{},None);self.assertIs(t['person_type_veto'],False)
    def test_face_sets_veto(self):
        t={};record_person_veto(t,{},[1.]);self.assertIs(t['person_type_veto'],True)
    def test_consensus_sets_veto(self):
        t={};record_person_veto(t,{'person_model_consensus':True},None);self.assertIs(t['person_type_veto'],True)
    def test_later_missing_face_cannot_erase_veto(self):
        t={};record_person_veto(t,{},[1.]);record_person_veto(t,{},None);self.assertIs(t['person_type_veto'],True)
    def test_later_missing_consensus_cannot_erase_veto(self):
        t={};record_person_veto(t,{'person_model_consensus':True},None);record_person_veto(t,{},None);self.assertIs(t['person_type_veto'],True)
    def test_existing_features_and_crop_are_unchanged(self):
        t=person(crop_jpeg=b'original');old=copy.deepcopy(t);record_person_veto(t,{},None);t.pop('person_type_veto');self.assertEqual(t,old)

class FreshContextEvidence(unittest.TestCase):
    def scene(self,**changes):
        p=dict(subject_type='Dog',source_subject_type='Dog',box=[100,100,240,364],confidence=.8,detector_model='fasterrcnn-mobilenet-v3-large-fpn:pinned');p.update(changes)
        original={None:[dict(p)]};s=SimpleNamespace(raw_cache=original,raw_detail_detections=Mock(return_value=[p]))
        return s,original
    def run_context(self,**changes):
        import numpy as np
        s,cache=self.scene(**changes);answer=c.route_context_animal(s,np.zeros((720,1280,3),np.uint8),[100,100,240,364],'Dog',lambda:None)
        self.assertIs(s.raw_cache,cache);return answer
    def test_genuine_whole_animal_accepted(self):self.assertIsNotNone(self.run_context())
    def test_old_frame_cache_is_not_trusted(self):
        import numpy as np
        s,cache=self.scene();s.raw_detail_detections.return_value=[]
        self.assertIsNone(c.route_context_animal(s,np.zeros((720,1280,3),np.uint8),[100,100,240,364],'Dog',lambda:None));self.assertIs(s.raw_cache,cache)
    def test_body_location_only_rejected(self):self.assertIsNone(self.run_context(body_location_only=True))
    def test_person_derived_guess_rejected(self):self.assertIsNone(self.run_context(source_subject_type='Person'))
    def test_unknown_source_rejected(self):self.assertIsNone(self.run_context(source_subject_type='Unknown'))
    def test_other_species_rejected(self):self.assertIsNone(self.run_context(subject_type='Cat',source_subject_type='Cat'))
    def test_unknown_engine_rejected(self):self.assertIsNone(self.run_context(detector_model='unknown:pinned'))
    def test_weak_detector_rejected(self):self.assertIsNone(self.run_context(confidence=.69))
    def weak_context(self,**changes):
        import numpy as np
        s,cache=self.scene(confidence=.39,**changes)
        answer=c.route_context_animal(s,np.zeros((720,1280,3),np.uint8),[100,100,240,364],'Dog',lambda:None,strong_reference=True)
        self.assertIs(s.raw_cache,cache);return answer
    def test_weak_whole_animal_needs_strong_source_references(self):self.assertIsNotNone(self.weak_context())
    def test_very_clear_references_can_use_low_confidence_whole_location(self):
        import numpy as np
        s,_=self.scene(confidence=.28)
        self.assertIsNotNone(c.route_context_animal(s,np.zeros((720,1280,3),np.uint8),[100,100,240,364],'Dog',lambda:None,strong_reference=True,reference_score=.95))
    def test_very_clear_references_still_need_location_floor(self):
        import numpy as np
        s,_=self.scene(confidence=.24)
        self.assertIsNone(c.route_context_animal(s,np.zeros((720,1280,3),np.uint8),[100,100,240,364],'Dog',lambda:None,strong_reference=True,reference_score=.95))
    def test_weak_part_is_still_insufficient(self):self.assertIsNone(self.weak_context(box=[100,100,240,200]))
    def test_weak_person_source_is_still_insufficient(self):self.assertIsNone(self.weak_context(source_subject_type='Person'))
    def test_weak_unknown_source_is_still_insufficient(self):self.assertIsNone(self.weak_context(source_subject_type='Unknown'))
    def test_weak_body_location_is_still_insufficient(self):self.assertIsNone(self.weak_context(body_location_only=True))
    def test_competing_stronger_person_rejects_weak_animal(self):
        import numpy as np
        s,_=self.scene(confidence=.39);dog=s.raw_detail_detections.return_value[0]
        s.raw_detail_detections.return_value=[dog,dict(dog,subject_type='Person',source_subject_type='Person',confidence=.8)]
        self.assertIsNone(c.route_context_animal(s,np.zeros((720,1280,3),np.uint8),[100,100,240,364],'Dog',lambda:None,strong_reference=True))
    def test_part_cannot_relabel_whole_person(self):self.assertIsNone(self.run_context(box=[100,100,240,200]))
    def test_nearby_animal_cannot_relabel_person(self):self.assertIsNone(self.run_context(box=[400,100,540,364]))
    def test_cache_restored_on_failure(self):
        import numpy as np
        s,cache=self.scene();s.raw_detail_detections.side_effect=ValueError('fixture')
        with self.assertRaises(ValueError):c.route_context_animal(s,np.zeros((720,1280,3),np.uint8),[100,100,240,364],'Dog',lambda:None)
        self.assertIs(s.raw_cache,cache)

def wire_track(key,kind,at,image):
    return dict(key=key,subject_type=kind,confidence=.9,first_seen_seconds=at,last_seen_seconds=at,
        crop_seconds=at,first_box=[100,100,240,364],box=[100,100,240,364],review_crop_box=[100,100,240,364],
        crop_jpeg=image,embedding=None,embedding_model=None,quality_score=1,detector_model='pinned',views=[])

class ExistingPathSelection(unittest.TestCase):
    def setup_case(self):
        a=wire_track('0:Dog:a','Dog',0,b'a');b=wire_track('60:Dog:b','Dog',2,b'b')
        a['_test_group']=b['_test_group']=[a['key'],b['key']]
        t=wire_track('150:Person:p','Person',5,b'p');t['first_seen_seconds']=5;t['last_seen_seconds']=6
        return[a,b],t
    def parent(self,native,target,output=None,bound=True,presence=None):
        answer=dict(quality_score=1,person_veto=False,type_ranks=ranks(.8,.1,.1))
        with patch('animal_review_routes.group_for',side_effect=lambda t,rows:t.get('_test_group')),\
             patch('animal_review_routes.valid',return_value=True),patch('animal_review_routes.bound',return_value=bound):
            return c.route_parent(target,native,output or native,presence or(lambda jpeg:answer),'sha')
    def test_near_continuation_of_certified_path(self):
        native,target=self.setup_case();self.assertIsNotNone(self.parent(native,target))
    def test_moving_path_needs_one_spatially_matching_anchor(self):
        native,target=self.setup_case();native[0]['review_crop_box']=[400,100,540,364]
        self.assertIsNotNone(self.parent(native,target))
    def test_far_unobserved_gap_rejected(self):
        native,target=self.setup_case();target['crop_seconds']=6;self.assertIsNone(self.parent(native,target))
    def test_duplicate_source_image_not_independent(self):
        native,target=self.setup_case();native[1]['crop_jpeg']=native[0]['crop_jpeg'];self.assertIsNone(self.parent(native,target))
    def test_one_original_animal_view_insufficient(self):
        native,target=self.setup_case();native[1]['key']='60:Unknown:b'
        for t in native:t['_test_group']=[r['key']for r in native]
        source=copy.deepcopy(native);source[1]['subject_type']='Unknown';self.assertIsNone(self.parent(source,target,native))
    def test_previously_resolved_animal_view_can_anchor(self):
        native,target=self.setup_case();source=copy.deepcopy(native);source[1]['subject_type']='Unknown'
        self.assertIsNotNone(self.parent(source,target,native))
    def test_no_clear_animal_reference_rejected(self):
        native,target=self.setup_case();answer=dict(quality_score=1,person_veto=False,type_ranks=ranks())
        self.assertIsNone(self.parent(native,target,presence=lambda jpeg:answer))
    def test_different_video_certificate_rejected(self):
        native,target=self.setup_case();self.assertIsNone(self.parent(native,target,bound=False))
    def test_distant_pet_cannot_own_person(self):
        native,target=self.setup_case()
        for t in native:t['review_crop_box']=[600,100,740,364]
        self.assertIsNone(self.parent(native,target))
    def test_two_overlapping_candidate_paths_are_ambiguous(self):
        native,target=self.setup_case();other=copy.deepcopy(native)
        for i,t in enumerate(other):t['key']=str(i)+':Dog:other'
        for t in other:t['_test_group']=[r['key']for r in other]
        self.assertIsNone(self.parent(native+other,target))

class TrialIntegrity(unittest.TestCase):
    def fixture(self):
        a=wire_track('0:Dog:a','Dog',0,b'a');b=wire_track('60:Dog:b','Dog',2,b'b');p=wire_track('150:Person:p','Person',5,b'p');d=wire_track('90:Dog:separate','Dog',3,b'd')
        a['_test_group']=b['_test_group']=[a['key'],b['key']];original=[a,b,p,d];trial=copy.deepcopy(original)
        for t in trial[:3]:t['subject_type']='Dog';t['_test_group']=[a['key'],b['key'],p['key']]
        selected={p['key']:dict(keys=(a['key'],b['key']),kind='Dog')};return original,trial,selected
    def valid(self,original,trial,selected,bound=True):
        with patch('animal_review_routes.group_for',side_effect=lambda t,rows:t.get('_test_group')),patch('animal_review_routes.bound',return_value=bound):
            return c.route_trial_valid(original,trial,selected,'sha')
    def test_exact_extension_without_feature_changes(self):self.assertTrue(self.valid(*self.fixture()))
    def test_clear_source_type_may_abstain_from_path_linking(self):
        a,b,s=self.fixture();b[0]['_test_group']=b[1]['_test_group']=[b[0]['key'],b[1]['key']];b[2].pop('_test_group')
        s[b[2]['key']]['allow_unlinked_type']=True;self.assertTrue(self.valid(a,b,s))
    def test_unlinked_type_needs_explicit_independent_source_support(self):
        a,b,s=self.fixture();b[0]['_test_group']=b[1]['_test_group']=[b[0]['key'],b[1]['key']];b[2].pop('_test_group')
        self.assertFalse(self.valid(a,b,s))
    def test_recomputed_path_partition_cannot_increase_confirmations(self):
        a,b,s=self.fixture();b[0]['_test_group']=b[2]['_test_group']=[b[0]['key'],b[2]['key']];b[1].pop('_test_group')
        self.assertTrue(self.valid(a,b,s))
    def test_crop_change_rejected(self):
        a,b,s=self.fixture();b[2]['crop_jpeg']=b'changed';self.assertFalse(self.valid(a,b,s))
    def test_identity_feature_change_rejected(self):
        a,b,s=self.fixture();b[2].update(embedding=[1.],embedding_model='changed');self.assertFalse(self.valid(a,b,s))
    def test_other_type_change_rejected(self):
        a,b,s=self.fixture();b[3]['subject_type']='Cat';self.assertFalse(self.valid(a,b,s))
    def test_separate_animal_cannot_be_merged(self):
        a,b,s=self.fixture()
        for t in b:t['_test_group']=[r['key']for r in b]
        self.assertFalse(self.valid(a,b,s))
    def test_dropped_source_rejected(self):
        a,b,s=self.fixture();self.assertFalse(self.valid(a,b[:-1],s))
    def test_new_unexpected_source_rejected(self):
        a,b,s=self.fixture();b.append(wire_track('new','Dog',7,b'new'));self.assertFalse(self.valid(a,b,s))
    def test_unresolved_candidate_rejected(self):
        a,b,s=self.fixture();b[2]['subject_type']='Unknown';self.assertFalse(self.valid(a,b,s))
    def test_unbound_candidate_rejected(self):self.assertFalse(self.valid(*self.fixture(),bound=False))
    def test_source_time_change_rejected(self):
        a,b,s=self.fixture();b[2]['crop_seconds']=5.1;self.assertFalse(self.valid(a,b,s))

if __name__=='__main__':unittest.main()
