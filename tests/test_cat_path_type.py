import copy,unittest
from detector_species import reference_conflict
from route_species import resolve

def ranks(kind='Dog',score=.85,similarities=(.65,.60),other=(.63,.58)):
    opposite='Cat'if kind=='Dog'else'Dog'
    return [dict(subject_type=kind,score=score,independent_similarities=list(similarities)),
            dict(subject_type=opposite,score=1-score,independent_similarities=list(other)),
            dict(subject_type='Person',score=0,independent_similarities=[.2,.1])]

def track(i,kind='Cat',at=None,size=100,key_kind=None,jpeg=None):
    return dict(key=f'{i}:{key_kind or kind}:[0,0,100,100]',subject_type=kind,crop_seconds=float(i if at is None else at),
                review_crop_box=[0,0,size,size],crop_jpeg=jpeg or str(i).encode(),embedding=[1.,0.],embedding_model='identity-model',quality_score=.8)

def answer(rows):return dict(type_ranks=rows,quality_score=1.,person_veto=False,animal_supported=True)

class ReferenceSeparationTests(unittest.TestCase):
    def test_high_rank_with_overlapping_cat_dog_examples_is_not_a_veto(self):
        for proposed,contrary in (('Cat','Dog'),('Dog','Cat')):
            self.assertFalse(reference_conflict(proposed,ranks(contrary),1.))

    def test_independently_separated_dog_references_still_veto_cat(self):
        self.assertTrue(reference_conflict('Cat',ranks(other=(.45,.4)),1.))

    def test_independently_separated_cat_references_still_veto_dog(self):
        self.assertTrue(reference_conflict('Dog',ranks('Cat',other=(.45,.4)),1.))

    def test_missing_alternative_low_quality_and_missing_second_source_abstain(self):
        for rows,q in ((ranks(other=()),1.),(ranks(other=(.4,.3)),.19),(ranks(similarities=(.8,),other=(.4,.3)),1.)):
            self.assertFalse(reference_conflict('Cat',rows,q))


class PathTypeTests(unittest.TestCase):
    def setUp(self):self.rows=[track(0),track(1),track(2,'Unknown')]

    def test_two_original_cat_views_preserve_type_across_unknown_review_crop(self):
        before=copy.deepcopy(self.rows)
        kind,audit=resolve(self.rows,lambda jpeg:answer(ranks()))
        self.assertEqual(kind,'Cat');self.assertTrue(audit['retained_multi_view_native_type']);self.assertEqual(self.rows,before)

    def test_policy_is_symmetric_for_dogs(self):
        rows=[track(0,'Dog'),track(1,'Dog'),track(2,'Unknown')]
        kind,audit=resolve(rows,lambda jpeg:answer(ranks('Cat')))
        self.assertEqual(kind,'Dog');self.assertTrue(audit['retained_multi_view_native_type'])

    def test_strong_separated_contrary_references_still_correct_wrong_native_types(self):
        kind,audit=resolve(self.rows,lambda jpeg:answer(ranks(score=.9,similarities=(.82,.78),other=(.4,.3))))
        self.assertEqual(kind,'Dog');self.assertFalse(audit.get('retained_multi_view_native_type',False))

    def test_duplicate_near_time_tiny_and_previously_corrected_views_cannot_vote(self):
        for second in (track(1,jpeg=b'0'),track(1,at=.1),track(1,size=10),track(1,key_kind='Dog')):
            _,audit=resolve([track(0),second,track(2,'Unknown')],lambda jpeg:{})
            self.assertFalse(audit.get('retained_multi_view_native_type',False))

    def test_conflicting_native_types_do_not_count_as_a_consistent_path(self):
        _,audit=resolve([track(0),track(1,'Dog'),track(2,'Unknown')],lambda jpeg:{})
        self.assertFalse(audit.get('retained_multi_view_native_type',False))

    def test_one_known_view_is_not_multiple_independent_views(self):
        _,audit=resolve([track(0),track(1,'Unknown')],lambda jpeg:{})
        self.assertFalse(audit.get('retained_multi_view_native_type',False))


if __name__=='__main__':unittest.main()
