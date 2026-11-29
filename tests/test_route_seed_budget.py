import copy
import unittest
from animal_review_routes import bounded_supplemental_seeds


def crop(at=0, box=(0, 0, 20, 20), key='original'):
    return dict(key=key,crop_seconds=at,review_crop_box=list(box),crop_jpeg=b'original')


def seed(at, box=(0, 0, 20, 20), confidence=.8):
    return dict(frame=at,box=list(box),confidence=confidence)


class SupplementalBudget(unittest.TestCase):
    def test_dense_scene_reserves_every_native_without_editing_evidence(self):
        native=[crop(i/2,key=str(i)) for i in range(16)]
        proposals=[seed(i*3,box=(i%4*30,0,i%4*30+20,20)) for i in range(80)]
        before=copy.deepcopy((native,proposals))
        selected=bounded_supplemental_seeds(proposals,native,30,64)
        self.assertEqual(len(selected)+len(native),64)
        self.assertEqual((native,proposals),before)
        self.assertTrue(all(any(r is p for p in proposals) for r in selected))

    def test_unpressured_scene_keeps_exact_existing_order(self):
        proposals=[seed(30),seed(0),seed(15)]
        self.assertIs(bounded_supplemental_seeds(proposals,[crop()],30,64),proposals)

    def test_second_animal_at_same_time_beats_duplicate_native_seed(self):
        duplicate=seed(0,confidence=.99)
        other_animal=seed(0,box=(200,0,220,20),confidence=.4)
        self.assertEqual(bounded_supplemental_seeds([duplicate,other_animal],[crop()],30,2),[other_animal])

    def test_distinct_late_endpoint_is_retained_and_weak_seed_cannot_displace_detector(self):
        near=seed(1,confidence=.99);late=seed(240,confidence=.4)
        weak=seed(400,box=(900,0,920,20),confidence=.22)
        self.assertEqual(bounded_supplemental_seeds([near,late,weak],[crop()],30,2),[late])
        self.assertEqual(bounded_supplemental_seeds([weak,late,near],[crop()],30,2),[late])

    def test_empty_native_inventory_updates_distances_after_first_choice(self):
        proposals=[seed(i)for i in(0,15,30)]
        self.assertEqual(bounded_supplemental_seeds(proposals,[],30,2),[proposals[0],proposals[2]])

    def test_nearest_distance_updates_and_original_tie_order_are_preserved(self):
        proposals=[seed(0,confidence=.99),seed(15),seed(30),seed(45)]
        self.assertEqual(bounded_supplemental_seeds(proposals,[crop()],30,4),
                         [proposals[3],proposals[1],proposals[2]])
        duplicates=[seed(0,confidence=.99),seed(30),seed(30)]
        chosen=bounded_supplemental_seeds(duplicates,[],30,2)
        self.assertIs(chosen[1],duplicates[1])

    def test_exhausted_native_budget_never_drops_a_native(self):
        native=[crop(key=str(i)) for i in range(64)];before=copy.deepcopy(native)
        self.assertEqual(bounded_supplemental_seeds([seed(0)],native,30,64),[])
        self.assertEqual(native,before)


if __name__=='__main__':unittest.main(verbosity=2)
