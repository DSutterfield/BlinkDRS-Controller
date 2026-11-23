import unittest
from types import SimpleNamespace
from unittest.mock import patch, Mock
from native_species_evidence import native_presence
from route_species import resolve


class NativeContextTests(unittest.TestCase):
    def setUp(self):
        self.base=SimpleNamespace(pet_version='type-model',type_references=['frozen'])
        self.track=dict(subject_type='Cat',crop_jpeg=b'individual-crop',
                        type_embedding=[1.,0.],type_embedding_model='type-model',type_quality_score=.8,
                        embedding=[0.,1.],embedding_model='identity-model',quality_score=.9)
        self.fallback=Mock(return_value={'fallback':True});self.fallback.evidence={}

    def reader(self,tracks):
        with patch('animal_route_runtime.presence_reader',return_value=self.fallback):
            return native_presence(self.base,tracks)

    def test_type_features_used_without_touching_individual_image_or_features(self):
        with patch('subject_type_check.rank_types',return_value=[]) as ranks:
            reader=self.reader([self.track])
            reader(b'individual-crop')
        ranks.assert_called_once_with(['frozen'],[1.,0.],'type-model')
        self.fallback.assert_not_called()
        self.assertEqual(self.track['embedding'],[0.,1.])

    def test_unknown_new_image_uses_normal_image_evidence(self):
        self.assertEqual(self.reader([self.track])(b'new'),{'fallback':True})

    def test_invalid_type_context_does_not_fall_back_to_identity_crop(self):
        for fields in (dict(type_embedding=None),dict(type_embedding_model='wrong'),dict(type_quality_score=.1)):
            reader=self.reader([dict(self.track,**fields)])
            with patch('subject_type_check.rank_types') as ranks:
                self.assertTrue(reader(b'individual-crop')['unavailable']);ranks.assert_not_called()
        self.fallback.assert_not_called()

    def test_duplicate_image_with_conflicting_context_abstains(self):
        reader=self.reader([self.track,dict(self.track,type_embedding=[0.,1.])])
        self.assertTrue(reader(b'individual-crop')['unavailable'])
        self.fallback.assert_not_called()

    def test_legacy_without_type_fields_uses_original_reader(self):
        track=dict(self.track);del track['type_embedding']
        self.assertEqual(self.reader([track])(b'individual-crop'),{'fallback':True})

    def test_verified_types_survive_optional_search_timeout_without_exporting_links(self):
        import os
        from animal_route_runtime import run
        base=SimpleNamespace(_animal_route_transfer={'stale':True})
        original=[dict(self.track,subject_type='Dog')]
        corrected=[dict(self.track)]
        with patch.dict(os.environ,BLINK_ANIMAL_REVIEW_ROUTES='1',BLINK_MOTION_BACKGROUND_FILTER='0'), \
                patch('native_species_evidence.finalize_types',return_value=(corrected,{'changes':1})), \
                patch('animal_route_runtime.presence_reader',return_value=lambda jpeg:{}), \
                patch('animal_route_runtime.collect',side_effect=TimeoutError('optional budget')):
            self.assertIs(run('unused',original,base),corrected)
        self.assertFalse(hasattr(base,'_animal_route_transfer'))
        self.assertNotIn('_review_link_keys',corrected[0])


def track(index,kind='Cat',at=None,area=100,key_kind=None,jpeg=None):
    return dict(key=f'{index}:{key_kind or kind}:[0,0,100,100]',subject_type=kind,
                crop_seconds=float(index if at is None else at),review_crop_box=[0,0,area,area],
                crop_jpeg=jpeg or str(index).encode())


class NativeMultiViewTests(unittest.TestCase):
    def test_two_native_cats_survive_unknown_individual_review_view(self):
        rows=[track(0),track(1),track(2,'Unknown')]
        presence=Mock(side_effect=AssertionError('identity crop cannot replace native Type'))
        kind,audit=resolve(rows,presence)
        self.assertEqual(kind,'Cat');self.assertTrue(audit['retained_multi_view_native_type'])

    def test_equivalent_dog_policy(self):
        kind,audit=resolve([track(0,'Dog'),track(1,'Dog'),track(2,'Unknown')],lambda jpeg:{})
        self.assertEqual(kind,'Dog');self.assertTrue(audit['retained_multi_view_native_type'])

    def test_own_prior_guess_duplicate_close_time_and_tiny_parts_cannot_vote(self):
        for second in (track(1,key_kind='Dog'),track(1,at=.1),track(1,jpeg=b'0'),track(1,area=10)):
            kind,audit=resolve([track(0),second,track(2,'Unknown')],lambda jpeg:{})
            self.assertFalse(audit.get('retained_multi_view_native_type',False))

    def test_conflicting_native_types_never_count_as_unanimous(self):
        _,audit=resolve([track(0),track(1,'Dog'),track(2,'Unknown')],lambda jpeg:{})
        self.assertFalse(audit.get('retained_multi_view_native_type',False))


if __name__=='__main__':unittest.main()
