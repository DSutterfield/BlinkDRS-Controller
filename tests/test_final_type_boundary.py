import os,unittest
from types import SimpleNamespace
from unittest.mock import patch
from person_scene_search import PersonConsensusModels
from cat_extra import CatSearchModels


class FinalBoundaryTests(unittest.TestCase):
    def test_every_person_vote_case_matches_original_resolution(self):
        model=PersonConsensusModels.__new__(PersonConsensusModels)
        for votes in ([],['Person'],['Person','Person'],['Dog'],['Cat'],['Cat','Dog']):
            row=dict(subject_type='Person',detector_species_votes=votes)
            expected=votes[0]if votes and len(set(votes))==1 else 'base-result'
            with patch.object(CatSearchModels,'resolve_track_type',return_value='base-result'), \
                    patch('detector_species.track_reference_conflict',side_effect=AssertionError('Person path changed')):
                self.assertEqual(model.resolve_track_type(row),expected)

    def test_verified_type_timeout_cannot_publish_partial_result(self):
        from animal_route_runtime import run
        base=SimpleNamespace(_animal_route_transfer={'stale':True})
        original=[dict(subject_type='Dog')];corrected=[dict(subject_type='Cat')]
        with patch.dict(os.environ,BLINK_ANIMAL_REVIEW_ROUTES='1',BLINK_MOTION_BACKGROUND_FILTER='0'), \
                patch('native_species_evidence.finalize_types',return_value=(corrected,{'changes':1})), \
                patch('animal_route_runtime.presence_reader',return_value=lambda jpeg:{}), \
                patch('animal_route_runtime.collect',side_effect=TimeoutError('optional budget')):
            with self.assertRaisesRegex(TimeoutError,'Animal analysis incomplete'):run('unused',original,base)
        self.assertFalse(hasattr(base,'_animal_route_transfer'))
        self.assertNotIn('_review_link_keys',corrected[0])


if __name__=='__main__':unittest.main()
