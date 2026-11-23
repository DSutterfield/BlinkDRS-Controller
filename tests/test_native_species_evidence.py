import copy,unittest
from unittest.mock import patch
from native_species_evidence import apply_verified_types,finalize_types

def answer(kind='Cat',score=.85,second=.6,quality=1,person=False):
    return dict(quality_score=quality,person_veto=person,animal_supported=not person,type_ranks=[dict(subject_type=kind,score=score,independent_similarities=[.8,second])]+[dict(subject_type=k,score=(1-score)/2,independent_similarities=[.3,.2])for k in ('Cat','Dog','Person')if k!=kind])

class NativeTypeEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tracks=[dict(key='weak',subject_type='Dog',crop_seconds=1.,first_seen_seconds=1.,last_seen_seconds=1.,review_crop_box=[0,0,100,100],crop_jpeg=b'weak',embedding=[.1,.2],embedding_model='id-model',quality_score=.8,views=[dict(crop_jpeg=b'id-view')]),dict(key='anchor',subject_type='Cat',crop_seconds=0.,first_seen_seconds=0.,last_seen_seconds=0.,review_crop_box=[0,0,100,100],crop_jpeg=b'anchor',embedding=[.2,.3],embedding_model='id-model',quality_score=.9)]
        self.recovered=[dict(t,subject_type='Cat',_review_link_keys=['weak','anchor'],_animal_route_certificate='private-proof')for t in copy.deepcopy(self.tracks)]
        self.answers={b'weak':answer(score=.65),b'anchor':answer()}
    def run_apply(self,valid=True,bound=True):
        with patch('animal_review_routes.valid',return_value=valid),patch('animal_review_routes.bound',return_value=bound):return apply_verified_types(self.tracks,self.recovered,lambda jpeg:self.answers[jpeg],'source-hash')
    def test_only_type_changes_no_crops_identity_features_or_links(self):
        original=copy.deepcopy(self.tracks);result,changes=self.run_apply()
        self.assertEqual(result[0]['subject_type'],'Cat');self.assertEqual(len(changes),1)
        self.assertEqual(self.tracks,original)
        self.assertEqual({k:v for k,v in result[0].items()if k!='subject_type'},{k:v for k,v in original[0].items()if k!='subject_type'})
        self.assertNotIn('_review_link_keys',result[0]);self.assertNotIn('_animal_route_certificate',result[0])
    def test_missing_motion_certificate_cannot_change_type(self):self.assertEqual(self.run_apply(valid=False)[1],[])
    def test_certificate_for_another_recording_rejected(self):self.assertEqual(self.run_apply(bound=False)[1],[])
    def test_newly_discovered_members_cannot_supply_native_proof(self):
        self.recovered[0]['_review_link_keys']+=['new'];self.assertEqual(self.run_apply()[1],[])
    def test_person_and_human_confirmations_and_named_identities_protected(self):
        for fields in (dict(subject_type='Person'),dict(confirmed=True),dict(identity_id=12),dict(analysis_excluded=True)):
            self.setUp();self.tracks[0].update(fields);self.assertEqual(self.run_apply()[1],[])
    def test_human_confirmed_anchor_cannot_teach_current_clip(self):
        self.tracks[1]['confirmed']=True;self.assertEqual(self.run_apply()[1],[])
    def test_contrary_dog_evidence_is_not_overwritten_by_motion(self):
        self.answers[b'weak']=answer('Dog',.9);self.assertEqual(self.run_apply()[1],[])
    def test_person_veto_still_applies(self):
        self.answers[b'weak']=answer(person=True);self.assertEqual(self.run_apply()[1],[])
    def test_insufficient_independent_refs_rejected(self):
        self.answers[b'weak']=answer(score=.65,second=.49);self.assertEqual(self.run_apply()[1],[])
    def test_weak_anchor_not_counted_as_a_strong_view(self):
        self.answers[b'anchor']=answer(score=.74);self.assertEqual(self.run_apply()[1],[])
    def test_duplicate_picture_is_not_a_second_view(self):
        self.tracks[1]['crop_jpeg']=b'weak';self.recovered[1]['crop_jpeg']=b'weak';self.assertEqual(self.run_apply()[1],[])
    def test_near_time_view_is_not_independent(self):
        self.tracks[1]['crop_seconds']=.7;self.recovered[1]['crop_seconds']=.7;self.assertEqual(self.run_apply()[1],[])
    def test_small_part_cannot_be_the_anchor_for_a_whole_body(self):
        self.tracks[1]['review_crop_box']=[0,0,10,10];self.recovered[1]['review_crop_box']=[0,0,10,10];self.assertEqual(self.run_apply()[1],[])
    def test_changed_crop_or_box_or_time_rejected(self):
        for fields in (dict(crop_jpeg=b'changed'),dict(review_crop_box=[1,1,99,99]),dict(crop_seconds=.5)):
            self.setUp();self.recovered[0].update(fields);self.assertEqual(self.run_apply()[1],[])
    def test_empty_and_uniform_supported_sources_never_open_video(self):
        for tracks in ([],[dict(self.tracks[0],subject_type='Cat'),self.tracks[1]]):
            result,audit=finalize_types('not-a-video',tracks,object());self.assertIs(result,tracks);self.assertIn('skipped',audit)
    def test_missing_model_interface_abstains(self):
        result,audit=finalize_types('not-a-video',self.tracks,object());self.assertIs(result,self.tracks);self.assertIn('skipped',audit)

if __name__=='__main__':unittest.main()
